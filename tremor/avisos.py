"""Avisos por Telegram para cada empresa cliente: protesta anunciada u ocurrida en la zona de sus unidades,
mención de la empresa en radio y subida del riesgo del modelo en su zona. Cada aviso se manda una sola vez
(tabla aviso_enviado). El envío es el de Base_legislativa (congreso_live/notify.py).

    python -m tremor.avisos            # sin TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID solo imprime (prueba)
    python -m tremor.avisos --dias 7   # mira más atrás (por defecto, 3 días)

El chat es del cliente: solo recibe los avisos de su empresa (TREMOR_CLIENTE, por defecto Bateas).
ponytail: un cliente por chat; con más clientes, un chat por empresa (columna en EMPRESAS)."""
import json
import os
import re
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote

import csv

import requests

from tremor.db import DATOS, RAIZ, ahora, conectar

MESES = "ene feb mar abr may jun jul ago set oct nov dic".split()
# ubigeo de 2, 4 o 6 dígitos → departamento, provincia o distrito
NOMBRE = {}
for f in csv.DictReader(open(RAIZ / "tremor" / "ubigeo.csv", encoding="utf-8")):
    NOMBRE.update({f["ubigeo"][:2]: f["region"], f["ubigeo"][:4]: f"provincia de {f['provincia']}", f["ubigeo"]: f["distrito"]})

# nombre: (cómo figura en operacion.empresa, alias en notas y radio)
EMPRESAS = {
    "Bateas": ("minera bateas", r"minera bateas|\bbateas\b|caylloma|cailloma"),
    "Raura": ("minera raura", r"\braura\b"),
    "Poderosa": ("minera poderosa", r"minera poderosa|\bpataz\b"),
    "Las Bambas": ("minera las bambas", r"las bambas|\bmmg\b|ferrobamba|chalcobamba"),
    "Southern": ("southern peru", r"southern|toquepala|cuajone|t[ií]a mar[ií]a"),
    "Antamina": ("minera antamina", r"antamina"),
    "Yanacocha": ("minera yanacocha", r"yanacocha|\bconga\b"),
    "Buenaventura": ("buenaventura", r"buenaventura|uchucchacua|yumpag|tambomayo|orcopampa|julcani|san gabriel"),
}
LUCHA = r"\bparo\b|bloque|huelga|\btoma\b|protest|moviliza|marcha|plant[oó]n|enfrentamiento"
CADENA = json.load(open(RAIZ / "docs" / "cadena.json", encoding="utf-8"))
CLIENTE = os.environ.get("TREMOR_CLIENTE", "Bateas")
SUBE = 0.05  # puntos sobre lo habitual que hacen avisar una subida del riesgo


def zona(con, empresa, vecinos):
    """Distritos de las unidades de la empresa y sus vecinos, con el nombre de la unidad que los trae."""
    z = {}
    for u, ub in con.execute("SELECT unidad, ubigeo FROM operacion WHERE lower(empresa) LIKE ? AND unidad NOT LIKE 'Pasivos%'",
                             (f"%{empresa}%",)):  # un pasivo ambiental no despacha: no hace zona
        for d in [ub, *vecinos.get(ub, [])]:
            z.setdefault(d, u)
    return z


# cómo llama la prensa a cada carretera (sin tildes, en minúsculas): la SUTRAN da el código, las notas el nombre
# la misma lista en docs/app.html (ALIAS_VIA)
ALIAS_VIA = {"PE-3SG": r"corredor (?:minero|vial)(?: del)? sur|corredor vial apurimac", "PE-3S": r"longitudinal de la sierra sur|cusco.{1,4}abancay|abancay.{1,4}cusco",
             "PE-34A": r"arequipa.{1,4}juliaca|juliaca.{1,4}arequipa", "PE-1S": r"panamericana sur", "PE-1N": r"panamericana norte", "PE-22": r"carretera central"}
IMPACTO = "en su área de impacto, con conflicto activo ante la Defensoría"


class Zona(dict):
    """{ubigeo: unidad o etiqueta} de lo que le toca al cliente. vecinos: los distritos que entran solo por colindar con
    la unidad (cuentan para protestas, no para cortes de vía). vias: [(etiqueta, código, regiones)] de su ruta de
    salida y de abastecimiento: un corte en esa carretera es suyo aunque el distrito no esté en su ruta."""
    vecinos, vias = frozenset(), ()


def cliente(con, nombre, vecinos):
    """Lo que le toca: sus unidades y vecinos, su ruta de salida (distritos y carreteras), los distritos con un conflicto
    de la Defensoría que nombra a la empresa y sus vías de abastecimiento (docs/cadena.json)."""
    empresa, alias = EMPRESAS[nombre]
    z, cad, ruta, vias = Zona(zona(con, empresa, vecinos)), CADENA.get(nombre, {}), set(), []
    propios = {u for (u,) in con.execute("SELECT ubigeo FROM operacion WHERE lower(empresa) LIKE ? AND unidad NOT LIKE 'Pasivos%'", (f"%{empresa}%",))}
    for t in cad.get("tramos", []):  # su ruta de salida
        etq = "en su ruta, tramo " + re.sub(r", (\w+)$", r" (\1)", t["nombre"])  # "Puerto de Matarani (zinc)"
        for u in t["ubigeos"]:
            z.setdefault(u, etq)
        ruta |= set(t["ubigeos"])
        if t.get("via"):
            vias.append((etq, t["via"], {u[:2] for u in t["ubigeos"]}))
    try:  # solo los casos activos en el último reporte de la Defensoría: un caso latente o cerrado no hace área de impacto
        casos = {u for u, n in con.execute("""SELECT c.ubigeo, c.nombre FROM caso c JOIN caso_mes m ON m.caso_id = c.id
                     WHERE length(c.ubigeo) = 6 AND m.estado = 'activo' AND m.reporte_num = (SELECT max(reporte_num) FROM caso_mes)""")
                 if re.search(alias, n or "", re.I)}
    except sqlite3.OperationalError:
        casos = set()
    for u in casos:
        z.setdefault(u, IMPACTO)
    z.vecinos = frozenset(z) - propios - ruta - casos
    z.vias = vias + [("en su vía de abastecimiento " + v["nombre"], v["via"], set(v["regiones"])) for v in cad.get("vias_clave", [])]
    return z


def por_via(z, ubigeo, codigo="", texto=""):
    """La etiqueta de la carretera del cliente donde cae un corte (por el código de la SUTRAN o por el nombre que le da
    la nota), dentro de las regiones donde el cliente la usa; None si no es una de sus vías."""
    from tremor.web import _llano
    t = _llano(texto)
    return next((etq for etq, cod, regs in getattr(z, "vias", ()) if str(ubigeo)[:2] in regs and (
        codigo == cod or re.search(rf"\b{re.escape(cod.lower())}\b", t) or (cod in ALIAS_VIA and re.search(ALIAS_VIA[cod], t)))), None)


