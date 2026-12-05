import sqlite3

from tremor.avisos import empujan, eventos, zona


def test_empujan_descarta_lo_que_esta_bajo_lo_habitual():
    r = ("sube: medidas de fuerza en la zona en los últimos 3 meses: 1 (lo habitual, 2) · sube: casos nuevos: 3 (lo habitual, 0)"
         "; señales cerca de lo habitual · baja: algo: 5 (lo habitual, 1) · sube: en octubre suele haber más protestas")
    assert empujan(r) == ["casos nuevos: 3 (lo habitual, 0)", "en octubre suele haber más protestas"]


def test_eventos_en_la_zona_o_que_nombran_a_la_empresa():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE operacion (empresa, unidad, tipo, ubigeo, etapa);
        INSERT INTO operacion VALUES ('MINERA LAS BAMBAS S.A.', 'Las Bambas', 'mineria', '030506', 'operación');
        CREATE TABLE evento_prensa (id, estado, fecha_anuncio, fecha_evento, ubigeo, accion, empresa, operacion, tipo_conflicto, actor);
        INSERT INTO evento_prensa VALUES (1, 'anunciada', '2026-11-08', '2026-11-12', '030501', 'Paro', NULL, NULL, 'otro', NULL),
                                         (2, 'ocurrida', NULL, '2026-11-08', '150101', 'Marcha', NULL, NULL, 'otro', NULL),
                                         (3, 'ocurrida', NULL, '2026-11-08', '04', 'Bloqueo', 'Minera Las Bambas', NULL, 'otro', NULL),
                                         (4, 'anunciada', '2026-10-01', '2026-10-02', '030506', 'Paro', NULL, NULL, 'otro', NULL);
        CREATE TABLE evento_nota (evento_id, nota_id); CREATE TABLE nota (id, medio, enlace, titular);
