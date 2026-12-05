

def test_paro_no_cambia_de_nombre_al_juntar():
    """Los bloqueos del día 2 tienen más notas que el paro: el evento sigue siendo el paro del 16, con su fecha de anuncio."""
    from tremor.web import juntar
    b = {"ubigeo": "00", "accion": "Paro", "actor": "Transportistas de carga", "reclamo": "Económicos", "titular": "Paro de 72 horas"}
    (e,) = juntar([dict(b, accion="Bloqueo de vías", ubigeo="100207", fecha_evento="2026-11-17", fecha_anuncio=None, estado="ocurrida", n_notas=40),
                   dict(b, fecha_evento="2026-11-16", fecha_anuncio="2026-11-10", estado="ocurrida", n_notas=20)])
    assert (e["accion"], e["fecha_evento"], e["fecha_anuncio"]) == ("Paro", "2026-11-16", "2026-11-10")


def test_via_km_sector_y_hora():
    from tremor.web import hora_dicha, via
    assert via("Bloqueos en la salida norte de Casma y en el kilómetro 365 de la Panamericana Norte dejaron varados a camiones.") == "Panamericana Norte, km 365, salida norte de Casma"
    assert via("Huancavelica: bloquean carretera a Huancayo y otras vías durante paro.") == "Carretera a Huancayo"
    assert via("Protesta en la carretera Jauja–Tarma, sector Letrero Claro.") == "Carretera Jauja–Tarma, sector Letrero Claro"
    assert via("Bloquearon por unos minutos la carretera de acceso a la ciudad.") == ""
    assert hora_dicha("Anuncian bloqueo en Yacucatina desde las 05:00 horas del martes.") == "desde las 05:00 horas"
    assert hora_dicha("Anuncian paro. La misa será desde las 10:30 a.m. en la plaza.") is None


def test_lugar_del_corte_verificado():
    from tremor.web import donde_dice
    assert donde_dice("Bloqueos en la salida norte de Casma", "020801") == "020801"
    assert donde_dice("Transportistas bloquean la Carretera Central en Huánuco", "100207") == "10"
    assert donde_dice("Transportistas de carga pesada bloquean carreteras", "100207") is None and donde_dice("Bloqueos en tres regiones", "00") == "00"


def test_puntos_limpios():
    from tremor.web import puntos
    assert puntos("#Exitosa | Transportistas bloquean vías en Huancavelica y la carretera. Bloqueos en el kilÃ³metro 365 de la Panamericana Norte.") == [
        "Bloqueos en el kilómetro 365 de la Panamericana Norte."]


def test_puntos_sin_preguntas():
    from tremor.web import puntos
    assert puntos("Paro de carga: ¿hay bloqueo de carreteras en Áncash? Los transportistas bloquearon la carretera Panamericana Norte en Casma.") == [
        "Los transportistas bloquearon la carretera Panamericana Norte en Casma."]


def test_hasta_cuando_esta_en_curso():
    from tremor.web import hasta
    e = {"estado": "ocurrida", "fecha_evento": "2026-11-16", "titular": "Ratifican paro de 72 horas", "hecho": {"titular": "Inicia el paro"}}
    assert hasta(e) == "2026-11-18" and hasta(dict(e, hecho=None)) is None and hasta(dict(e, estado="anunciada")) is None
    assert hasta(dict(e, titular="Paro de transportistas")) == "2026-11-16"


def test_juntar_sin_actor():
    import math
    from tremor.web import juntar
    e = {"ubigeo": "080803", "fecha_evento": "2026-11-09", "reclamo": None, "accion": "paro", "actor": math.nan, "n_notas": 1}
    assert len(juntar([e, {**e, "ubigeo": "040505"}])) == 2


def test_lugares_cliente_sin_departamentos():
    import sqlite3
    from tremor.prensa.recolectar import lugares_cliente
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE operacion (empresa, unidad, tipo, ubigeo, etapa)")
    con.execute("INSERT INTO operacion VALUES ('MINERA BATEAS S.A.C.', 'Cailloma', 'mineria', '040505', '')")
    grupos = lugares_cliente(con)
    nombres = {n for g in grupos for n in g}
    assert all(len(g) <= 8 for g in grupos) and "CAYLLOMA" in nombres and "AREQUIPA" not in nombres
def test_paro_nacional_no_se_achica():
    from tremor.web import juntar
    base = {"fecha_evento": "2026-11-16", "reclamo": None, "accion": "Paro", "actor": "Transportistas de carga", "n_notas": 1}
    piura = {**base, "id": 1, "ubigeo": "20", "titular": "Transporte de carga pesada anuncian paro en Piura"}
    nac = {**base, "id": 2, "ubigeo": "00", "titular": "Transportistas de carga anuncian paro nacional de 72 horas"}
    for orden in ([piura, nac], [nac, piura]):
        (e,) = juntar([dict(x) for x in orden])
        assert e["ubigeo"] == "00" and e["focos"] == ["20"] and "nacional" in e["titular"]
    # El Búho: el LLM puso "urbanos", pero la nota nombra la carga pesada: es el mismo paro nacional, Arequipa se suma
    aqp = {**base, "id": 3, "ubigeo": "04", "actor": "Transportistas urbanos", "carga": True, "reclamo": "Económicos",
           "titular": "¿Qué se sabe sobre el paro de transportistas en Arequipa por alza de combustibles?"}
    for orden in ([aqp, {**nac, "reclamo": "Económicos"}], [{**nac, "reclamo": "Económicos"}, aqp]):
        (e,) = juntar([dict(x) for x in orden])
        assert e["ubigeo"] == "00" and e["focos"] == ["04"] and e["actor"] == "Transportistas de carga"