SECTOR = r"transportistas urbanos|docente|maestr|profesor|m[eé]dic|enfermer|obstetr|salud|judicial|estatal|municipal|universit|estudiant|administrativ|partidari|pol[ií]tic"  # la misma lista en docs/app.html (armar)


def eventos(web, z, alias, desde):
    """Protestas en la zona o la ruta, o que nombran a la empresa. Lee los eventos ya depurados de la página (web.json):
    una protesta contada una vez, sin las suspendidas, y sin avisar como corte de despachos el transporte urbano ni
    los gremios que paran sin bloquear (docentes, salud)."""
    for e in web["eventos"]:
        f, ub, actor, acc = e.get("fecha_evento") or e.get("fecha_anuncio") or "", str(e["ubigeo"]), e.get("actor") or "", e.get("accion") or ""
        pl = e.get("plazo") if isinstance(e.get("plazo"), str) and e["plazo"] >= hoy() else None
        vieja = e["estado"] == "anunciada" and not pl and f < hoy()  # anunciada y ya pasó sin noticia de que ocurriera
        pasada = e["estado"] == "ocurrida" and not pl and f < hoy()  # lo que ya pasó no le sirve al cliente: solo lo de hoy
        if e.get("suspendido") or vieja or pasada or max(f, pl or "") < desde or e.get("leida") is False:  # sin leer la nota, no se avisa
            continue
        transporte = "ransportista" in actor and "urbano" not in actor.lower() and not e.get("urbano")
        sin_bloqueo = re.search(SECTOR, actor, re.I) and not re.search(r"bloque|toma", acc, re.I)
        # también por el titular: el LLM dejó sin empresa "bloquean el corredor minero en protesta contra Las Bambas"
        nombra = re.search(alias, f"{e.get('empresa') or ''} {e.get('operacion') or ''} {e.get('titular') or ''}", re.I)
        en_zona = ub in z and not (sin_bloqueo and z[ub].startswith("en su ruta")) and (
            e.get("tipo_conflicto") not in (None, "otro") or re.search(LUCHA.replace("|marcha", ""), acc, re.I))
        if nombra or (ub == "00" and transporte) or en_zona:
            # la clave es el contenido, no el id: los eventos se renumeran en cada corrida y el aviso se repetía
            yield {"clave": f"evento:{ub}:{acc}:{f}" + (f":plazo{pl}" if pl else ""), "actor": actor, "reclamo": e.get("reclamo") or "", "estado": "plazo" if pl else "sin_fecha" if e.get("sin_fecha") else e["estado"], "fecha": pl or f,
                   "ubigeo": ub, "accion": acc or "Protesta", "unidad": z.get(ub), "medio": e.get("medio") or "", "enlace": e.get("enlace") or "",
                   "titular": e.get("titular") or "", "transporte": transporte, "punto": (e.get("puntos") or [""])[0],
                   "nota": e.get("nota"), "notas": e.get("notas") or [],
                   "hora": e.get("desde_hora") if e["estado"] == "anunciada" and not pl else None}


def dias_de(texto):
    """Días que dura la medida según el titular ("72 horas", "3 días"): 1 si no lo dice, 4 si es indefinida."""
    m = re.search(DURA, texto or "", re.I)
    if not m:
        return 1
    t = m.group(0).lower()
    if t.startswith("indefinid"):
        return 4
    x = next(g for g in m.groups() if g).lower()
    n = {"veinticuatro": 24, "cuarenta y ocho": 48, "setenta y dos": 72, "un": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5}.get(x) or int(x)
    return max(1, round(n / 24)) if "hora" in t else n


LIMPIA = re.compile(r"[_*`\[\]]")  # signos que rompen el Markdown de Telegram


def vias(web, z, desde, cortes=()):
    """Dónde hay cortes en la zona o la ruta del cliente: lo que dicen las notas (frase literal, con medio y hora; un
    lugar una vez) y lo que reporta la SUTRAN (lista vigente de web.json). Del resto del país solo se nombran las
    regiones: las vías por donde no pasa su carga no le sirven. Sin notas con cortes y sin lista de la SUTRAN no se
    dice nada: no se afirma que no hay cortes."""
    todas, prensa = web.get("sutran") or [], []
    from tremor.web import cortes_unicos
    prensa = cortes_unicos(cortes)
    if not (todas or prensa):
        return ""
    # el lugar como lo diría un centro de monitoreo: distrito y, si la frase los nombra, vía, km y sector
    sitio = lambda c: " · ".join(x for x in (mayus(lugar(c["ubigeo"])), LIMPIA.sub("", c.get("via") or "")) if x)
    nota = lambda c: (f"• *{sitio(c)}*: «{LIMPIA.sub('', c['frase'])}» "
                      f"([{c.get('medio') or 'nota'}]({c['enlace']}), {dia(c.get('hora'))} {(c.get('hora') or '')[11:16]})")
    xs = sorted((s for s in todas if s.get("motivo") == "humano" and (s.get("fecha_evento") or "") >= desde
                 and re.search(r"protest|manifest|bloque|\bparo\b|huelga", s.get("titulo") or "", re.I)),  # "humano" también es un bus varado
                key=lambda s: s.get("estado_via") == "normal")
    linea = lambda s: (f"• *{(s.get('distrito') or s.get('provincia') or '').title()} · {s.get('via') or ''} "
                       f"{s.get('km') or ''}*: tránsito {s.get('estado_via') or 'sin dato'} (MTC, no dice si es de esta medida)")
    # Le toca si cae en un distrito, provincia o región de su unidad, su ruta o su área de impacto (colindar no basta
    # para un corte de vía), o si es en una de sus carreteras; ahí se dice en cuál
    vec = getattr(z, "vecinos", ())
    toca = lambda u: u != "00" and len(u) >= 2 and any(k.startswith(u) for k in z if k not in vec)
    suyas, abasto, otras = [], [], []
    for u, etq, texto in ([(c["ubigeo"], por_via(z, c["ubigeo"], "", f"{c.get('via') or ''} {c['frase']}"), nota(c)) for c in prensa]
                          + [(str(s.get("ubigeo") or ""), por_via(z, s.get("ubigeo") or "", s.get("via") or ""), linea(s)) for s in xs]):
        if etq and etq.startswith("en su vía"):
            abasto.append(f"{texto} · {etq.removeprefix('en su vía de abastecimiento ')}")
        elif etq or toca(u):
            etq = etq or next(z[k] for k in z if k not in vec and k.startswith(u))
            suyas.append(f"{texto} · {etq[3:] if etq.startswith('en su ') else 'zona de su unidad ' + etq}")
        elif u not in ("", "00"):
            otras.append(lugar(u[:2]))
    otras = list(dict.fromkeys(otras))
    return ("\n\n🛣 *En su ruta o su área:* " + ("\n" + "\n".join(suyas) if suyas else "ni la prensa ni el MTC reportan por ahora cortes." if todas
                                                  else "ninguno de los cortes que nombra la prensa.")
            + ("\n\n🚚 *En sus vías de abastecimiento:*\n" + "\n".join(abasto) if abasto else "")
            + (f"\n\n📍 *Fuera de su ruta* hay cortes en {', '.join(otras[:-1]) + ' y ' + otras[-1] if len(otras) > 1 else otras[0]}. "
               f"[Ver el mapa]({APP})" if otras else ""))


