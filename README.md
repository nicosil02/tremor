# Tremor

**Escuchamos el temblor antes del conflicto.**

Inicio: **https://nicosil02.github.io/tremor/** · App: [app.html](https://nicosil02.github.io/tremor/app.html) ·
Informe mensual de muestra:
[informe.html](https://nicosil02.github.io/tremor/informe.html) · Cómo se calcula:
[metodo.html](https://nicosil02.github.io/tremor/metodo.html)

Proyecto final de la Diplomatura Q-Lab PUCP (issue #204 de `d2cml-ai/Data-Science-Python`).

## 1. One-liner

Avisamos a las empresas extractivas (minería, hidrocarburos y energía) de los paros y bloqueos anunciados cerca de sus
operaciones y en su ruta de salida, y estimamos dónde sube el riesgo con sus razones, leyendo cada día la Defensoría, las emergencias viales del MTC, la prensa y las radios
locales con IA.

## 2. Founder

Nicolás Silva Andújar, politólogo y consultor de asuntos públicos en Vali Consultores, después de mi paso por APOYO
Consultoría. He trabajado asuntos públicos para empresas de energía, hidrocarburos, minería y finanzas, y también de
Pharma, Crop y Tech. Trabajo en lo que este
producto resuelve: explicarle a una empresa qué está pasando con el Estado y con la sociedad alrededor de su
negocio, antes de que le cueste. Llevo años leyendo los reportes de conflictos de la Defensoría y construyendo
herramientas de monitoreo de datos públicos, y Tremor junta las dos cosas.

## 3. Problema

**Quién lo sufre.** Los equipos de relaciones comunitarias y asuntos corporativos de las empresas extractivas,
sobre todo las medianas, que tienen operaciones en zonas sensibles y equipos pequeños. En agosto de 2026 la
Defensoría registró 188 conflictos sociales, 92 socioambientales, y el 66,3% de estos vinculados a la minería
([Revista Economía](https://www.revistaeconomia.com/?p=143821)).

**Cuánto cuesta.**

- Un día de bloqueo en Las Bambas equivale a unos US$9,5 millones de exportaciones que no salen, según la SNMPE
  ([ProActivo](https://proactivo.com.pe/snmpe-perdidas-de-las-bambas-ascienden-a-us-9-5-millones-diarios/)). Desde
  2016 la mina acumuló cerca de 600 días de bloqueos de vías
  ([ProActivo](https://proactivo.com.pe/las-bambas-perdio-mas-de-ano-y-medio-de-produccion-desde-su-inicio-de-operaciones-en-2016/)).
- Con Las Bambas y Cuajone bloqueadas a la vez, el país dejaba de exportar US$20 millones y de recaudar US$7
  millones por día ([Guía Minera](https://www.guiaminera.cl/peru-pierde-us20millones-en-exportaciones-y-us7millones-en-impuestos-por-cada-dia-de-bloqueo-a-empresas-mineras/)).
- El IPE estimó que los conflictos le costaron más de S/1 500 millones a la minería solo en 2021
  ([Lampadia](https://lampadia.com/opiniones/ipe/conflictos-sociales-costaron-mas-de-s-1-500-millones-a-la-mineria)).
- Proyectos como Conga (US$4 800 millones) y Tía María llevan años detenidos
  ([ProActivo](https://proactivo.com.pe/inversiones-mineras-paralizadas-suman-mas-de-us-25-mil-millones/)).

Para una minera mediana que vende entre US$100 y 300 millones al año, un día parada son cientos de miles de
dólares.

**Cómo lo resuelven hoy.** Leen el reporte mensual de la Defensoría, que llega con un mes de rezago, pagan
monitoreo de medios y dependen de lo que cuentan sus relacionistas en campo. Nadie escucha las radios provinciales,
que es donde se anuncian los paros, y nadie compara una zona con su propia historia para saber si este mes está
peor que lo normal.

**Conversaciones con usuarios potenciales.** Las notas de las tres conversaciones están en
[`docs/research/`](docs/research/).

## 4. Solución e insight

Tremor es una página con un mapa de las 1 514 operaciones extractivas del país y, para cada empresa, sus alertas,
su riesgo y un informe mensual listo para enviar.

- **Tres riesgos, separados.** *Zona*: tensión social, la probabilidad de cualquier protesta en el distrito de la
  operación y sus vecinos en los próximos tres meses. *Operación*: la de un paro, bloqueo o toma contra la mina en
  ese mismo plazo, con cuánto sube frente a lo habitual, por qué, y en qué puesto está en el país. *Carretera*:
  los cortes de hoy en su ruta, según el MTC y las radios, sin modelo. Los dos primeros son niveles de riesgo,
  no una fecha, y los calcula un modelo entrenado solo con historia y datos del territorio: lo que dicen los
  medios no entra al modelo, va al monitoreo.
- **Monitoreo en vivo.** La prensa regional, el reporte de emergencias viales del MTC y 356 radios locales de 146 provincias se leen cada día.
  En noviembre de 2026, en 16 días de escucha, se grabaron unas 10 700 horas de 334 radios: salieron 89 860
  fragmentos, el filtro dejó pasar 1 072 al LLM y este confirmó 228 menciones de protesta, 75 de ellas anunciadas.
  Un LLM codifica cada nota con el manual de la base de protestas de la PUCP. Las protestas anunciadas aparecen
  como alerta antes de que ocurran. **Radio en tiempo real:** con `python -m tremor.radio vivo --empresa Bateas` en
  una máquina propia, las radios de la zona y la ruta se escuchan en continuo y el aviso llega al chat 1 a 2 minutos
  después de que se dijo al aire, con la frase literal (`tremor/vivo.py`); en GitHub, sin máquina propia, la radio
  se escucha por franjas.
- **Avisos por WhatsApp.** Cada cliente recibe en su chat solo lo que toca a sus operaciones y su ruta: protestas
  anunciadas, vías interrumpidas según el MTC y tramos lentos, con qué hacer. Si el paro se suspende o los gremios se retiran,
  también se avisa.
- **Su ruta de salida.** Cada tramo de la mina al puerto, con el riesgo de los distritos que cruza y el tiempo de
  viaje medido cada hora. Al tocar un tramo, un camión o el tren en 3D lo recorre: se detiene en un bloqueo, avisa
  una protesta anunciada y va más lento si hay tráfico.
- **Contexto de cada zona.** Comunidades campesinas y nativas, conflictos abiertos en la Defensoría, mesas de
  diálogo y casos en crisis que siguen la PCM y el MINAM, rutas de salida, canon, producción minera del MINEM y lo
  que se reclama.

**El insight.** El cliente ya sabe que Challhuahuacho es conflictivo. Lo que no sabe es cuándo una zona está peor
que su propio normal, ni lo que se dice en la radio de la provincia esta mañana. El valor no es adivinar el día del
paro. Es ordenar todas las zonas por riesgo con razones verificables y avisar cuando algo cambia.

**Qué tan bien funciona.** Lo medimos en 2024-2026, un periodo que el modelo no vio al entrenar.

- Entre las 20 zonas que más alerta, el 27% tuvo un conflicto contra la operación en los tres meses siguientes. La
  regla obvia, "donde hubo, habrá", acierta 19%, y la tasa base es 11%. El modelo le gana a esa regla en las cuatro
  ventanas probadas desde 2016.
- En el [expediente de casos](docs/casos.md), de 132 medidas de fuerza contra operaciones desde 2024, el modelo
  tenía la zona entre el 5% más riesgoso antes del 48%. Con la regla obvia, juntos llegan a 61%. Hay 23 casos que
  el modelo vio y la regla no, como Velille (Constancia) y Pallpata (Antapaccay).
- No predice crisis con víctimas mejor que la regla obvia, y no lo prometemos.

## 5. Why now

- **Los LLM abiertos son gratis o casi.** Codificar miles de notas con un manual académico costaba un equipo de
  codificadores. Hoy lo hace un modelo abierto dentro de un cupo gratuito.
- **La voz se transcribe en una CPU.** Whisper transcribe radios en castellano sin GPU, y los modelos MMS de Meta
  empiezan a entender quechua y aimara, que es donde ocurre el conflicto rural.
- **Los datos públicos ya están abiertos.** El reporte diario de emergencias viales del MTC, los reportes de la Defensoría desde 2004,
  la producción por unidad del MINEM desde 2001 y la base de protestas de la PUCP.
- **El momento.** El cobre está en máximos y la cartera minera suma 66 proyectos por US$64 000 millones
  ([Revista Economía](https://www.revistaeconomia.com/?p=143821)). Después de las elecciones municipales de octubre
  de 2026, los paros suelen subir en los meses siguientes.

## 6. Demo

**URL:** https://nicosil02.github.io/tremor/. El inicio explica qué hacemos, los planes y quién está detrás. Desde
**Ver la demo** se entra a la app de una empresa, por ejemplo Bateas, y **Acceso de clientes** a la de la empresa
que se elija. La misma app corre en Streamlit Community Cloud, con todas las mineras y la página de datos del
modelo: **https://tremormonitor.streamlit.app/** (`streamlit_app.py`). El acceso con usuario y contraseña por
cliente está listo en `tremor/acceso.py` y se activa con el contrato.

- **Monitoreo:** lo que dicen hoy radios, medios, la Defensoría y el MTC, y qué atender;
- **Riesgo:** los tres niveles, Zona, Operación y Carretera, cada unidad y cada tramo de su ruta (al tocar un
  tramo, el vehículo lo recorre);
- **País:** todas las zonas con operación extractiva, con las tres capas en el mapa.

Como hoy ningún tramo tiene un paro, cada caso se puede ver con `?prueba=corte`, `aviso` o `lento`, por ejemplo
https://nicosil02.github.io/tremor/app.html?e=Bateas&prueba=corte (el aviso dice "prueba").

**Video de respaldo (72 s):** https://github.com/nicosil02/tremor/releases/download/demo/tremor-demo.mp4. Se genera con
Remotion desde [`video/`](video/) con los datos reales de la app.

| Todo el país | Una empresa | Una unidad |
|---|---|---|
| ![País](docs/img/1-pais.png) | ![Empresa](docs/img/2-empresa.png) | ![Unidad](docs/img/3-unidad.png) |

**Arquitectura.**

```mermaid
flowchart LR
  subgraph Fuentes públicas
    DEF[Defensoría<br>reportes mensuales PDF]
    PRE[Prensa RSS<br>y Google News]
    RAD[Radios locales<br>en vivo]
    SUT[Reporte del COE-MTC]
    EJE[PCM, Policía, Mininter, MINAM<br>notas de gob.pe e informes PDF]
    EST[INEI, MEF, BCRP, MINEM,<br>OEFA, ONPE, SENACE, ANA]
  end
  DEF -->|pdfplumber| DB[(SQLite<br>tremor.db)]
  PRE -->|LLM con salida JSON| DB
  RAD -->|ffmpeg + Whisper / MMS| PRE
  SUT --> DB
  EJE -->|notas: LLM con salida JSON<br>informes: pymupdf + LLM| DB
  EST --> DB
  DB --> MOD[Modelo<br>Logistic regression, Lasso,<br>Decision tree, Random forest,<br>Gradient boosting, Ensemble]
  MOD --> DB
  DB --> WEB[web.json]
  WEB --> PAG[GitHub Pages<br>inicio, app e informe]
  DB --> TG[Avisos por chat<br>WhatsApp; hoy Telegram]
  DB --> MCP[Servidor MCP]
```

Tres workflows de GitHub Actions mantienen todo al día y publican la base en la rama `datos`:

- `defensoria.yml` cada media hora, con la Defensoría, las emergencias viales del MTC, la prensa y la reputación;
- `radio.yml` cinco veces al día, de lunes a sábado;
- `modelo.yml` el día 20 de cada mes.

**Modelos y APIs, y por qué.**

| Pieza | Qué usa | Por qué |
|---|---|---|
| Codificar notas | `openai/gpt-oss-120b` en Groq, con Gemini Flash Lite y `gpt-oss-20b` de respaldo, por un endpoint compatible con OpenAI | Modelos abiertos con cupo gratuito diario. Si uno se agota, sigue el siguiente. Todo queda en caché y volver a correr no gasta cupo |
| Transcribir radio | `faster-whisper small` en CPU (int8). Para quechua y aimara, `facebook/mms-1b-all` | Corre gratis en las máquinas de GitHub, sin GPU |
| Predecir | scikit-learn con validación temporal, calibración isotónica y elección del ganador en 2021-2023 | Explicable por grupos de variables. La prueba 2024-2026 no se toca hasta el final |
| Mapa | MapLibre GL, relieve de AWS Terrain Tiles e imagen satelital de Esri | Página estática, sin servidor |

**Cómo correrlo en local.**

```bash
git clone https://github.com/nicosil02/tremor && cd tremor
pip install -r requirements.txt
cp .env.example .env                      # LLM_API_KEY de Groq, opcional para ver la demo
git fetch origin datos && for p in $(git ls-tree --name-only origin/datos | grep '^tremor[.]db[.]gz' | sort); do git show origin/datos:$p; done > tremor.db.gz   # la base va en trozos
python -c "import gzip,shutil;shutil.copyfileobj(gzip.open('tremor.db.gz'),open('datos/tremor.db','wb'))"
python -m tremor.web && cp datos/exportes/web.json docs/web.json
python -m http.server -d docs 8000        # abrir http://localhost:8000
streamlit run streamlit_app.py            # la misma app más los datos del modelo, como en Streamlit Cloud
python -m pytest -q                       # 165 pruebas
```

## 7. Modelo de negocio

**Quién paga.** La gerencia de relaciones comunitarias o de asuntos corporativos de la empresa. Hoy ese
presupuesto ya paga monitoreo de medios y reportes de consultoras.

**Precio.**

| Plan | Qué incluye | Precio |
|---|---|---|
| Piloto | Una operación y su ruta por 3 meses. Al cierre, Tremor frente al registro de incidentes de la empresa: cuántos avisó antes | US$4 500 en total |
| Estándar | Hasta dos operaciones: alertas, reputación, predicción, mapa y ruta, su registro de incidentes y reportes de campo en el mapa y los avisos, e informe mensual | US$1 500 al mes (operación adicional, US$500) |
| Empresa | Hasta cinco operaciones, modelo de su zona entrenado también con su historia de quejas, incidentes y compromisos, analista que revisa los avisos dudosos, informe a medida y reunión trimestral | US$30 000 al año |

Se cobra por empresa y no por operación, porque una segunda unidad casi no suma costo (la misma base, el mismo modelo
y las mismas fuentes) y la empresa la gestiona con el mismo equipo. Lo que separa un plan de otro es cuánto se adapta
Tremor a la empresa. Como referencia, Meltwater o Brandwatch rondan entre US$26 000 y US$50 000 al año, y ninguno
lee la Defensoría ni predice.

**Sus datos, sin enviar archivos.** El equipo de relaciones comunitarias ya lleva un registro de quejas, incidentes y
compromisos, casi siempre en Excel, SharePoint o un sistema de gestión de grupos de interés. Tremor se conecta con
permiso de solo lectura a donde ya está y recibe los reportes de campo en cualquier formato (texto, audio, fotos de
actas o un Excel por WhatsApp o correo). Todo eso entra al sistema como un insumo más, junto a la Defensoría, la
prensa y la radio, y se ordena de forma automática (actor, reclamo, lugar y fecha), sin que la empresa limpie nada.
El detalle de cada empresa queda separado y solo se usa en su zona. Al modelo general entra solo de forma agregada,
sin la empresa ni el detalle de sus registros. En el piloto miden qué tanto avisó Tremor; en Estándar se ven
en el mapa y los avisos; en Empresa además entrenan el modelo de su zona.

Un solo día de paralización evitado o acortado en una operación mediana paga varios años del plan.

**Cuánto cuesta operarlo.** La demo corre gratis para probar la idea. Con un contrato, el costo sube a propósito
para que el servicio no falle ni se pierda nada. Casi todo es fijo y se reparte entre los clientes, porque las radios y
la prensa se leen para el país entero.

| Pieza | Demo de hoy | Con contrato |
|---|---|---|
| LLM | Groq en cupo gratuito: unas 200 notas al día, el resto espera al día siguiente | Todas las notas el mismo día, unas 3 000 al día (135 millones de tokens de entrada y 27 de salida al mes). El grueso lo codifica Claude Haiku 5.5 (US$0,10 por millón de entrada y US$0,50 de salida), unos **US$27 al mes**, o la mitad en lote. Los casos dudosos, los datos de cada cliente y su informe mensual pasan a Claude Sonnet 5.5 (US$2 y US$10), unos US$60 más. Total, cerca de **US$90 al mes** |
| Radio en castellano | Máquinas de GitHub en CPU, cinco franjas de 45 minutos al día, de lunes a sábado. Gratis porque el repo es público | Servidor con GPU propio, más radios y más horas: **US$500 a 800 al mes** |
| Radio en quechua y aimara | Corre en cada franja desde noviembre: MMS-LID identifica la lengua, MMS transcribe y NLLB-200 traduce ([ejemplo](docs/ejemplo-quechua.md)). En CPU hay un tope de 15 minutos por radio y franja. En noviembre pasaron el filtro 30 fragmentos y el LLM confirmó 2 protestas; ningún hablante nativo los ha revisado todavía | Un detector de idioma (MMS-LID) manda cada minuto al modelo que corresponde: MMS de Meta transcribe quechua y aimara y NLLB-200 lo traduce al castellano para el codificador. Son modelos abiertos y sin licencia de pago; el costo es más tiempo de GPU, **US$100 a 200 al mes**, más un hablante nativo que revisa una muestra al mes (**unos US$100**) |
| Página y datos | GitHub Pages, sin costo | Servidor propio con acceso por cliente y respaldo diario: **US$30 a 60 al mes** |
| Avisos por WhatsApp | Telegram, gratis | WhatsApp Business de Meta: cada aviso es un mensaje de plantilla de utilidad, unos US$0,02 a 0,03 en el Perú. Va dentro del costo por cliente |
| Tráfico en las rutas | Cupo gratuito | Tiempos de viaje de cada tramo cada hora: **unos US$50 al mes** |
| Dominio, correo y monitoreo | Sin costo | **Unos US$20 al mes** |
| **Total** | **US$0** | **US$900 a 1 400 al mes** |

**Licencias de datos.** La base de protestas de la PUCP es de uso académico y ACLED pide una licencia para empresas.
Antes del primer contrato hay dos caminos: un convenio con la PUCP y una licencia de ACLED, o entrenar el modelo
comercial solo con la Defensoría, que es pública, y dejar ACLED fuera (hoy solo valida el modelo). Lo segundo no
cuesta nada y se mide primero cuánto se pierde.

**Por qué esos modelos.** Codificar una nota es extraer campos con un manual cerrado: no pide el modelo más grande,
pide uno barato y constante. Haiku 5.5 cuesta menos que los modelos abiertos de pago (Kimi, DeepSeek o
`gpt-oss-120b`) y sus condiciones comerciales no usan los datos de los clientes para entrenar; `gpt-oss-120b` en Groq queda de
respaldo, como hoy. Antes de cambiar, el nuevo modelo se mide contra las notas ya revisadas a mano y solo se adopta si
iguala el acuerdo actual.

**Por qué la radio cuesta.** No hay forma de leer una radio más rápido de lo que habla: hay que grabarla mientras
transmite y luego pasar el audio a texto, que es lo que más cálculo consume. Con cinco franjas de 45 minutos en 356
radios son unas 1 300 horas de audio al día. En CPU eso ocupa decenas de máquinas. Una GPU lo transcribe varias decenas
de veces más rápido, y por eso conviene pagarla cuando hay contrato.

**Costo por cliente.** Con el supuesto de una operación que recibe unos 40 avisos al mes, 300 notas y 60 fragmentos de radio codificados para su zona y un informe mensual: unos US$5 al mes en tokens (sus datos y su informe con Sonnet 5.5; las notas públicas se codifican una sola vez para todos), unos US$6 de WhatsApp (40 avisos a 5 personas del equipo) y unos US$25 de servidor y almacenamiento de sus datos, cerca de **US$35 por cliente**, frente a los US$1 500 del plan; el resto del costo es fijo y se reparte.

Cada plan cubre por sí solo el costo de operar. Un piloto o un cliente Estándar pagan US$1 500 al mes, y el plan Empresa unos US$2 500. Desde ahí, cada cliente adicional es casi todo margen,
porque su informe y sus alertas salen de los mismos datos. Mientras haya pocos clientes, la revisión de los avisos dudosos y del informe
mensual la hace el fundador; un analista a medio tiempo (unos US$800 al mes) entra a partir del tercer cliente. Con el primer contrato se suman la
empresa formal y un contador (unos US$100 al mes).

**Cómo llegamos a los primeros clientes.** Pilotos con 3 a 5 mineras medianas del sur andino, empezando por las
que tienen operaciones en el Corredor Minero del Sur. La prueba de valor es el [expediente de casos](docs/casos.md)
de cada una.

**Qué sigue.** Pasar de conflictos sociales a toda interrupción de la cadena logística con fuentes públicas que
ya existen y se actualizan a diario:

- vías interrumpidas, del reporte diario del COE-MTC (la SUTRAN cerró su API en noviembre de 2026);
- cierre de puertos por oleaje, de la Marina;
- avisos meteorológicos, del SENAMHI;
- emergencias, de INDECI.

Eso abre la puerta a exportadores, operadores logísticos y aseguradoras.

Para salir de la demo, lo que pidieron quienes la probaron ([pruebas con usuarios](docs/pruebas_usuarios.md)):

- un piloto pagado que mida aciertos y falsas alarmas en una operación real;
- la radio en vivo en un servidor propio, las 24 horas;
- medir la paralización real y no solo el anuncio, en tres capas:
  1. el tránsito de cada tramo de la ruta, que ya se mide: si un tramo se frena muy por debajo de lo normal el día de
     un paro anunciado, el bloqueo queda confirmado;
  2. cámaras en los puntos de corte, leídas con visión por computadora (un modelo abierto como YOLO cuenta vehículos
     detenidos y gente reunida, un cuadro por minuto, en el mismo servidor de la radio). Primero las del cliente, que
     ya tiene cámaras cerca de sus operaciones y a veces sistemas que detectan esto: Tremor recibe sus alertas en vez
     de repetir el trabajo. Después, las cámaras públicas que existan en la ruta;
  3. el satélite, solo para cambios lentos en torno a la operación (campamentos, minería informal, deforestación),
     con Sentinel-2 y Sentinel-1, gratuitos y cada 5 a 12 días. No sirve para ver un bloqueo a tiempo.
  Con eso cada aviso pasa de "anunciado" a "confirmado", y las horas reales de paralización mejoran el modelo.

**Riesgos.** La base de la PUCP es de uso académico y no se redistribuye. ACLED autorizó publicar sus datos en
Tremor. La versión comercial necesita el permiso de la PUCP o seguir solo con las fuentes públicas propias.

## 8. Herramientas del curso

| Herramienta | Sesión | Dónde está | Por qué |
|---|---|---|---|
| LLM con salidas estructuradas | 08 | [`tremor/prensa/codificar.py`](tremor/prensa/codificar.py), [`tremor/llm.py`](tremor/llm.py) | Convierte cada nota en un evento codificado con el manual de la PUCP (acción, actor, adversario, reclamo, lugar, anunciada u ocurrida) en JSON |
| De la voz al texto con Whisper | 13 | [`tremor/radio.py`](tremor/radio.py) | Escucha las radios locales, donde se anuncian los paros antes que en la prensa |

También usa:

- **Scraping y APIs (03):** [`tremor/defensoria.py`](tremor/defensoria.py), [`tremor/sutran.py`](tremor/sutran.py)
  y [`tremor/territorio.py`](tremor/territorio.py), con BCRP, MEF y ENAHO.
- **Un MCP como el del BCRP (04):** [`tremor/mcp_server.py`](tremor/mcp_server.py).
- **GeoPandas (06):** [`tremor/distritos.py`](tremor/distritos.py).
- **GitHub Pages (#203):** [`docs/`](docs/).

## 9. Qué hizo el agente

Yo armé el plan a partir de proyectos previos con aprendizaje automático y conflictividad social; Claude Code fue
el ejecutor.

**Lo que hice yo:**

- diseñé el producto, el plan y el orden de los módulos (`specs/`);
- elegí el problema y las fuentes;
- decidí las reglas del proyecto: costo cero, actores por rol, no leer Facebook y no redistribuir la base de la
  PUCP y pedir permiso a ACLED;
- revisé los resultados contra lo que conozco de los conflictos;
- corregí errores del clasificador, como no contar como protesta que una municipalidad paralice una obra;
- definí qué debía ver un cliente.

**Lo que generó Claude Code:**

- los lectores de la Defensoría, la prensa, el MTC y la radio;
- el modelo y su evaluación;
- la página de inicio, la app, el informe y los vehículos 3D de la ruta;
- el bot de avisos por chat (hoy Telegram; WhatsApp con el contrato);
- los workflows;
- las pruebas.

Cada módulo tiene su especificación en [`specs/`](specs/), escrita con Spec Kit antes del código. Las reglas del
proyecto están en [`.specify/memory/constitution.md`](.specify/memory/constitution.md).

## Datos y licencias

- **Defensoría del Pueblo:** reportes mensuales de conflictos sociales, 271 reportes desde 2004.
- **Base de protestas de la Escuela de Gobierno de la PUCP:** Arce 2024 y EGPP 2025. De uso académico, solo se
  publican agregados por distrito.
- **ACLED:** valida el modelo. Se publica en la rama `datos` con autorización de ACLED. Cita: Armed Conflict
  Location & Event Data (ACLED), www.acleddata.com.
- **Ejecutivo:** notas y comunicados de la PCM, la Policía, el Mininter, el MINAM, el MINEM, el OEFA y la ANA en
  gob.pe (entran como prensa); la revista Willaqniki de la PCM (casos en crisis y en riesgo inminente, trimestral,
  desde 2021) y el informe mensual de la OGASA del MINAM (mesas de diálogo socioambientales). Estos informes no
  entran al modelo, porque empiezan en 2021 y el modelo aprende de 2010 a 2020. La idea de sumarlos vino de
  PulsoTerritorial, el proyecto de un compañero del diplomado.
- **Datos abiertos del Estado:** INEI, MEF, BCRP, MINEM, OEFA, ONPE, SENACE, ANA, INDECI, MTC, SERNANP y Cultura.
- **Estados de emergencia (El Peruano):** los decretos supremos de la PCM desde 2006. Los pide el Mininter con un
  informe de la Policía. Se separa crimen (minería ilegal, narcotráfico) de conflicto social y entran al modelo como
  meses bajo emergencia en la zona.
- **GEOPERÚ (MINAM):** concesiones mineras del catastro de INGEMMET por titular, cruzadas con el territorio de las
  comunidades (`tremor.concesiones`, `docs/concesiones.json`).
- **REINFO (MINEM):** inscripciones vigentes de mineros en formalización por distrito (`tremor.reinfo`). Solo el
  conteo por lugar: no se guarda el nombre ni el RUC de nadie.
- **OpenStreetMap:** el trazo de las carreteras de cada ruta, por el ruteo abierto de OSRM (© colaboradores de
  OpenStreetMap, licencia ODbL). Se calcula una vez con `tremor.tarjeta.caminos` y queda en `docs/caminos.json`.

Código bajo la [licencia](LICENSE) del repositorio.