def test_oefa_unidades_por_nombre_normalizado():
    import sqlite3
    from tremor.web import clave_unidad, oefa_unidades
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE oefa_medida (administrado, unidad, estado, fecha)")
    con.execute("CREATE TABLE oefa_multa (administrado, unidad, soles, fecha)")
    con.execute("CREATE TABLE oefa_supervision (administrado, unidad, fecha)")
    con.execute("INSERT INTO oefa_medida VALUES ('MINERA BATEAS S.A.C.', 'ACUMULACIÓN CAILLOMA', 'INCUMPLIDA', '2024-05-01')")
    con.execute("INSERT INTO oefa_multa VALUES ('MINERA BATEAS S.A.C.', 'Acumulación Cailloma', 1000.5, '2023-01-01')")
    con.execute("INSERT INTO oefa_multa VALUES ('MINERA BATEAS S.A.C.', 'Acumulación Cailloma', NULL, '2023-01-02')")
    con.execute("INSERT INTO oefa_supervision VALUES ('OTRA S.A.', 'Acumulación Cailloma', '2025-01-01')")
    o = oefa_unidades(con)[clave_unidad("Acumulación Cailloma")]
    assert (o["m"], o["mi"], o["f"], o["s"], o["v"], o["u"]) == (1, 1, 2, 1000, 0, "2024-05-01")


def test_dejar_la_carretera_no_es_retirarse_del_paro():
    from tremor.web import leer
    assert leer("Tras el bloqueo, los transportistas de Casma se retiraron de la carretera.")["retiran"] == []
    assert leer("Los transportistas de Casma no acatan el paro.")["retiran"] != []


def test_senal_tiempo_de_viaje():
    from tremor.tiempos import senal
    assert senal(3600, 3500, 100000, 100000, False) is None
    assert senal(3600, 3500, 100000, 100000, True) is None            # cierre marcado que no demora
    assert senal(16534, 10980, 82868, 129448, True) == "vía cerrada"  # 16 nov, Estación Pillones: 1 h 33 más que lo habitual
    assert senal(3600, 3500, 160000, 100000, False) == "desvío de 60 km"
    assert senal(7200, 3600, 100000, 100000, False) == "tarda 2.0 veces lo normal"


def test_causa_de_la_demora():
    import sqlite3
    from datetime import datetime
    from tremor.tiempos import causa
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE mtc_via (submotivo, ubigeo, via, km, visto_ultimo, fecha_evento, estado)")
    con.execute("CREATE TABLE evento_prensa (ubigeo, accion, fecha_evento, fecha_anuncio)")
    con.execute("CREATE TABLE emergencia (ubigeo, anio, mes, tipo)")
    t, hoy = {"ubigeos": ["040128", "040104"], "via": "PE-34A"}, datetime(2026, 11, 10, 12)
    assert causa(con, t, hoy) == "causa sin confirmar"
    assert causa(con, t, hoy, lluvia=25) == "lluvia fuerte: 25 mm en 6 horas"
    con.execute("INSERT INTO evento_prensa VALUES ('0401', 'Bloqueo de vías', '2026-11-10', NULL)")
    assert causa(con, t, hoy).startswith("protesta según la prensa")
    con.execute("INSERT INTO mtc_via VALUES ('Derrumbe', '040128', 'PE-34A', 'Km 3', '2026-11-10T11:00:00', '2020-02-28', 'restringido')")
    assert causa(con, t, hoy).startswith("protesta según la prensa")   # una restricción de 2020 no explica la demora de hoy
    con.execute("INSERT INTO mtc_via VALUES ('Huaico', '040128', 'PE-34A', 'Km 12', '2026-11-10T11:00:00', '2026-11-09', 'interrumpido')")
    assert causa(con, t, hoy) == "huaico según el MTC, Km 12"   # el MTC manda sobre la prensa


def test_distritos_nombrados_en_la_provincia():
    from tremor.web import distritos_nombrados
    t = "MILES DE PROFESORES DE SAN MARTÍN DE PORRES Y LOS OLIVOS ACATARON PARO DEL 29 DE OCTUBRE"
    assert sorted(distritos_nombrados(t, "1501")) == ["150117", "150135"]
    assert distritos_nombrados(t, "150135") == []           # ya está en un distrito
    assert distritos_nombrados("Paro de docentes en Lima", "1501") == []   # "Lima" es la provincia: no es un distrito


def test_emergencia_vigente_hoy():
    import sqlite3
    from datetime import date
    from tremor.web import emergencia_hoy
    con = sqlite3.connect(":memory:")
    assert emergencia_hoy(con) == {}  # base sin decretos
    con.executescript("""CREATE TABLE decreto_emergencia (id, titulo, causas, inicio, dias, lugares);
        CREATE TABLE distrito_mes (ubigeo, m, variable, valor);
        INSERT INTO decreto_emergencia VALUES ('a', 't', 'crimen', '2026-10-20', 60, '["130801"]'), ('b', 't', 'hereda', '2026-11-01', 30, '["080907"]'),
            ('c', 't', 'conflicto', '2026-08-01', 30, '["040101"]'), ('d', 't', NULL, '2026-11-01', 60, '["150101"]');
        INSERT INTO distrito_mes VALUES ('130801', 24322, 'emergencia_crimen', 1), ('080907', 24322, 'emergencia_conflicto', 1);""")
    assert emergencia_hoy(con, date(2026, 11, 12)) == {"130801": "crimen", "080907": "conflicto"}  # la vencida y la que no es de orden interno, fuera