def suyo(gremio, z):
    """Un gremio le toca al cliente si no nombra ningún lugar (es nacional) o nombra uno de su zona o su ruta."""
    from tremor.web import _lugares, _norm
    us = [u for k, v in _lugares().items() if re.search(rf"\b{re.escape(k)}\b", _norm(gremio)) for u in v]
    return not us or any(k.startswith(u) for u in us for k in z)


def enviada(clave, enviados, notas=()):
    """La clave ya enviada que es este mismo aviso, o None. La clave de una protesta lleva su nombre y su día, y los dos
    cambian cuando llegan más notas (el 17 nov el paro del 16 pasó a "Bloqueo de vías" del 17 y salió como protesta
    nueva). Por eso al avisar se anota también la nota que originó el aviso ("nota:id>clave"): la protesta que hoy
    contiene esa nota (notas: sus ids) es la misma, se llame como se llame. Dos protestas distintas no comparten notas;
    comparar lugar y fecha confundía el paro de transportistas con el de municipales del mismo día."""
    if clave in enviados:
        return clave
    if clave.count(":") != 3 or not clave.startswith("evento:"):  # el plazo que vence es otro aviso de la misma protesta
        return None
    return next((c.split(">", 1)[1] for c in sorted(enviados) if c.startswith("nota:") and c[5:].split(">", 1)[0] in notas), None)


def cambios(web, z, enviados):
    """Seguimiento de lo ya avisado: la protesta se suspendió o postergó, algunos lugares o gremios se retiran, o pasó la
    fecha sin noticia de que se hiciera. Solo de protestas que el cliente ya recibió (enviados: sus claves), un aviso
    por cambio."""
    for e in web["eventos"]:
        f, ub, acc = e.get("fecha_evento") or e.get("fecha_anuncio") or "", str(e["ubigeo"]), e.get("accion") or ""
        orig = enviada(f"evento:{ub}:{acc}:{f}", enviados, e.get("notas") or [])  # el seguimiento se cuelga del aviso que el cliente recibió
        if not orig:
            continue
        # De lo que ya terminó solo se dice cómo acabó (se realizó o se suspendió), y hasta 3 días después; lo que
        # cambia en el camino (quién se retira, correcciones) ya no le sirve a nadie
        vigente = (e.get("hasta") or f) >= hoy()
        reciente = f >= (date.fromisoformat(hoy()) - timedelta(days=3)).isoformat()
        que = f"{acc or 'Protesta'} {'en todo el país' if ub == '00' else 'en ' + lugar(ub)} del {dia(f)}"
        fuente = f"\n\n📰 *Fuente:* [{e.get('medio') or 'nota'}]({e['enlace']})" if e.get("enlace") else ""
        ret = [u for u in e.get("retiran") or [] if u in z]
        todos = e.get("gremios_retiran") or []
        # "empresas de transporte" no es nadie: solo gremios con nombre propio o sigla (19 nov)
        gre = [g for g in todos if suyo(g, z) and re.search(r"[A-ZÁÉÍÓÚÑ]", g[1:])]  # "transportistas del puerto de Paita" no le dice nada a quien opera en el sur
        # los gremios y lugares que ya se avisaron no vuelven a salir aunque cambie la lista o el filtro (19 nov)
        previos = [c for c in enviados if c.startswith(f"retira:{orig}:")]
        nuevos = [x for x in ret + gre if not any(x in c for c in previos)]
        if (e.get("suspendido") or e.get("estado") == "suspendida") and not (vigente or reciente):
            continue
        if e.get("suspendido") or e.get("estado") == "suspendida":
            pos = e.get("postergado")
            yield ("cae:" + orig, f"{'⏸' if pos else '✅'} *PROTESTA {'POSTERGADA' if pos else 'SUSPENDIDA'}*\n_{e.get('titular') or que}_\n\n"
                   f"{que}: según la prensa, {'se postergó; todavía sin nueva fecha' if pos else 'se suspendió o se levantó'}.{fuente}", None)
        # Se avisó que se suspendía y la prensa ya no lo dice (la regla leyó mal una nota, o la corrigieron): se rectifica
        # una vez, mientras la protesta siga anunciada; quedarse callado deja al cliente con un dato falso
        elif "cae:" + orig in enviados and e.get("estado") == "anunciada" and f >= hoy():
            yield ("sigue:" + orig, f"⚠️ *LA PROTESTA SIGUE EN PIE*\n_{e.get('titular') or que}_\n\n"
                   f"{que}: corrige el aviso anterior de suspensión. Según la prensa, la medida se mantiene.{fuente}", None)
        # Se avisó que un gremio o lugar se retiraba y la prensa ya no lo dice (el 16 nov se leyó "se retiraron de la
        # carretera" como retiro del paro): se rectifica una vez
        elif vigente and not (ret or todos) and (falsos := sorted(c for c in enviados if c.startswith(f"retira:{orig}:") and "corrige:" + c not in enviados)):
            yield ("corrige:" + falsos[0], f"⚠️ *CORRECCIÓN: NADIE SE RETIRÓ DE LA PROTESTA*\n_{e.get('titular') or que}_\n\n"
                   f"{que}: corrige el aviso anterior de retiro, que leyó mal una nota. Según la prensa, la medida sigue con sus convocantes.{fuente}", None)
        # lo ya avisado no tapa lo siguiente: el 16 nov el retiro enviado dejó sin salir el "se realizó" del paro
        # solo mientras la protesta no ha terminado: el 19 nov salió "no participan" de un paro que acabó el 18
        elif nuevos and vigente:
            quienes = ", ".join(x if x in gre else mayus(lugar(x)) for x in nuevos)
            r = e.get("retiro_nota") or {}  # la nota que lo dice, no la del anuncio
            yield (f"retira:{orig}:{'-'.join(nuevos)}", f"↩️ *NO PARTICIPAN EN LA PROTESTA*\n_{e.get('titular') or que}_\n\n"
                   f"{que}: según {r.get('medio') or 'la prensa'}, no participan: {quienes}. El resto de la convocatoria sigue."
                   + (f"\n\n📰 *Fuente:* [{r.get('medio') or 'nota'}]({r['enlace']})" if r.get("enlace") else fuente), None)
        # Si la prensa informa que la protesta avisada se hizo, se dice con su fuente. Si no hay noticia, no se manda
        # nada: un aviso con signo de interrogación y sin fuente resta credibilidad
        # solo de lo que se avisó como anunciado (tiene fecha de anuncio anterior) y pasó en los últimos 3 días: lo que ya
        # llegó como ocurrido no se repite (un bloqueo del 4 nov volvió a salir el 11 como "se realizó")
        # la fuente es la nota que dice que ocurrió (hecho), no la del anuncio; sin ella no se afirma nada
        elif (e.get("estado") == "ocurrida" and f and e.get("fecha_anuncio") and e["fecha_anuncio"] < f and (h := e.get("hecho")) and h.get("enlace")
              and (date.fromisoformat(hoy()) - timedelta(days=3)).isoformat() <= f <= hoy()):
            # Mientras dura no "se realizó": está en curso (16 nov: paro de 72 horas avisado como hecho el primer día y sin
            # decir dónde había cortes). Un aviso por día, con las vías que corrobora la SUTRAN
            n, d = dias_de(f"{e.get('titular') or ''} {h.get('titular') or ''}"), (date.fromisoformat(hoy()) - date.fromisoformat(f)).days + 1
            if d <= n:
                if d > 1 and (datetime.now(timezone.utc) - timedelta(hours=5)).hour < 7:  # el día 2 salió a medianoche con los cortes de ayer
                    continue
                hasta = " y es indefinida" if n == 4 else f" y está anunciada hasta el {dia((date.fromisoformat(f) + timedelta(days=n - 1)).isoformat())}" if n > 1 else ""
                yield (f"curso:{orig}:{hoy()}", f"🚧 *PROTESTA EN CURSO{f' · día {d} de {n}' if 1 < n < 4 else ''}*\n_{(h.get('titular') or que).rstrip(' -')}_\n\n"
                       f"{que}: según {h.get('medio') or 'la prensa'}, la medida empezó{hasta}.{vias(web, z, f, e.get("cortes") or [])}\n\n"
                       f"📰 *Fuente:* [{h.get('medio') or 'nota'}]({h['enlace']})", None)
                continue
            if any(c.startswith(f"curso:{orig}:") for c in enviados):  # ya se siguió día a día
                continue
            yield ("hubo:" + orig, f"📍 *SE REALIZÓ*\n_{(h.get('titular') or que).rstrip(' -')}_\n\n{que}: según {h.get('medio') or 'la prensa'}, "
                   f"la medida se llevó a cabo.\n\n📰 *Fuente:* [{h.get('medio') or 'nota'}]({h['enlace']})", None)