""")
    z = zona(con, "minera las bambas", {"030506": ["030501"]})
    assert z == {"030506": "Las Bambas", "030501": "Las Bambas"}
    ev = lambda i, est, f, ub, acc, emp=None, actor=None, **k: {"id": i, "estado": est, "fecha_evento": f, "ubigeo": ub, "accion": acc,
                                                                  "empresa": emp, "actor": actor, "tipo_conflicto": "otro", **k}
    web = {"eventos": [ev(1, "anunciada", "2099-11-12", "030501", "Paro"), ev(2, "ocurrida", "2026-11-08", "150101", "Marcha"),
                       ev(3, "ocurrida", "2026-11-08", "04", "Bloqueo", "Minera Las Bambas"), ev(4, "anunciada", "2026-10-02", "030506", "Paro"),
                       ev(5, "anunciada", "2099-11-10", "00", "Marcha", actor="Transportistas urbanos", urbano=True),
                       ev(6, "anunciada", "2026-11-03", "00", "Paro", actor="Transportistas de carga"),
                       ev(7, "anunciada", "2099-11-12", "030506", "Paro", suspendido=True),
                       ev(8, "ocurrida", "2026-11-08", "030506", "Bloqueo", leida=False)]}
    assert [e["clave"] for e in eventos(web, z, r"las bambas", "2026-11-01")] == ["evento:030501:Paro:2099-11-12"]  # por contenido (el id cambia al reagrupar); el bloqueo del 8 nov ya pasó: no se avisa


def test_focos():
    import sqlite3
    from tremor.web import focos
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE egpp_evento (ubigeo TEXT, actor TEXT, capital_por_defecto INT)")
    con.executemany("INSERT INTO egpp_evento VALUES (?,?,?)", [("040108", "Transportistas de carga", 0)] * 3
                    + [("040128", "Transportistas de carga", 0), ("040101", "Transportistas de carga", 1)])
    assert focos(con) == {"04|Transportistas de carga": [["040108", 3], ["040128", 1]]}


def test_leer_adhesiones():
    from tremor.web import leer
    x = leer("Paro nacional de carga. La convocatoria tiene el respaldo de bases de Huacho, Barranca y Chiclayo. "
             "El gremio de Sullana no se sumará a la medida.")
    assert "150801" in x["adhieren"] and "1502" in x["adhieren"] and "1401" in x["adhieren"]
    assert "2006" in x["retiran"] and "2006" not in x["adhieren"]
    assert not x["suspendido"] and not x["urbano"]
    assert leer("Transportistas suspenden el paro tras acuerdo con el MTC")["suspendido"]
    assert leer("Movilización contra la extorsión y asesinatos de choferes")["urbano"]
    assert not leer("Alza de combustibles afecta a transportistas")["urbano"]
    assert not leer("Transporte de carga pesada y mototaxistas anuncian paro en Piura")["urbano"]
    assert leer("La protesta bloqueó vías, entre ellas un tramo de la carretera Central. Exigen agua.")["puntos"] == ["La protesta bloqueó vías, entre ellas un tramo de la carretera Central."]


def test_plazo_y_juntar():
    from datetime import date
    from tremor.web import juntar, plazo
    t = "El Comité de Lucha dio plazo hasta el jueves 12 de noviembre para que el ministro llegue a Huánuco. Paro el 4 de noviembre."
    assert plazo(t, date(2026, 11, 9)) == "2026-11-12"
    assert plazo("Paro el 4 de noviembre", date(2026, 11, 9)) is None
    base = {"fecha_evento": "2026-11-04", "reclamo": "Servicios", "adhieren": [], "retiran": [], "puntos": [], "suspendido": False, "plazo": None}
    evs = [{**base, "ubigeo": "1001", "accion": "Paro", "actor": "Pobladores", "n_notas": 20},
           {**base, "ubigeo": "10", "accion": "Paro", "actor": "Transportistas de carga", "n_notas": 1, "plazo": "2026-11-12"},
           {**base, "ubigeo": "2301", "accion": "Paro", "actor": "Pobladores", "n_notas": 3}]
    j = juntar(evs)
    assert len(j) == 2 and j[0]["n_notas"] == 21 and j[0]["ubigeo"] == "1001" and j[0]["plazo"] == "2026-11-12"


def test_dia_dicho():
    from tremor.web import dia_dicho
    assert dia_dicho("Aplazan paro y convocan marcha para el martes 20", "2026-11-20") == "2026-10-20"
    assert dia_dicho("Paro el miércoles 4", "2026-11-04") == "2026-11-04"
    assert dia_dicho("Paro nacional", "2026-11-16") == "2026-11-16"


def test_provincia_nombrada():
    from tremor.web import provincia_nombrada
    assert provincia_nombrada("Frente de Defensa de Datem del Marañón anuncia movilizaciones", "1601") == "1607"
    assert provincia_nombrada("Paro en Iquitos", "1601") == "1601"
    assert provincia_nombrada("Bloqueo en Datem del Marañón", "160701") == "160701"


def test_tarjeta_png():
    import pytest
    from tremor.db import DATOS
    if not (DATOS / "distritos.geojson").exists():
        pytest.skip("sin límites distritales")
    from tremor.tarjeta import tarjeta
    png = tarjeta("Prueba", "49%", ["Nivel alto", "Octubre a diciembre"], ["080803"], {"080803"}, [], p=0.49)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"


def test_juntar_focos():
    from tremor.web import juntar
    base = {"adhieren": [], "retiran": [], "puntos": [], "suspendido": False, "plazo": None, "reclamo": None}
    lima = [{**base, "fecha_evento": "2026-11-10", "ubigeo": "15", "accion": "Paro", "actor": "Transportistas urbanos", "n_notas": 5},
            {**base, "fecha_evento": "2026-11-10", "ubigeo": "00", "accion": "Paro", "actor": "Transportistas urbanos", "n_notas": 2},
            {**base, "fecha_evento": "2026-11-16", "ubigeo": "00", "accion": "Paro", "actor": "Transportistas de carga", "n_notas": 3}]
    j = juntar(lima)
    assert len(j) == 2 and [x["ubigeo"] for x in j if x["n_notas"] == 7] == ["15"]
    piura = [{**base, "fecha_evento": "2026-11-07", "ubigeo": "200604", "accion": "Bloqueo", "actor": "Pobladores", "n_notas": 2, "reclamo": "Servicios"},
             {**base, "fecha_evento": "2026-11-06", "ubigeo": "20", "accion": "Petición", "actor": "Pobladores", "n_notas": 1, "reclamo": "Servicios"}]
    assert len(juntar(piura)) == 2


def test_urbano_por_rutas():
    from tremor.web import juntar, leer
    assert leer("Lima: más de 50 empresas suspenderán rutas por protesta")["urbano"]
    base = {"adhieren": [], "retiran": [], "puntos": [], "suspendido": False, "plazo": None, "reclamo": None}
    j = juntar([{**base, "fecha_evento": "2026-11-10", "ubigeo": "15", "accion": "Paro", "actor": "Transportistas urbanos", "n_notas": 5},
                {**base, "fecha_evento": "2026-11-09", "ubigeo": "15", "accion": "Paro", "actor": "Comerciantes", "n_notas": 1, "urbano": True}])
    assert len(j) == 1 and j[0]["n_notas"] == 6


def test_cola_prioriza_carga(monkeypatch):
    import tremor.prensa.historia as H
    monkeypatch.setattr(H, "_lugares_con_operacion", lambda con: None)
    filas = [("a", "Vecinos protestan por la tala de árboles", "", "2026-11-09", None, "rss"),
             ("b", "Transportistas de carga pesada anuncian paro nacional de 72 horas", "", "2026-11-03", None, "rss")]
    assert [r[0] for r in H.ordenar(None, filas)][0] == "b"
    # y antes que todo, lo de la empresa que recibe los avisos, aunque sea más viejo
    monkeypatch.setattr(H, "_del_que_recibe_avisos", lambda con: lambda t: "challhuahuacho" in t)
    filas.append(("c", "Comuneros de Challhuahuacho anuncian asamblea", "", "2026-11-01", None, "rss"))
    assert [r[0] for r in H.ordenar(None, filas)][0] == "c"


def test_por_reglas():
    from tremor.prensa.codificar import por_reglas
    c = por_reglas("VIDEO | Transportistas de carga anuncian paro nacional de 72 horas", "En Lima el gremio...", "2026-11-03")
    assert (c["estado"], c["ubigeo"], c["actor"], c["accion"]) == ("anunciada", None, "Transportistas de carga", "Paro")
    c = por_reglas("Paro de transportistas en Lima este 10 de noviembre: conoce qué líneas", "", "2026-11-09T18:02")
    assert (c["estado"], c["fecha_evento"], c["actor"]) == ("anunciada", "2026-11-10", "Transportistas urbanos")
    c = por_reglas("Huánuco: protestas por falta de agua estallan en bloqueos y choques", "anuncio publicidad tumbes", "2026-11-06")
    assert (c["estado"], c["ubigeo"]) == ("ocurrida", "1001")
    assert por_reglas("Paro de transporte en Lima este 10 de octubre", "", "2026-11-09") is None  # nota vieja


def test_por_reglas_dia_sin_mes():
    from tremor.prensa.codificar import por_reglas
    c = por_reglas("¿Qué se sabe sobre el paro de transportistas en Arequipa?", "evalúan sumarse a una paralización convocada "
                   "a nivel nacional para los días 16, 17 y 18", "2026-11-06T11:11")
    assert (c["estado"], c["fecha_evento"], c["ubigeo"]) == ("anunciada", "2026-11-16", "0401")


def test_por_reglas_rango():
    from tremor.prensa.codificar import por_reglas
    c = por_reglas("Transportistas de carga pesada anuncian paro nacional del 16 al 18 de noviembre", "", "2026-11-03")
    assert c["fecha_evento"] == "2026-11-16" and c["ubigeo"] is None


def test_por_reglas_dia_del_mes_siguiente():
    from tremor.prensa.codificar import por_reglas
    c = por_reglas("Transportistas de Arequipa anuncian paro", "se acatará los días 3 y 4", "2026-11-28")
    assert c["fecha_evento"] == "2026-12-03"


def test_vias_del_mtc_en_zona_o_ruta():
    import sqlite3
    from tremor.avisos import vias_mtc
    from tremor.db import ahora
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE mtc_via (id, motivo, submotivo, estado, descripcion, ubigeo, fecha_evento, visto_ultimo, lat, lng, via, km)")
    fila = lambda id_, motivo, sub, estado, ub, fecha="2026-11-10", visto=None: (
        id_, motivo, sub, estado, f"Causa - {sub}\nDetalle del reporte", ub, fecha, visto or ahora(), None, None, "PE-34A", "Km 20")
    con.executemany("INSERT INTO mtc_via VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
        fila("A", "humano", "Manifestación", "restringido", "040108"),          # protesta en la ruta, aunque solo restrinja
        fila("B", "natural", "Huaico", "interrumpido", "040108"),
        fila("C", "humano", "Accidente de tránsito", "restringido", "040108"),  # no es protesta y solo restringe: no
        fila("D", "humano", "Manifestación", "interrumpido", "100111"),         # fuera de la zona
        fila("E", "natural", "Derrumbe", "interrumpido", "040108", fecha="2020-02-28"),          # el MTC la arrastra desde 2020: no es noticia
        fila("F", "natural", "Huaico", "normal", "040108"),                     # ya se restableció
        fila("G", "natural", "Huaico", "interrumpido", "040108", visto="2026-11-01T00:00:00")])  # ya no está en el último reporte
    z = {"040108": "en su ruta, tramo Puerto de Matarani"}
    xs = {x["clave"]: x for x in vias_mtc(con, z, "2026-11-09")}
    assert {k: x["accion"] for k, x in xs.items()} == {"mtc:A": "Bloqueo de vías", "mtc:B": "Vía interrumpida por huaico"}
    assert xs["mtc:B"]["titular"] == "Huaico en la PE-34A Km 20" and xs["mtc:B"]["punto"] == "Detalle del reporte"


def test_ruta_lenta_un_aviso_por_tramo():
    import sqlite3
    from datetime import datetime
    from tremor.avisos import lentas
    con = sqlite3.connect(":memory:")
    assert lentas(con, "Bateas") == []  # sin clave de TomTom no hay tabla
    con.execute("CREATE TABLE tiempo_viaje (cliente, tramo, hora, segundos, sin_trafico, metros, cierre, senal, causa)")
    con.executemany("INSERT INTO tiempo_viaje VALUES ('Bateas', ?, ?, ?, 7200, 0, 0, ?, ?)", [
        ("Puerto de Matarani, zinc", "2026-11-10T11:00:00", 13000, "tarda 1.8 veces lo normal", "lluvia fuerte: 25 mm en 6 horas"),
        ("Puerto de Matarani, zinc", "2026-11-10T10:00:00", 12000, "tarda 1.7 veces lo normal", None),   # el mismo tramo, antes
        ("Bajada a Arequipa", "2026-11-10T11:00:00", 7100, "vía cerrada", None),   # 16 nov: "cerrada" pero tarda menos: no avisa
        ("Lima, plomo", "2026-11-10T11:00:00", 7300, None, None)])                                       # normal: no avisa
    (clave, texto, _), = lentas(con, "Bateas", datetime(2026, 11, 10, 12))
    assert clave == "ruta:Puerto de Matarani, zinc:2026-11-10"
    assert "Puerto de Matarani (zinc)" in texto and "3 h 36 min" in texto and "lluvia fuerte" in texto
    assert "RUTA LENTA" in texto and "1 h 36 min más" in texto


def test_seguimiento_de_lo_avisado():
    from tremor.avisos import cambios, hoy
    from datetime import date, timedelta
    ayer = (date.fromisoformat(hoy()) - timedelta(days=1)).isoformat()
    ev = lambda **k: {"ubigeo": "040701", "accion": "Paro", "fecha_evento": "2026-12-01", "estado": "anunciada", **k}
    web = {"eventos": [ev(suspendido=True, postergado=True), ev(accion="Marcha", retiran=["040108", "150101"], gremios_retiran=["transportistas de carga de Islay"]),
                       ev(accion="Bloqueo", fecha_evento=ayer, fecha_anuncio="2026-11-01", estado="ocurrida", medio="RPP", enlace="https://x.pe/anuncio",
                          hecho={"medio": "RPP", "enlace": "https://x.pe/b", "titular": "Bloquean la vía"}, gremios_retiran=["gremio X"]), ev(accion="Toma", suspendido=True)]}
    z = {"040701": "Cailloma", "040108": "en su ruta"}
    enviados = {"evento:040701:Paro:2026-12-01", "evento:040701:Marcha:2026-12-01", f"evento:040701:Bloqueo:{ayer}",
                f"retira:evento:040701:Bloqueo:{ayer}:gremio X"}   # el retiro ya avisado no tapa el "se realizó"
    xs = {c.split(":")[0]: t for c, t, _ in cambios(web, z, enviados)}
    assert set(xs) == {"cae", "retira", "hubo"}            # la toma no se avisó antes: su suspensión tampoco
    assert "SE REALIZÓ" in xs["hubo"] and "https://x.pe/b" in xs["hubo"] and "anuncio" not in xs["hubo"]  # la fuente es la nota del hecho
    assert "POSTERGADA" in xs["cae"] and "La Joya" in xs["retira"] and "transportistas de carga de Islay" in xs["retira"] and "Lima" not in xs["retira"]


def test_corte_en_su_carretera_o_su_via_de_abastecimiento():
    """Un corte le toca por la carretera, no solo por el distrito: en su ruta (código de la SUTRAN o nombre en la nota),
    en una vía de abastecimiento (aparte), y colindar con la unidad no basta."""
    from tremor.avisos import Zona, cambios, hoy, por_via
    z = Zona({"080801": "en su ruta, tramo Espinar", "030506": "Las Bambas", "030501": "Las Bambas"})
    z.vecinos = frozenset({"030501"})
    z.vias = [("en su ruta, tramo Espinar", "PE-3SG", {"08", "03"}), ("en su vía de abastecimiento Panamericana Sur", "PE-1S", {"04", "11"})]
    assert por_via(z, "080705", "PE-3SG") and por_via(z, "080705", "", "Bloquean el Corredor Minero del Sur") and not por_via(z, "150101", "PE-3SG")
    assert not por_via(z, "080705", "PE-3S") and not por_via(z, "080705", "", "la PE-3S está bloqueada")
    e = {"ubigeo": "00", "accion": "Paro", "fecha_evento": hoy(), "fecha_anuncio": "2026-01-01", "estado": "ocurrida",
         "titular": "Ratifican paro de 72 horas", "hecho": {"medio": "Diario X", "enlace": "https://x.pe/inicia", "titular": "Inicia el paro"}}
    c = lambda u, f: {"frase": f, "medio": "Radio Y", "enlace": "https://y.pe/n", "hora": "2026-11-16T11:34-05:00", "ubigeo": u}
    e["cortes"] = [c("080705", "Comuneros bloquean el Corredor Minero del Sur en Chamaca."), c("030501", "Bloquean una trocha en Tambobamba."),
                   c("1101", "Transportistas bloquean la Panamericana Sur en Ica.")]
    s = {"motivo": "humano", "fecha_evento": hoy(), "titulo": "PROTESTA", "estado_via": "interrumpido", "ubigeo": "040129", "via": "PE-1S", "km": "KM 970", "distrito": "Yura"}
    texto = next(cambios({"eventos": [e], "sutran": [s]}, z, {f"evento:00:Paro:{hoy()}"}))[1]
    suya, resto = texto.split("🚚")
    assert "Chamaca" in suya and "su ruta, tramo Espinar" in suya and "Ica" not in suya and "Tambobamba" not in suya
    abasto, fuera = resto.split("📍")
    assert "Panamericana Sur en Ica" in abasto and "KM 970" in abasto and "· Panamericana Sur" in abasto and "cortes en Apurimac." in fuera


def test_lo_ya_avisado_no_vuelve_a_salir():
    """Auditoría del 19 nov. Lo que el cliente ya recibió no vuelve a salir aunque el evento cambie de nombre o de día,
    aunque cambie la lista de gremios o el filtro, y de lo que ya terminó no sale nada (salvo que se realizó)."""
    from datetime import date, timedelta
    from tremor.avisos import cambios, enviada, hoy
    d = lambda n: (date.fromisoformat(hoy()) + timedelta(days=n)).isoformat()
    paro = f"evento:00:Paro:{d(2)}"
    env = {paro, f"nota:n1>{paro}"}  # al avisar se anota la nota que originó el aviso
    # la protesta que contiene esa nota es la misma aunque cambie de nombre y de día; la que no la contiene es otra, aunque coincidan lugar y fecha
    assert enviada(f"evento:00:Bloqueo de vías:{d(3)}", env, ["n7", "n1"]) == paro and enviada(paro, env) == paro
    assert not enviada(f"evento:00:Paro:{d(3)}", env, ["n8"]) and not enviada(f"evento:00:Bloqueo de vías:{d(2)}", env)
    assert not enviada(f"evento:00:Paro:{d(2)}:plazo{d(2)}", env, ["n1"]) and not enviada("sutran:123", env, ["n1"])
    # el seguimiento se cuelga del aviso original aunque el evento ahora se llame de otro modo y sea de otro día
    e = {"ubigeo": "00", "accion": "Bloqueo de vías", "fecha_evento": d(3), "estado": "anunciada", "suspendido": True, "enlace": "https://x.pe/n", "medio": "X", "notas": ["n1", "n2"]}
    assert list(cambios({"eventos": [dict(e, notas=["n9"])]}, {}, env)) == []  # otra protesta del mismo lugar y día: no es la avisada
    (c, _, _), = cambios({"eventos": [e]}, {}, env)
    assert c == "cae:" + paro
    # un gremio ya avisado no se repite: solo sale el nuevo, y nada si ya salieron todos
    g = dict(e, suspendido=False, gremios_retiran=["Gremio Alfa", "Gremio Beta"], retiro_nota={"medio": "M", "enlace": "https://m.pe/r"})
    (c, t, _), = cambios({"eventos": [g]}, {}, env | {f"retira:{paro}:Gremio Alfa"})
    assert c == f"retira:{paro}:Gremio Beta" and "Gremio Alfa" not in t
    assert list(cambios({"eventos": [g]}, {}, env | {f"retira:{paro}:Gremio Alfa-Gremio Beta-otro"})) == []
    # de una protesta que ya terminó no sale ni retiro ni corrección, y la suspensión solo hasta 3 días después
    ayer, vieja = f"evento:00:Bloqueo de vías:{d(-2)}", f"evento:00:Bloqueo de vías:{d(-5)}"
    for viejo in (dict(g, fecha_evento=d(-2)), dict(g, fecha_evento=d(-2), gremios_retiran=[])):
        assert list(cambios({"eventos": [viejo]}, {}, {ayer, f"retira:{ayer}:Gremio Zeta"})) == []
    assert list(cambios({"eventos": [dict(e, fecha_evento=d(-5))]}, {}, {vieja})) == []


def test_retiro_con_su_fuente_y_solo_si_le_toca():
    from tremor.avisos import cambios
    e = {"ubigeo": "00", "accion": "Paro", "fecha_evento": "2026-12-01", "estado": "anunciada", "enlace": "https://x.pe/anuncio", "medio": "X",
         "gremios_retiran": ["transportistas del puerto de Paita"], "retiro_nota": {"medio": "El Tiempo", "enlace": "https://t.pe/paita"}}
    env = {"evento:00:Paro:2026-12-01"}
    assert list(cambios({"eventos": [e]}, {"040520": "en su ruta"}, env)) == []          # Paita no está en su ruta, y tampoco se "corrige" nada
    assert list(cambios({"eventos": [e]}, {"040520": "en su ruta"}, env | {"retira:evento:00:Paro:2026-12-01:transportistas del puerto de Paita"})) == []
    (_, t, _), = cambios({"eventos": [e]}, {"200501": "en su ruta"}, env)
    # un gremio sin nombre propio no se avisa, y de una protesta que ya terminó tampoco
    assert list(cambios({"eventos": [dict(e, gremios_retiran=["empresas de transporte"])]}, {"200501": "en su ruta"}, env)) == []
    pasada = dict(e, fecha_evento="2026-11-16", hasta="2026-11-18", gremios_retiran=["Gremio de Transportistas ABC"])
    assert list(cambios({"eventos": [pasada]}, {"200501": "en su ruta"}, {"evento:00:Paro:2026-11-16"})) == []
    assert "NO PARTICIPAN" in t and "SE RETIRAN" not in t and "https://t.pe/paita" in t and "anuncio" not in t


def test_protesta_en_curso_con_vias_de_sutran():
    """El primer día de un paro de 72 horas no "se realizó": está en curso, y dice dónde hay protesta según la SUTRAN."""
    from tremor.avisos import cambios, hoy
    e = {"ubigeo": "00", "accion": "Paro", "fecha_evento": hoy(), "fecha_anuncio": "2026-01-01", "estado": "ocurrida",
         "titular": "Ratifican paro de 72 horas", "hecho": {"medio": "Diario X", "enlace": "https://x.pe/inicia", "titular": "Inicia el paro"}}
    s = lambda **k: {"motivo": "humano", "fecha_evento": hoy(), "region": "Junin", "provincia": "Jauja", "distrito": "Jauja", **k}
    web = {"eventos": [e], "sutran": [s(titulo="PROTESTA KM 2", estado_via="interrumpido", ubigeo="120401", via="PE-3SA", km="KM 2"),
                                      s(titulo="PROTESTA KM 9", estado_via="normal", ubigeo="040520", via="PE-34E", km="KM 9"),
                                      s(titulo="OMNIBUS VARADO", estado_via="normal", ubigeo="150812", via="PE-1N", km="KM 159")]}
    (clave, texto, _), = cambios(web, {"040520": "en su ruta, tramo Estación Pillones"}, {f"evento:00:Paro:{hoy()}"})
    assert clave == f"curso:evento:00:Paro:{hoy()}:{hoy()}" and "EN CURSO · día 1 de 3" in texto and "SE REALIZÓ" not in texto
    ruta, pais = texto.split("📍")
    assert "PE-34E" in ruta and "PE-3SA" not in texto and "Fuera de su ruta* hay cortes en Junin." in pais and "159" not in texto
    assert "https://x.pe/inicia" in texto
    web["sutran"] = []                                   # el MTC no respondió: no se afirma que no hay cortes
    assert "MTC" not in next(cambios(web, {}, {f"evento:00:Paro:{hoy()}"}))[1]
    # los cortes que nombran las notas: frase literal con medio y hora, un lugar una vez, y aparte los de la zona del cliente
    c = lambda u, f: {"frase": f, "medio": "Radio Y", "enlace": "https://y.pe/n", "hora": "2026-11-16T11:34-05:00", "ubigeo": u}
    e["cortes"] = [dict(c("020801", "Los transportistas bloquearon la Panamericana Norte en Casma."), via="Panamericana Norte"), c("0208", "Cerraron el pase en Casma."),
                   c("0405", "Bloquean la vía en Caylloma."), c("02", "Bloqueo en Áncash.")]
    texto = next(cambios(web, {"040520": "en su ruta"}, {f"evento:00:Paro:{hoy()}"}))[1]
    ruta, prensa = texto.split("📍")
    assert "*La provincia de Caylloma*: «Bloquean la vía en Caylloma.»" in ruta and "Panamericana" not in texto and "cortes en Ancash." in prensa
    assert "Caylloma" in ruta and "Casma" not in texto and "Radio Y" in ruta and "16 nov 11:34" in ruta and "MTC" not in texto


def test_seguimiento_solo_con_noticia():
    """Lo avisado se sigue solo cuando hay noticia: se realizó (con fuente) o se suspendió. Sin noticia, nada."""
    from datetime import date, timedelta
    from tremor.avisos import cambios
    ayer = (date.today() - timedelta(days=1)).isoformat()
    hace8 = (date.today() - timedelta(days=8)).isoformat()
    ev = lambda i, acc, estado, enlace="https://x.pe/n", f=ayer, anun=None: {"ubigeo": "040505", "accion": acc, "actor": "Comuneros", "fecha_evento": f,
                                                          "fecha_anuncio": anun, "estado": estado, "medio": "Radio Uno", "enlace": enlace, "titular": f"Nota {i}",
                                                          "hecho": {"medio": "Radio Uno", "enlace": enlace, "titular": f"Nota {i}"} if estado == "ocurrida" else None}
    web = {"eventos": [ev(1, "Marcha", "anunciada", anun=hace8),             # la fecha pasó y nadie informó: nada
                       ev(2, "Bloqueo de vías", "ocurrida", anun=hace8),     # anunciada antes y la prensa dice que se hizo: aviso con fuente
                       ev(3, "Paro", "suspendida"),                          # se levantó: aviso con fuente
                       ev(4, "Toma", "ocurrida"),                            # nunca fue anunciada: ya llegó como ocurrida, nada
                       ev(5, "Bloqueo", "ocurrida", f=hace8, anun=hace8)]}   # de hace 8 días: nada
    enviados = {f"evento:040505:{e['accion']}:{e['fecha_evento']}" for e in web["eventos"]}
    salida = list(cambios(web, {"040505"}, enviados))
    assert [c for c, _, _ in salida] == [f"hubo:evento:040505:Bloqueo de vías:{ayer}", f"cae:evento:040505:Paro:{ayer}"]
    assert all("https://x.pe/n" in t for _, t, _ in salida)  # nunca sin fuente
    assert not any("?" in t or "❔" in t for _, t, _ in salida)


def test_reputacion_se_dispara_con_motivos_del_llm(monkeypatch):
    """Avisa solo del proyecto que se dispara (negativas ≥ 50%, o pico/racha, o alza con base) y que el LLM confirma que
    de verdad habla de la empresa; sin cupo, sale con cifras solo si hay prensa (la radio sola tiene homónimos)."""
    from tremor.avisos import reputacion
    from tremor.llm import SinCuota
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE animo (proyecto, menciones_7d, base_7d, alza, pct_negativo, aviso);
        INSERT INTO animo VALUES ('Minera Bateas', 6, 0.5, 6, 0.67, 'pico negativo el 2026-11-10 (4 menciones)'),
                                 ('Minera Bateas', 2, 0.5, 2, 1.0, NULL),      -- pocas menciones: no
                                 ('Minera Raura', 5, 1, 5, 0.2, NULL),         -- ni negativa ni base: no
                                 ('Tía María (Southern)', 7, 0, 7, 0.71, NULL);  -- homónimo en la radio
        CREATE TABLE nota (id, titular, resumen, medio, enlace);
        INSERT INTO nota VALUES (1, 'Comuneros de Caylloma anuncian paro contra Bateas', 'Reclaman por el agua.', 'Diario Correo', 'https://x.pe/1'),
                                (2, 'Radio Calor, en vivo 10/11/2026 (3)', 'dicen que la minera contamina el río', 'Radio Calor', 'https://stream/x.m3u8'),
                                (3, 'Radio Kebuena, en vivo 09/11/2026 (1)', 'saludos para tía María en su cumpleaños', 'Radio Kebuena', 'https://stream/y.m3u8');
        CREATE TABLE mencion (nota_id, proyecto, fecha, tono, origen);
        INSERT INTO mencion VALUES (1, 'Minera Bateas', '2026-11-10', -1, 'web'), (2, 'Minera Bateas', '2026-11-09', -1, 'radio'),
                                   (3, 'Tía María (Southern)', '2026-11-09', 0, 'radio');
    """)
    pedidos = []
    def llm(con, s, u, v):
        pedidos.append(u)
        if "Tía María" in u:
            return {"proyecto": "Tía María", "motivos": None, "relevante": False}
        return {"proyecto": "Minera Bateas", "motivos": "Comuneros reclaman por el agua.", "accion": "Paro de comuneros de Caylloma, sin fecha",
                "cita": "la minera contamina el río", "cita_de": "Radio Calor, 9 nov", "relevante": True}
    monkeypatch.setattr("tremor.llm.chat_json", llm)
    (clave, texto, png), = reputacion(con, r"minera bateas|\bbateas\b|southern|t[ií]a mar[ií]a", "2026-W46")
    assert clave == "reputacion:Minera Bateas:2026-W46" and png is None and len(pedidos) == 2  # Tía María: homónimo, no sale
    assert "6 menciones en 7 días" in texto and "67% negativas" in texto and "lo habitual" not in texto  # base corta: sin alza
    assert "Comuneros reclaman" in texto and "Paro de comuneros" in texto and "«la minera contamina el río»" in texto
    assert "[Diario Correo](https://x.pe/1)" in texto and "m3u8" not in texto  # la fuente es la nota, no un stream
    assert "Diario Correo" in pedidos[0] and "contamina" in pedidos[0]
    monkeypatch.setattr("tremor.llm.chat_json", lambda *a: (_ for _ in ()).throw(SinCuota("sin cupo")))
    (_, texto, _), = reputacion(con, r"bateas", "2026-W46")       # sin cupo pero con prensa: cifras, nunca inventa
    assert "6 menciones" in texto and "Por qué" not in texto and "«" not in texto
    assert list(reputacion(con, r"t[ií]a mar[ií]a", "2026-W46")) == []  # sin cupo y solo radio: nada