REPUTACION = ("Lees menciones recientes de una empresa minera en prensa y radio del Perú (transcripciones con errores). "
              'Responde JSON {"proyecto": "nombre del proyecto o unidad concreta si se distingue; si no, el de la empresa", '
              '"motivos": "1 a 3 frases claras de por qué hablan de la empresa", '
              '"accion": "medida anunciada: qué, quién (por rol, nunca nombres de personas) y cuándo; null si no hay", '
              '"cita": "una frase literal de hasta 25 palabras", "cita_de": "medio y fecha de la cita", '
              '"relevante": "true solo si de verdad hablan de la empresa o su proyecto (conflicto, ambiente, laboral, judicial, '
              'comunidades, operación); false si son homónimos, publicidad o menciones de pasada"}. '
              "Solo con lo que dicen los textos, nada inventado.")


def reputacion(con, alias, semana=None):
    """📣 cuando se dispara lo que se dice de un proyecto de la empresa (índice de ánimo de tremor.animo): menciones y
    tono, y los motivos, la medida anunciada y una cita que escribe el LLM con las 6 menciones más recientes. Sin cupo,
    sale solo con las cifras. Una vez por semana y proyecto.
    ponytail: umbrales a ojo: la base de 8 semanas aún es corta (la radio empezó en noviembre), por eso el alza solo
    cuenta con base ≥ 2 menciones por semana; el pico o la racha negativa (columna aviso) ya vienen calibrados."""
    from tremor.llm import chat_json, SinCuota, RespuestaInvalida
    semana = semana or date.today().strftime("%G-W%V")
    try:
        filas = con.execute("SELECT proyecto, menciones_7d, base_7d, alza, pct_negativo, aviso FROM animo WHERE menciones_7d >= 3").fetchall()
    except sqlite3.OperationalError:
        return
    for proyecto, n, base, alza, neg, aviso in filas:
        if not re.search(alias, proyecto, re.I) or not (neg >= 0.5 or aviso or (base >= 2 and alza >= 2)):
            continue
        ms = con.execute("SELECT n.titular, n.resumen, n.medio, m.fecha, m.tono, n.enlace, m.origen FROM mencion m JOIN nota n ON n.id = m.nota_id "
                         "WHERE m.proyecto = ? ORDER BY m.fecha DESC, m.tono LIMIT 6", (proyecto,)).fetchall()
        lineas = "\n".join(f"- {f} {medio} ({'negativa' if t < 0 else 'positiva' if t > 0 else 'neutra'}): {tit}. {(res or '')[:400]}"
                           for tit, res, medio, f, t, _, _ in ms)
        prensa = next((x for x in ms if x[6] != "radio" and x[5]), None)  # la fuente con enlace legible: una nota, no un stream
        try:
            r = chat_json(con, REPUTACION, f"Empresa o proyecto: {proyecto}\n{lineas}", "reputacion2")
            if not isinstance(r, dict) or not r.get("relevante") or not r.get("motivos"):  # homónimos, publicidad: no es reputación
                continue
            pl = lambda s: re.sub(r"\W+", " ", str(s).lower()).strip()
            if r.get("cita") and pl(r["cita"]) not in pl(lineas):  # la cita va entre comillas: o está tal cual en las menciones o no va
                r["cita"] = None
        except (SinCuota, RespuestaInvalida) as e:
            print(f"  reputación de {proyecto} sin motivos: {str(e)[:80]}")
            if not prensa:  # sin el LLM, la radio sola no basta: muchos alias son homónimos
                continue
            r = {}
        f0 = prensa or ms[0]
        texto = (f"📣 *REPUTACIÓN · {r.get('proyecto') or proyecto}*\n_Se dispara lo que se dice de la empresa en radio y prensa_\n\n"
                 f"📊 {n:.0f} menciones en 7 días" + (f", ×{alza:g} lo habitual" if base >= 1 else "") + f", {neg:.0%} negativas"
                 + (f"\n\n🔎 *Por qué:* {r['motivos']}" if r.get("motivos") else "")
                 + (f"\n\n⚠️ *Medida anunciada:* {r['accion']}" if r.get("accion") else "")
                 + (f"\n\n🗣 «{r['cita']}»" + (f" ({r['cita_de']})" if r.get("cita_de") else "") if r.get("cita") else "")
                 + (f"\n\n📰 *Fuente:* [{prensa[2]}]({prensa[5]})" if prensa else f"\n\n📻 *Oído en:* {f0[2]}, {dia(f0[3])}"))
        yield (f"reputacion:{proyecto}:{semana}", texto, None)


def hoy():
    """La fecha en el Perú (GitHub corre en UTC: después de las 19:00 de Lima ya es mañana)."""
    return (datetime.now(timezone.utc) - timedelta(hours=5)).date().isoformat()


def vias_mtc(con, z, desde):
    """Emergencias viales del COE-MTC en la zona o la ruta: toda manifestación, y en la ruta toda vía interrumpida
    (huaico, derrumbe, accidente): al de logística le sirve igual, pero el aviso dice la causa. Solo lo que sigue en el
    último reporte y empezó desde `desde`: el MTC arrastra restricciones de hace años, que no son noticia."""
    from tremor.mtc import LISTADO
    for id_, motivo, sub, estado, desc, ub, fecha, lat, lng, via, km in con.execute(
            "SELECT id, motivo, submotivo, estado, descripcion, ubigeo, fecha_evento, lat, lng, via, km FROM mtc_via "
            "WHERE visto_ultimo >= ? AND fecha_evento >= ? AND estado IN ('interrumpido', 'restringido')",
            ((datetime.now() - timedelta(hours=6)).isoformat(timespec="seconds"), desde)):  # solo los cortes vigentes
        etq = por_via(z, ub or "", via or "") or z.get(ub or "")
        if not etq:
            continue
        protesta, ruta = motivo == "humano" and sub == "Manifestación", etq.startswith(("en su ruta", "en su vía"))
        if not protesta and not (ruta and estado == "interrumpido"):
            continue
        causa = (sub or "causa sin precisar").lower()
        yield {"clave": f"mtc:{id_}", "estado": "ocurrida", "fecha": fecha, "ubigeo": ub,
               "accion": "Bloqueo de vías" if protesta else f"Vía interrumpida por {causa}", "unidad": etq,
               "medio": "MTC", "enlace": LISTADO, "titular": " ".join(x for x in (causa.capitalize(), "en la", via, km) if x) if via else causa.capitalize(),
               "transporte": False, "punto": ([x.strip() for x in (desc or "").splitlines() if x.strip()][1:2] or [""])[0][:300],  # el hecho, sin las novedades
               "segun": "el MTC",
               "coord": (lat, lng) if lat and lng else None}


DURA = r"\b(\d+|veinticuatro|cuarenta y ocho|setenta y dos)\s+horas|\bindefinid\w*|\b(\d+|un|dos|tres|cuatro|cinco)\s+d[ií]as\b"


def de_radio(con, e):
    """Si la protesta salió solo de la radio: la hora de emisión y la frase donde se nombra la medida (sin ella el aviso no
    dice quién, cuándo ni cuánto dura)."""
    try:  # releída por el LLM (codificar.verificar_radio): solo las concretas, con quiénes, cuándo y duración dichos
        filas = con.execute("SELECT n.publicado, n.resumen, v.quienes, v.cuando, v.duracion FROM nota n JOIN radio_verificada v "
                            "ON v.nota_id = n.id AND v.concreta = 1 WHERE n.consulta = 'radio' AND n.medio = ? AND n.enlace = ? "
                            "ORDER BY n.publicado DESC", (e["medio"], e["enlace"])).fetchall()
    except sqlite3.OperationalError:  # base sin la tabla todavía
        filas = []
    for pub, txt, quienes, cuando, duracion in filas:
        m = re.search(LUCHA, txt or "", re.I)
        if m:
            a, b = max(0, m.start() - 110), m.end() + 140
            return pub, ("…" if a else "") + txt[a:b].strip() + ("…" if b < len(txt) else ""), {"quienes": quienes, "dicho_cuando": cuando, "duracion": duracion}
    return None


def decretos(con, z, dias=7):
    """Estados de emergencia de orden interno (El Peruano) que empiezan en los últimos 7 días y nombran distritos de la
    zona del cliente: restringen reuniones y tránsito, y suelen seguir a un conflicto o a crimen organizado. Un aviso
    por decreto. Sin la tabla (tremor.gobierno emergencias) no hay nada."""
    desde = (date.today() - timedelta(days=dias)).isoformat()
    try:
        filas = con.execute("SELECT id, titulo, causas, inicio, dias, lugares FROM decreto_emergencia WHERE causas IS NOT NULL "
                            "AND inicio >= ? ORDER BY inicio", (desde,)).fetchall()
    except sqlite3.OperationalError:
        return
    for i, titulo, causas, inicio, n, lugares in filas:
        suyos = sorted(set(json.loads(lugares)) & set(z))
        if not suyos:
            continue
        donde = ", ".join(mayus(lugar(u)) for u in suyos[:4]) + (f" y {len(suyos) - 4} distritos más" if len(suyos) > 4 else "")
        motivo = {"crimen": "por criminalidad", "conflicto": "por conflicto social", "conflicto,crimen": "por conflicto social y criminalidad"}.get(causas, "")
        yield (f"emergencia:{i}", f"🚨 *ESTADO DE EMERGENCIA {'PRORROGADO' if 'prorrog' in titulo.lower() else 'EN SU ZONA'}*\n_{titulo}_\n\n"
               f"Rige {n} días desde el {dia(inicio)} {motivo}. En su zona: {donde}.\n\n"
               f"📰 *Fuente:* [El Peruano](https://busquedas.elperuano.pe/dispositivo/NL/{i})", None)


def lentas(con, nombre, ahora_=None):
    """Tramos de su ruta que TomTom mide lentos o cerrados en las últimas 3 horas, con la causa (tiempos.causa). Un
    aviso por tramo y día. Sin la tabla (sin clave de TomTom) no hay nada."""
    hm = lambda s: f"{s // 3600} h {s % 3600 // 60:02d} min" if s >= 3600 else f"{s // 60} min"
    desde = ((ahora_ or datetime.now()) - timedelta(hours=3)).isoformat(timespec="seconds")
    try:
        filas = con.execute("SELECT tramo, hora, segundos, sin_trafico, senal, causa FROM tiempo_viaje WHERE cliente = ? AND hora >= ? "
                            "AND senal IS NOT NULL ORDER BY hora DESC", (nombre, desde)).fetchall()
    except sqlite3.OperationalError:
        return []
    from tremor.tarjeta import tarjeta
    ruta = CADENA.get(nombre, {}).get("tramos", [])
    out, vistos = [], set()
    for tramo, hora, seg, sin, sen, causa in filas:
        if tramo in vistos:
            continue
        vistos.add(tramo)
        if seg <= sin:  # nunca se avisa demora si el número dice lo contrario
            continue
        lima = datetime.fromisoformat(hora).astimezone(timezone(timedelta(hours=-5))).strftime("%H:%M")  # GitHub mide en UTC: decía "17:24" a las 12:24
        cab = "Vía cerrada" if sen.startswith("vía cerrada") else "Desvío en su ruta" if sen.startswith("desvío") else "Ruta lenta"
        png = tarjeta(f"{cab}: {re.sub(r', (\w+)$', r' (\1)', tramo)}", hm(seg), [f"Lo normal: {hm(sin)}", f"Medido a las {lima}"], [], set(),
                      [u for t in ruta[:1] for u in t["ubigeos"][:1]], leyenda="Tramo lento", ruta=ruta, cortes=[tramo],
                      empresa=EMPRESAS[nombre][0]) if ruta and (DATOS / "distritos.geojson").exists() else None
        out.append((f"ruta:{tramo}:{hora[:10]}",
                    f"{'⛔' if cab == 'Vía cerrada' else '🐢'} *{cab.upper()} · {re.sub(r', (\w+)$', r' (\1)', tramo)}*\n"
                    f"_Su ruta de salida tarda {hm(seg)}; lo normal es {hm(sin)} ({hm(seg - sin)} más)_\n\n"
                    f"🛣 *Qué pasa:* {sen[0].upper()}{sen[1:]} (medido a las {lima})\n"
                    f"🔎 *Causa:* {causa or 'causa sin confirmar'}\n\n"
                    f"✅ *Qué hacer*\nConfirmar con sus transportistas antes de despachar y ver rutas u horarios alternos.\n\n"
                    f"🔗 *Conoce más aquí:* {APP}?e={quote(nombre)}", png))
    return out