def test_rectifica_la_suspension_que_no_fue():
    # el 12 nov se avisó "suspendida" de un paro que la nota ratificaba: al corregirse, se dice una vez que sigue en pie
    from datetime import date, timedelta
    from tremor.avisos import cambios
    f = (date.today() + timedelta(days=4)).isoformat()
    e = {"ubigeo": "00", "accion": "Paro", "fecha_evento": f, "estado": "anunciada", "medio": "Diario UNO", "enlace": "https://x.pe/n", "titular": "Ratifican paro"}
    orig = f"evento:00:Paro:{f}"
    assert [c for c, _, _ in cambios({"eventos": [e]}, set(), {orig, "cae:" + orig})] == ["sigue:" + orig]
    assert list(cambios({"eventos": [e]}, set(), {orig})) == []  # nunca se dijo que se suspendía: nada que corregir
    assert [c for c, _, _ in cambios({"eventos": [{**e, "suspendido": True}]}, set(), {orig, "cae:" + orig})] == ["cae:" + orig]


def test_lugar_comun_necesita_contexto(monkeypatch):
    """"Grau" o "Espinar" solos pueden ser una avenida: cuentan como zona del cliente solo con contexto."""
    import tremor.prensa.historia as H
    import tremor.prensa.recolectar as R
    from tremor.lugares import norm
    monkeypatch.setattr(R, "lugares_cliente", lambda con, solo=None: [["GRAU", "ESPINAR", "CHALLHUAHUACHO", "VELILLE", "SANTO TOMAS"]])
    f = H._del_que_recibe_avisos(None)
    si = ["Comuneros de Challhuahuacho bloquean el corredor", "Paro en la provincia de Grau", "Espinar: comunidades de Cusco acatan paro", "Espinar bloquea el corredor"]
    no = ["Choque en la avenida Grau de Lima", "Accidente en la avenida Espinar de Miraflores", "Fiesta en Santo Tomás, Amazonas"]
    assert all(f(norm(t)) for t in si) and not any(f(norm(t)) for t in no)