def radio(con, alias, desde):
    """Fragmentos de radio que nombran a la empresa junto a una medida de lucha."""
    for id_, medio, pub, txt in con.execute("SELECT id, medio, publicado, resumen FROM nota WHERE consulta = 'radio' AND publicado >= ?", (desde,)):
        m = re.search(alias, txt or "", re.I)
        i = max(0, m.start() - 120) if m else 0
        trozo = " ".join(txt[i:i + 280].split()) if m else ""
        if re.search(LUCHA, trozo, re.I):  # la medida, en la misma frase que se le muestra al cliente, no en otra parte del fragmento
            yield {"clave": f"radio:{id_}", "medio": medio, "hora": pub[11:16], "dia": pub[:10], "texto": trozo}


def empujan(razones):
    """De las razones del cambio, solo las que de verdad están sobre lo habitual: el modelo a veces anota como "sube"
    una señal que está por debajo (efecto de combinación), y eso al cliente lo confunde."""
    out = []
    for grupo in razones.split(" · "):
        if not grupo.startswith("sube: "):
            continue
        for p in grupo.removeprefix("sube: ").split("; "):
            p = p.removesuffix(", en la zona en los últimos 3 meses")
            m = re.search(r": (\d+) \(lo habitual, (\d+)\)", p)
            if (m and int(m[1]) > int(m[2])) or (not m and re.search(r"por encima|más protestas|duplicarse", p)):
                out.append(re.sub(r"^(.*?) (?:muy )?por encima de lo habitual en la zona$", r"más \1 que lo habitual", p).replace(" sin paro", ""))
    return out


def riesgo(web, z):
    """Zonas de la empresa cuyo riesgo está claramente sobre lo habitual en esta corrida del modelo."""
    for a in web["alerta"]:
        c = a.get("cambio_zona_ext")
        if a["ubigeo"] in z and z[a["ubigeo"]] != IMPACTO and a.get("operacion_extractiva") and c is not None and c >= SUBE:
            sube = "; ".join(empujan(a.get("razones_cambio_ext") or "")[:3])
            dep, prov, dis = (a["lugar"].title().split(" / ") + ["", ""])[:3]
            base = (a.get("razones_zona_extractivo") or "").split(" · ")[0].removeprefix("en la zona (distrito y vecinos): ")
            for x, y in ((" medidas de fuerza en 12 meses", " paros, bloqueos u otras medidas de fuerza en el último año"),
                         (" casos activos", " conflictos activos ante la Defensoría del Pueblo"), (" caso activo", " conflicto activo ante la Defensoría del Pueblo")):
                base = base.replace(x, y)
            yield {"clave": f"riesgo:{web['mes_base']}:{a['ubigeo']}", "ubigeo": a["ubigeo"], "lugar": f"{dis} ({prov}, {dep})", "unidad": z[a["ubigeo"]],
                   "propio": z[a["ubigeo"]] and a["ubigeo"] in {u for u, n in z.items() if not n.startswith("en su ruta")},
                   "p": a["prob_zona_extractivo"], "normal": a["normal_zona_ext"], "sube": sube, "base": base, "ventana": web["ventana"]}


def lugar(ub):
    return "lugar sin precisar" if ub in (None, "", "00") else NOMBRE.get(ub, ub).title().replace("Provincia De", "la provincia de")


def meses(v):
    """'2026-10 a 2026-12' → 'octubre a diciembre de 2026'."""
    largo = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
    a, b = v.split(" a ")
    return f"{largo[int(a[5:7]) - 1]} a {largo[int(b[5:7]) - 1]} de {b[:4]}"


def dia(f):
    return f"{int(f[8:10])} {MESES[int(f[5:7]) - 1]}" if f and len(f) >= 10 else "fecha sin precisar"


APP = "https://nicosil02.github.io/tremor/app.html"


def pct(x):
    return f"{round(x * 100)}%"


def mayus(s):
    return s[:1].upper() + s[1:]  # .capitalize() bajaría "Candarave" a "candarave"


def piezas(nombre, evs, rad, rie, unidad, vecinos, tramos):
    """Un aviso por pieza, como las alertas de monitoreo: tarjeta (imagen con mapa real) y un texto por subtítulos
    (zona, periodo, nivel, qué puede pasar, por qué, qué hacer, enlace). unidad: {ubigeo: unidad} de sus operaciones;
    tramos: ubigeos de su ruta. Devuelve [(clave, texto, png o None)]."""
    from tremor.tarjeta import nivel, tarjeta
    suyos = list(unidad)
    camino, empresa = CADENA.get(nombre, {}).get("tramos", []), EMPRESAS[nombre][0]
    salida = [u for t in camino[:1] for u in t["ubigeos"][:1]]  # donde arranca su ruta: la mina
    cortados = lambda foco: [t["nombre"] for t in camino if set(t["ubigeos"]) & foco]
    cerca = lambda u, propios=(): list(dict.fromkeys([u, *vecinos.get(u, []), *propios]))  # el distrito, sus vecinos y su unidad
    vinetas = lambda s: [f"• {x.strip()[0].upper()}{x.strip()[1:]}" for x in re.split(r";\s*", s or "") if x.strip()]
    out = []
    for r in rie:
        n = nivel(r["p"])[0]
        ruta = r["unidad"].startswith("en su ruta")
        donde = r["unidad"].replace("en su ruta, tramo", "en su ruta de salida, tramo") if ruta else f"en la zona de su unidad {r['unidad']}"
        dis = r["lugar"].split(" (")[0]
        porque = vinetas(r["base"]) + vinetas(r["sube"])
        texto = (f"🔺 *ALERTA DE RIESGO · {dis}*\n"
                 f"_Sube el riesgo de conflicto {donde}_\n\n"
                 f"📍 *Zona:* {r['lugar']}\n"
                 f"🗓 *Periodo:* {meses(r['ventana'])}\n"
                 f"📈 *Nivel:* {n}, {pct(r['p'])} (lo habitual en la zona es {pct(r['normal'])})\n\n"
                 f"⚠️ *¿Qué puede pasar?*\nUn paro, bloqueo o toma contra una operación minera en el distrito o sus vecinos. "
                 f"Todavía no hay una protesta anunciada contra la empresa.\n\n"
                 + ("🔎 *¿Por qué sube?*\n" + "\n".join(porque) + "\n\n" if porque else "")
                 + "✅ *Qué hacer*\nReforzar el seguimiento de la zona y el diálogo con las comunidades vecinas.\n\n"
                 f"🔗 *Conoce más aquí:* {APP}?e={quote(nombre)}&d={r['ubigeo']}")
        mapa = cerca(r["ubigeo"], [u for u, x in unidad.items() if x == r["unidad"]])
        png = tarjeta(f"Sube el riesgo de conflicto en {dis}", pct(r["p"]), [f"Nivel {n.lower()}", meses(r["ventana"]).capitalize()],
                      mapa, {r["ubigeo"]}, [u for u in suyos if u in mapa], p=r["p"], ruta=camino,
                      cortes=cortados({r["ubigeo"]}), empresa=empresa)
        out.append((r["clave"], texto, png))
    for e in sorted(evs, key=lambda e: e["estado"] != "anunciada"):
        cuando = {"anunciada": f"Anunciada para el {dia(e['fecha'])}" + (f", {e['hora']}" if e.get("hora") else ""), "plazo": f"Plazo que vence el {dia(e['fecha'])}",
                  "sin_fecha": f"Anunciada el {dia(e['fecha'])}, todavía sin fecha"}.get(e["estado"], f"Ocurrió el {dia(e['fecha'])}")
        ruta = (e["unidad"] or "").startswith("en su ruta")
        prov = [x for x in unidad if len(e["ubigeo"]) == 4 and x.startswith(e["ubigeo"])]  # protesta ubicada solo en la provincia
        if prov and not e["unidad"]:
            e = {**e, "unidad": ", ".join(dict.fromkeys(unidad[x] for x in prov))}
        fuerza = bool(re.search(r"paro|huelga|bloque|toma|invasi|enfrent", (e["accion"] or "").lower()))
        donde = ("Todo el país" if e["ubigeo"] == "00" else mayus(lugar(e["ubigeo"]))
                 + (f", {e['unidad'].replace('en su ruta, tramo', 'en su ruta de salida, tramo')}" if ruta
                    else f", {e['unidad']}" if (e["unidad"] or "").startswith("en su ") else f", zona de su unidad {e['unidad']}" if e["unidad"] else ""))
        abasto = (e["unidad"] or "").startswith("en su vía")
        efecto = ("Puede frenar sus despachos de concentrado y la llegada de insumos." if e["transporte"]
                  else "Puede demorar la llegada de insumos y de personal." if abasto
                  else "Puede cortar el paso de sus camiones por ese tramo." if ruta else "Puede afectar el acceso y la operación de su unidad." if fuerza
                  else "Es un reclamo hacia la operación que puede escalar a un paro o bloqueo.")
        hacer = ("Avisar a sus proveedores y revisar el stock de insumos críticos." if abasto
                 else "Adelantar o reprogramar despachos y coordinar con sus transportistas rutas y horarios." if e["transporte"] or ruta
                 else "Confirmar con relaciones comunitarias y seguridad, y seguir la convocatoria." if fuerza
                 else "Revisar el pedido con relaciones comunitarias y preparar una respuesta antes de que escale.")
        oido = e.get("dicho")  # solo la radio: sin nota escrita, se cita lo que se dijo al aire
        fuente = (f"{e['medio']}, en vivo el {dia(e['emitido'])} a las {e['emitido'][11:16]}" if oido
                  else f"[{e['medio']}]({e['enlace']})" if e["enlace"] else e["medio"])
        enlace = f"{APP}?e={quote(nombre)}" + (f"&d={e['ubigeo']}" if len(e["ubigeo"]) == 6 else "")
        corte = (e["accion"] or "").startswith("Vía interrumpida")  # huaico, derrumbe, accidente (MTC): no es protesta
        cab = (f"🛑 *VÍA INTERRUMPIDA · {e['accion'][21:].capitalize()}*" if corte else f"📻 *MENCIÓN EN RADIO · {e['accion']}*" if oido
               else f"🚧 *ALERTA DE PROTESTA · {e['accion'] or 'Protesta'}*")
        dura = e.get("duracion") or (m.group(0) if (m := re.search(DURA, f"{e['titular']} {oido or ''}", re.I)) else None)
        quien = ((f"👥 *Quiénes:* {e.get('quienes') or e['actor']}\n" if e.get("quienes") or e.get("actor") else "")
                 + (f"🗣 *Fecha que dijo la radio:* {e['dicho_cuando']}\n" if e.get("dicho_cuando") else "") + (f"📣 *Por qué:* reclamo {e['reclamo'].lower()}\n" if e.get("reclamo") else "")
                 + ("" if corte else f"⏱ *Duración:* {dura or 'no se informó'}\n"))
        texto = (f"{cab}\n"
                 f"_{e['titular'] or e['accion']}_\n\n"
                 f"📍 *Dónde:* {donde}\n"
                 f"🗓 *Cuándo:* {cuando}\n" + quien + "\n"
                 + (f"🎙 *Qué se dijo:* «{oido}»\n_Solo lo dijo la radio; no hay nota escrita que lo confirme._\n\n" if oido else "") +
                 f"⚠️ *¿Qué puede pasar?*\n{efecto}" + (f"\nSegún {e.get('segun', 'la prensa')}: {e['punto']}" if e["punto"] else "") + "\n\n"
                 f"✅ *Qué hacer*\n{hacer}\n\n"
                 f"📰 *Fuente:* {fuente}\n"
                 f"🔗 *Conoce más aquí:* {enlace}")
        nacional = e["ubigeo"] == "00" and e["transporte"]  # paro de transportistas: toda su ruta, sin distritos sueltos
        foco = {u for u in [e["ubigeo"]] if len(u) == 6}
        propios = [u for u, x in unidad.items() if x == e["unidad"]]
        if len(e["ubigeo"]) == 4:  # provincia: se pinta entera
            foco = {u for u in vecinos if u.startswith(e["ubigeo"])}
        mapa = (list(tramos) or suyos) if e["ubigeo"] == "00" else cerca(e["ubigeo"], propios) if len(e["ubigeo"]) == 6 else [*foco, *prov]
        cortes = [t["nombre"] for t in camino] if nacional else cortados(foco)
        cifra, sub = ((dia(e["fecha"]), ["Fecha del anuncio", "Todavía sin fecha de protesta"]) if e["estado"] == "sin_fecha"
                      else (dia(e["fecha"]), [cuando.split(" para el")[0].split(" el ")[0], "Todo el país" if e["ubigeo"] == "00" else mayus(lugar(e["ubigeo"]))]))
        png = tarjeta(re.sub(r",? según .*$", "", e["titular"] or e["accion"]), cifra, sub, [] if nacional and camino else mapa, foco,
                      [u for u in suyos if u in mapa or (cortes and u in salida)],
                      leyenda="Su ruta de salida" if e["ubigeo"] == "00" else "Lugar del corte" if corte else "Lugar de la protesta",
                      ruta=camino, cortes=cortes, empresa=empresa, punto=e.get("coord")) if mapa else None
        out.append((e["clave"], texto, png))
    for r in rad:
        out.append((r["clave"], f"📻 *MENCIÓN EN RADIO · {r['medio']}*\n\n🗓 *Cuándo:* {dia(r['dia'])}, {r['hora']}\n"
                                f"🗣 *Qué dijo:* «{r['texto']}»", None))
    return out