def test_salud_de_fuentes():
    """El latido nombra los feeds que fallaron y las radios del catálogo sin audio en dos días."""
    import sqlite3
    from tremor import vigia
    con = sqlite3.connect(":memory:")
    con.executescript("""CREATE TABLE nota (medio TEXT, consulta TEXT, descargado TEXT);
        CREATE TABLE fuente_fallo (medio TEXT PRIMARY KEY, motivo TEXT, visto TEXT);
        INSERT INTO fuente_fallo VALUES ('Medio Caído', 'ConnectTimeout', 'x');
        INSERT INTO nota VALUES ('Radio Titanka', 'radio', datetime('now'));""")
    s = vigia.salud(con)
    assert "sin respuesta: Medio Caído" in s and "1 de " in s and "Radio Titanka" not in s.split("mudas:")[1]


def test_retiro_falso_se_corrige_una_vez():
    """Se avisó que un gremio se retiraba y la prensa ya no lo dice: una corrección, y no se repite."""
    from tremor import avisos
    e = {"ubigeo": "00", "accion": "Paro", "fecha_evento": avisos.hoy(), "estado": "ocurrida", "titular": "Paro", "gremios_retiran": []}
    orig = f"evento:00:Paro:{avisos.hoy()}"
    enviados = {orig, f"retira:{orig}:Coordinadora"}
    r = [x[0] for x in avisos.cambios({"eventos": [e]}, {}, enviados)]
    assert r == [f"corrige:retira:{orig}:Coordinadora"]
    assert [x[0] for x in avisos.cambios({"eventos": [e]}, {}, enviados | set(r))] == []


def test_latido_una_vez_al_dia():
    import sqlite3
    from datetime import datetime, timezone
    from tremor import vigia
    con = sqlite3.connect(":memory:")
    con.executescript("""CREATE TABLE nota (id TEXT, filtro TEXT, descargado TEXT, medio TEXT, consulta TEXT); CREATE TABLE codificacion (nota_id TEXT, version TEXT);
        CREATE TABLE aviso_enviado (clave TEXT, empresa TEXT, enviado TEXT, PRIMARY KEY (clave, empresa));""")
    enviados = []
    enviar = lambda t: enviados.append(t) or True
    assert not vigia.latido(con, enviar, datetime(2026, 11, 13, 12, 0, tzinfo=timezone.utc))  # 7:00 en Lima: todavía no
    assert vigia.latido(con, enviar, datetime(2026, 11, 13, 13, 5, tzinfo=timezone.utc))      # 8:05: sale
    assert not vigia.latido(con, enviar, datetime(2026, 11, 13, 20, 0, tzinfo=timezone.utc))  # el mismo día no se repite
    assert vigia.latido(con, enviar, datetime(2026, 11, 14, 13, 5, tzinfo=timezone.utc)) and len(enviados) == 2