def enviar(texto, png=None):
    """Telegram con Markdown: la imagen con el texto al pie (si pasa de 1024 caracteres, la imagen y luego el texto);
    si un * o _ suelto rompe el formato, reintenta en texto plano. Sin claves, imprime y guarda la imagen."""
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not (token and chat):
        print(texto, "\n")
        if png:
            (DATOS / "exportes" / f"aviso_{abs(hash(texto)) % 10**6}.png").write_bytes(png)
        return False
    api = f"https://api.telegram.org/bot{token}"
    for modo in ("Markdown", None):
        extra = {"parse_mode": modo} if modo else {}
        if png and len(texto) <= 1024:
            r = requests.post(f"{api}/sendPhoto", timeout=60, files={"photo": ("aviso.png", png, "image/png")},
                              data={"chat_id": chat, "caption": texto, **extra})
        else:
            if png:
                requests.post(f"{api}/sendPhoto", timeout=60, files={"photo": ("aviso.png", png, "image/png")}, data={"chat_id": chat})
                png = None  # si el texto falla en Markdown, el reintento no repite la imagen
            r = requests.post(f"{api}/sendMessage", timeout=20,
                              data={"chat_id": chat, "text": texto[:4096], "disable_web_page_preview": True, **extra})
        if r.ok:
            return True
    print("Telegram rechazó el mensaje:", r.status_code)
    return False


def ya_enviados(con):
    """{"clave|empresa"} como textos. Antes era un set de filas de la base (sqlite3.Row), que nunca son iguales a una
    tupla: ningún aviso se reconocía como enviado y cada corrida los mandaba todos otra vez."""
    return {f"{c}|{e}" for c, e in con.execute("SELECT clave, empresa FROM aviso_enviado")}


def main(dias=7, reenviar=False, muestra=False, simulacro=False):  # 7: GitHub a veces corre el workflow pocas veces al día
    """muestra: las piezas de las 7 empresas en datos/exportes/muestra/ (imagen y texto), sin enviar nada; para revisarlas
    a ojo antes de cambiar el formato. simulacro: imprime lo que saldría ahora ("SALDRIA clave" y el texto) sin enviar
    ni anotar nada; .github/workflows/simulacro.yml lo corre en cada PR con la base del vigilante."""
    con = conectar()
    con.execute("CREATE TABLE IF NOT EXISTS aviso_enviado (clave TEXT, empresa TEXT, enviado TEXT, PRIMARY KEY (clave, empresa))")
    web = json.load(open(DATOS / "exportes" / "web.json", encoding="utf-8"))
    desde = (date.today() - timedelta(days=dias)).isoformat()
    for nombre, (empresa, alias) in EMPRESAS.items():
        if nombre != CLIENTE and not muestra:
            continue
        z = cliente(con, nombre, web["vecinos"])
        unidad = dict(con.execute("SELECT ubigeo, unidad FROM operacion WHERE lower(empresa) LIKE ?", (f"%{empresa}%",)).fetchall())
        tramos = [u for t in CADENA.get(nombre, {}).get("tramos", []) for u in t["ubigeos"]]
        enviados = {c for (c,) in con.execute("SELECT clave FROM aviso_enviado WHERE empresa = ?", (nombre,))}
        vistos = set() if reenviar or muestra else enviados  # --reenviar: prueba
        nuevo = lambda xs: [x for x in xs if not enviada(x["clave"], vistos, x.get("notas") or [])]
        evs, rad, rie = nuevo([*eventos(web, z, alias, desde), *vias_mtc(con, z, desde)]), nuevo(radio(con, alias, desde)), nuevo(riesgo(web, z))
        nota_de = {e["clave"]: e.get("nota") for e in evs if e["clave"].count(":") == 3}
        for e in evs:
            if r := de_radio(con, e):
                e["emitido"], e["dicho"], extra = r
                e.update({k: v for k, v in extra.items() if v})
        ruta = [x for x in [*lentas(con, nombre), *decretos(con, z), *cambios(web, z, enviados), *([] if simulacro else reputacion(con, alias))]  # reputación gasta LLM
                if not enviada(x[0], vistos)]
        for clave, texto, png in [*piezas(nombre, evs, rad, rie, unidad, web["vecinos"], tramos), *ruta]:
            if muestra:
                d = DATOS / "exportes" / "muestra"; d.mkdir(parents=True, exist_ok=True)
                base = f"{nombre}_{clave}".replace(":", "_").replace(" ", "_")
                (d / f"{base}.txt").write_text(texto, encoding="utf-8")
                if png:
                    (d / f"{base}.png").write_bytes(png)
                continue
            if simulacro:
                print(f"SALDRIA {clave}\n{texto}\n", flush=True)
                continue
            if enviar(texto, png):
                print(f"  aviso enviado a {nombre}: {clave}")  # la clave, no el texto: para auditar repetidos en el log
                con.execute("INSERT OR IGNORE INTO aviso_enviado VALUES (?, ?, ?)", (clave, nombre, ahora()))
                if nota_de.get(clave):  # la nota que originó el aviso: su identidad si el evento cambia de nombre o de día (enviada)
                    con.execute("INSERT OR IGNORE INTO aviso_enviado VALUES (?, ?, ?)", (f"nota:{nota_de[clave]}>{clave}", nombre, ahora()))
                con.commit()
    # en CSV para que la corrida siempre publique la base cuando se avisó algo (si no, la siguiente reenvía lo mismo)
    if simulacro:
        return
    with open(DATOS / "exportes" / "aviso_enviado.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("clave", "empresa", "enviado"), *con.execute("SELECT * FROM aviso_enviado ORDER BY enviado")])


if __name__ == "__main__":
    main(int(sys.argv[sys.argv.index("--dias") + 1]) if "--dias" in sys.argv else 7, "--reenviar" in sys.argv, "--muestra" in sys.argv, "--simulacro" in sys.argv)
