# Guía del proyecto StatMed Injury

Esta guía explica **todo lo que hay en el repositorio y cómo funciona**, para poder
entenderlo y defenderlo. Está escrita para leerla de arriba abajo.

Índice: [1. Problema](#1-qué-problema-resuelve) · [2. Mapa del repo](#2-mapa-del-repositorio) ·
[3. De Bronze a la pantalla](#3-cómo-fluyen-los-datos-de-bronze-a-la-pantalla) ·
[4. Pipeline paso a paso](#4-qué-hace-cada-paso-del-pipeline) ·
[5. Señales y alertas](#5-cómo-se-calculan-las-señales-y-alertas) ·
[6. Leakage](#6-cómo-se-evitó-el-leakage) · [7. Modelos](#7-qué-modelos-se-probaron-y-qué-resultó) ·
[8. Base de datos y API](#8-base-de-datos-y-api) · [9. Frontend](#9-frontend) ·
[10. Despliegue](#10-cómo-se-despliega) · [11. Comandos](#11-cómo-ejecutar-cada-cosa) ·
[12. Tests](#12-tests-qué-protegen) · [13. Glosario](#13-glosario) ·
[14. Decisiones](#14-decisiones-y-alternativas-descartadas) · [15. Límites](#15-límites-conocidos) ·
[16. Preguntas del profesor](#16-posibles-preguntas-del-profesor-con-respuesta) ·
[17. Guion de demo](#17-guion-de-demo-de-5-minutos)

---

## 1. Qué problema resuelve

Un club de fútbol recoge cada día datos de cada jugadora: cuánto ha entrenado, cómo de duro
le ha parecido, cómo ha dormido, si está fatigada, si le duele algo. **Tener los datos no es
el problema; interpretarlos juntos sí.** Un fisioterapeuta con 25 jugadoras no puede mirar
cada mañana 25 × 10 series temporales.

StatMed Injury responde a cuatro preguntas:

1. ¿Cómo está la plantilla hoy? → **Dashboard**
2. ¿Qué jugadora necesita revisión? → **Plantilla**
3. ¿Qué cambios se han detectado y por qué? → **Alertas**
4. ¿Qué le pasa a esta jugadora y cómo ha evolucionado? → **Análisis**

La idea central: **comparar a cada jugadora con su propio histórico**. Una fatiga de 2/5
puede ser normal en una jugadora y una caída importante en otra.

Lo que **no** hace: no predice lesiones, no diagnostica y no sustituye al profesional. Es
apoyo a la decisión. Filosofía del máster: **problema → datos → tecnología**.

Los datos son de **SoccerMon**, un dataset abierto de dos equipos femeninos noruegos
(2020–2021). El proyecto se pensó inicialmente con un club profesional; esas conversaciones
validaron el problema, pero **no se usan datos del club ni hay colaboración activa**.

---

## 2. Mapa del repositorio

```
/
├── README.md                puerta de entrada
├── vercel.json              despliegue (web + API en un mismo proyecto)
├── pyproject.toml           dependencias de Python y configuración de pytest/ruff
├── Makefile                 atajos (make pipeline, make test, ...)
├── .env.example             variables necesarias (sin valores)
├── pipeline/run.py          UN comando que ejecuta todo el flujo de datos
├── src/                     lógica reproducible y definitiva
│   ├── utils/config.py          rutas, rangos válidos, tolerancia de episodios
│   ├── ingestion/bronze.py      Bronze: copia intacta + manifiesto
│   ├── cleaning/silver.py       Silver: limpieza y formato largo
│   ├── transformation/gold.py   Gold: tabla jugadora-día + episodios + diccionario
│   ├── features/                métricas derivadas (ventanas, valor habitual)
│   ├── monitoring/              reglas (config.py) y señales (signals.py)
│   ├── alerts/build.py          alertas y textos en español
│   ├── models/                  dataset de modelado, candidatos, entrenamiento
│   ├── evaluation/              particiones de validación y métricas
│   └── storage/postgres.py      carga idempotente en Supabase
├── data/                    capas de datos (NO en Git) + samples/ (muestra, SÍ en Git)
├── notebooks/               01_eda, 02_features, 03_models (lectura y exploración)
├── models/results/          summary.json con las métricas del experimento
├── supabase/migrations/     esquema SQL versionado
├── backend/                 API FastAPI
│   └── app/  api/routes.py → services/monitoring.py → repositories/ → base de datos
├── frontend/                Next.js (src/app = páginas, src/components, src/features, src/lib)
├── tests/ y backend/tests/  tests de pipeline, features, leakage, señales y API
├── scripts/                 utilidades (muestra, OpenAPI, capturas del modo demo)
└── docs/                    documentación y entregas
```

**Notebooks vs `src/`:** los notebooks solo exploran y enseñan resultados. Toda la lógica que
produce datos o métricas está en `src/`, con tests. No hay un notebook gigante que "sea" el proyecto.

---

## 3. Cómo fluyen los datos de Bronze a la pantalla

```
subjective.zip (Zenodo)
   │  python -m pipeline.run
   ▼
BRONZE   data/bronze/      copia byte a byte + manifest.json (hashes, DOI, licencia)
   ▼
SILVER   data/silver/      7 tablas limpias en formato largo + quality_report.json
   ▼
GOLD     data/gold/        player_days (1 fila = jugadora-día) + sesiones + episodios
   ▼
FEATURES data/monitoring/  player_features: ventanas de carga, valor habitual de cada indicador
   ▼
SEÑALES  → ALERTAS         signals.parquet, alerts.parquet (con texto en español)
   │  --load
   ▼
SUPABASE (Postgres, 11 tablas con RLS)
   ▼
FASTAPI  /api/v1/...       lee con un rol de solo lectura y compone las respuestas
   ▼
NEXT.JS  páginas renderizadas en servidor  →  navegador del staff
```

Ejemplo de un dato concreto: la jugadora A16 marca *calidad del sueño = 1* el 31-dic-2021.

1. **Bronze**: está en `wellness/sleep_quality.csv`, fila `31.12.2021`, columna de la jugadora.
2. **Silver**: fila `(player_id, 2021-12-31, sleep_quality=1)` en `wellness`.
3. **Gold**: columna `sleep_quality` de su fila de ese día en `player_days`.
4. **Features**: `sleep_quality_usual = 3,0` (media de sus 28 días anteriores),
   `sleep_quality_z = −2` (está 2 variaciones por debajo).
5. **Señal**: `wellness_below_usual`, métrica `sleep_quality`, nivel *atención*.
6. **Alerta**: ese día coincide con otras 3 señales → una alerta de **prioridad** con el texto
   "Calidad del sueño peor que su rango habitual: 1,0 frente a 3,0 habituales (rango 2,0–4,0…)".
7. **API**: `/api/v1/teams/A/dashboard` la incluye en `attention_players` y `recent_alerts`.
8. **Pantalla**: aparece la primera en "Jugadoras que requieren atención".

---

## 4. Qué hace cada paso del pipeline

Un solo comando: `python -m pipeline.run` (añade `--sample` para la muestra o `--load` para
cargar en Supabase). Tarda ~15 s.

| Paso | Código | Qué hace | Por qué |
|---|---|---|---|
| **Bronze** | `src/ingestion/bronze.py` | Descomprime el zip sin tocar nada y escribe `manifest.json` (SHA-256 por fichero, MD5 del zip comparado con el de Zenodo, DOI, licencia, fecha) | Trazabilidad: poder demostrar de qué datos sale todo |
| **Silver** | `src/cleaning/silver.py` | Pasa los CSV "anchos" (una columna por jugadora) a formato largo; convierte fechas; valida rangos; elimina 6 sesiones imposibles; separa los JSON de lesiones por zona; genera el informe de calidad | Datos limpios, tipados y fáciles de unir |
| **Gold** | `src/transformation/gold.py` | Crea una fila por jugadora y día dentro de su periodo observado; suma la carga de sus sesiones; une bienestar, molestias, enfermedad y partido; **agrupa los reportes de lesión en episodios** | Tabla única, apta para la app y el análisis |
| **Features** | `src/features/monitoring_features.py` | Calcula ventanas de carga y el "valor habitual" de cada indicador usando solo el pasado | Base de las señales y de los modelos |
| **Señales** | `src/monitoring/signals.py` | Marca cuándo un valor se sale de lo habitual | Núcleo del producto |
| **Alertas** | `src/alerts/build.py` | Agrupa señales por jugadora-día, asigna nivel y escribe el texto | Lo que lee el staff |
| **Load** | `src/storage/postgres.py` | Vacía y recarga las tablas en una transacción | La API lee de Supabase |

Decisiones de limpieza que conviene saber explicar:

- **Nulo no es cero.** Un día sin cuestionario no tiene valor de bienestar. Un día sin
  sesión tiene carga 0 y `has_session = false` (no se puede distinguir descanso de sesión
  no reportada; se dice tal cual).
- **Periodo observado.** Cada jugadora solo tiene filas entre su primer y su último
  registro. Por eso Gold tiene 25.533 filas y no 50 × 731 = 36.550.
- **Episodios.** El dataset tiene 162 filas de lesión, pero son *reportes diarios de dolor*:
  la misma jugadora y zona en días seguidos. Se agrupan reportes separados por ≤ 7 días →
  **40 episodios**. La tolerancia de 7 sale de mirar los huecos (casi todos de 1–5 días).
- **Sentido de las escalas.** Más alto = mejor en todas (comprobado: tras un día de mucha
  carga, fatiga y dolor muscular bajan).
- **Features fuera de Gold.** Gold es estable; lo que cambia con los experimentos se calcula después.

Detalle: [docs/data/datos.md](data/datos.md).

---

## 5. Cómo se calculan las señales y alertas

**Valor habitual** de un indicador para una jugadora un día = media de sus respuestas en
los **28 días anteriores, sin contar hoy** (mínimo 10 respuestas). **Variación personal** =
su desviación en ese periodo, con un mínimo (0,5 puntos en escalas 1–5) para que alguien que
marca siempre lo mismo no dispare alertas por moverse un punto. **Rango habitual** = habitual
± 1 variación.

**Señal de atención**: el valor de hoy es peor que lo habitual en más de **2** variaciones.
**Prioridad**: más de 3 variaciones, o 3 respuestas seguidas fuera de rango, o 3+ señales el
mismo día, o una molestia importante reportada.

**Ejemplo numérico real** (estado de ánimo, 16-jun-2020):

| | |
|---|---|
| Respuestas en los 28 días previos | 28 |
| Valor habitual (media) | 4,32 |
| Variación personal (desviación) | 0,61 |
| Rango habitual | 3,71 – 4,93 |
| Valor de hoy | 3,0 |
| Distancia | (3,0 − 4,32) / 0,61 = −2,16 → supera 2 → **señal** |
| Racha | 3.ª respuesta seguida fuera de rango → **prioridad** |

Para la carga es igual pero al revés (se vigila el exceso): carga de los últimos 7 días
frente a la de sus semanas anteriores.

Las reglas están en un solo fichero (`src/monitoring/config.py`), con número de versión
(`2026.11-v2`). **Son criterios de producto, no umbrales clínicos.** Se calibraron para que
el volumen sea revisable: alerta en el 14,5 % de los jugadora-días (~3,7 al día en un equipo de 21).

**Semáforo de fisio (v2)**, a partir del análisis de umbrales
([umbrales_fisio.md](methodology/umbrales_fisio.md)): una molestia en los **últimos 14 días**
genera una señal de **prioridad** (es el único factor con evidencia clara: 17–21 % de nueva
molestia en 7 días frente al 0,2 %); de 15 a 60 días la alerta lo indica como "en
seguimiento"; y la **disposición ≤ 5/10** se añade a otras señales, pero no alerta sola
(sola subiría las alertas al 20 %). La gráfica de carga semanal muestra las zonas alta y muy
alta del equipo (P75/P90) como referencia para planificar, no como riesgo.

Importante para la defensa: comprobamos si las señales **anticipaban** molestias pasadas y
**no**: 39 % de los episodios tuvo alguna señal en los 7 días previos, frente a un 46 % de
cualquier semana normal. El valor de las señales es descriptivo ("algo ha cambiado en ella,
mira esto"), no predictivo.

Detalle: [docs/methodology/features_y_senales.md](methodology/features_y_senales.md).

---

## 6. Cómo se evitó el leakage

*Leakage* = que el modelo (o una métrica) use información que no tendría en el momento real
de uso. Pregunta de oro para cada columna: **"¿tendría este dato al cierre del día t?"**

| Fuente de fuga | Qué se hizo | Test |
|---|---|---|
| Ventanas que miran al futuro | Todas terminan en *t*; el valor habitual excluye *t* | Cambiar datos futuros no altera ninguna feature pasada; calcular con el histórico cortado da lo mismo |
| Predecir algo que ya está pasando | Se excluyen los días dentro de un episodio | `test_risk_set_excludes_days_inside_an_episode` |
| Target que incluye hoy | Solo cuenta inicios en *t+1 … t+7* | `test_target_only_looks_at_future_days` |
| Variables que describen la lesión | Zona, severidad, id de episodio: prohibidas | `test_model_features_do_not_describe_the_injury_itself` |
| Historial con datos futuros | Solo episodios anteriores a *t* | `test_injury_history_only_counts_the_past` |
| Escalado/imputación con datos de test | Dentro del `Pipeline` de scikit-learn | `test_preprocessing_lives_inside_the_model_pipeline` |
| Target de train que pisa el test | Purga de 7 días antes del corte | `test_rolling_origin_trains_only_on_the_past_with_purge` |
| Misma jugadora en train y test | Leave-one-player-out | `test_leave_one_player_out_never_shares_a_player` |
| Futuro no observado tratado como "no lesión" | Se descartan filas sin 7 días siguientes | `test_rows_without_full_future_window_are_censored` |
| Duda sobre la hora del cuestionario | Variante con bienestar retrasado 1 día: mismos resultados | Análisis de sensibilidad |

---

## 7. Qué modelos se probaron y qué resultó

**Pregunta:** al cierre del día, ¿empezará un episodio de molestias en los próximos 7 días?

**Datos:** 23.572 jugadora-días, **210 positivos (0,9 %)**, que corresponden a solo 30
inicios en 10 jugadoras.

**Candidatos:** 4 baselines (prevalencia, molestia reciente, regla de monitorización, ACWR)
y 3 modelos (regresión logística, Random Forest, gradient boosting).

**Validación:** temporal (entrenar con el pasado, evaluar en el semestre siguiente) y
leave-one-player-out. Intervalos por bootstrap de jugadoras.

**Resultado (PR-AUC; referencia = 0,009):**

| | Temporal | Jugadora no vista |
|---|---|---|
| Baseline molestia reciente | 0,062 | 0,104 |
| Regresión logística | 0,068 | 0,129 |
| Random Forest | 0,051 | 0,061 |
| Gradient boosting | 0,031 | 0,061 |
| Regla de monitorización / ACWR | ≈ 0,007 | ≈ 0,009 |

**Cómo leerlo:**

1. La regla "quien tuvo una molestia hace poco, repite" ya es 7–12 veces mejor que el azar.
2. La regresión logística queda un poco por encima, pero la diferencia **no es
   significativa** (el intervalo incluye el 0 en las dos validaciones).
3. Si al modelo le quitas el historial de molestias, se hunde (0,022). Si le dejas **solo**
   el historial, rinde igual (0,067). → **La carga y el bienestar no predicen** el inicio de
   molestias en estos datos.
4. Los modelos más complejos son peores y menos explicables.

**Decisión:** gana el baseline (navaja de Ockham y matriz 1–4 del profesor: 3,60 frente a
3,55). El producto **no muestra puntuaciones de modelo**; la sección *Model insights* enseña
esta comparación y sus cautelas.

**Por qué es un buen resultado para un TFM:** el diseño es riguroso, la conclusión es honesta
y está explicada. Un modelo que "acertara" con 30 eventos autorreportados sería sospechoso.

**Por qué no DeepHit/survival como el artículo:** con ~30 eventos no hay base estadística, y
el artículo usa informes de lesión no públicos y GPS. No se copia lo que no se puede sostener.

Detalle: [docs/models/modelado.md](models/modelado.md).

---

## 8. Base de datos y API

**Supabase (Postgres)**, 11 tablas: `teams`, `players`, `player_days` (Gold),
`training_sessions`, `player_features`, `injury_episodes`, `signals`, `alerts`,
`data_dictionary`, `pipeline_runs`, `model_runs`. Esquema en `supabase/migrations/`.

Seguridad: RLS en todas las tablas; el rol `statmed_api` solo puede leer; `statmed_pipeline`
escribe; los roles públicos de Supabase no tienen acceso. El frontend **nunca** accede a Supabase.

**API FastAPI** (`backend/`), capas `router → servicio → repositorio`:

| Endpoint | Para qué |
|---|---|
| `GET /health` | Comprobación pública |
| `GET /api/v1/teams` | Equipos y su fecha por defecto |
| `GET /api/v1/teams/{id}/dashboard?date=` | Dashboard |
| `GET /api/v1/teams/{id}/squad?date=` | Plantilla |
| `GET /api/v1/teams/{id}/alerts?date=&days=&level=` | Alertas con sus señales |
| `GET /api/v1/players/{id}?date=` | Ficha: estado, lecturas, carga, alerta vigente |
| `GET /api/v1/players/{id}/series?days=` | Series diarias con rango habitual |
| `GET /api/v1/players/{id}/timeline?days=` | Cronología |
| `GET /api/v1/players/{id}/injuries` | Episodios |
| `GET /api/v1/predictions` | Tarjetas de los modelos (qué predicen, validación y estado) |
| `GET /api/v1/meta` | Fuente, licencia, reglas, diccionario, limitaciones |

Hay dos repositorios con el mismo contrato: `PostgresRepository` (producción) y
`FilesRepository` (lee `data/`; sirve para ejecutar sin credenciales y para los tests).
La API **no calcula estadística**: solo decide qué enseñar para una fecha.

Documentación interactiva: `http://127.0.0.1:8000/docs`.

---

## 9. Frontend

Next.js 16 (App Router) + TypeScript strict + Tailwind + Recharts.

- Las páginas son **componentes de servidor**: piden los datos a la API desde el servidor.
  El navegador no conoce la URL de la API ni el token.
- `src/lib/api.ts`: cliente tipado. Los tipos se **generan del OpenAPI** del backend
  (`npm run types:api`), así frontend y backend no se desincronizan.
- `src/lib/session.ts` + `src/app/actions.ts`: equipo y fecha se guardan en cookies y
  persisten al navegar.
- `src/components/`: estructura (`shell.tsx`), piezas (`ui.tsx`) y gráficos (`charts.tsx`).
- `src/features/`: tabla de plantilla, cronología, selector de jugadora, model insights.
- `src/mocks/`: modo demostración (`NEXT_PUBLIC_USE_MOCKS=true`) con banner visible.
- Todas las vistas tienen estados de carga, vacío y error.

Detalle: [docs/product/producto.md](product/producto.md).

---

## 10. Cómo se despliega

- **GitHub** guarda el código; **GitHub Actions** ejecuta lint, tests y build en cada push.
- **Supabase** guarda los datos (proyecto `statmed-injury`, región París).
- **Vercel** aloja frontend y backend en un único proyecto con dos servicios (`vercel.json`).
- La carga de datos se hace desde el equipo local: `python -m pipeline.run --load`.

Detalle y variables: [docs/architecture/despliegue.md](architecture/despliegue.md).

---

## 11. Cómo ejecutar cada cosa

| Quiero… | Comando |
|---|---|
| Instalar | `pip install -e ".[dev]"` y `cd frontend && npm ci` |
| Ejecutar el pipeline con la muestra | `python -m pipeline.run --sample` |
| Ejecutar el pipeline completo | `python -m pipeline.run` (con `data/raw/subjective.zip`) |
| Cargar en Supabase | `python -m pipeline.run --load` |
| Entrenar y evaluar modelos | `python -m src.models.train` |
| Tests de Python | `python -m pytest -q` |
| Linter de Python | `python -m ruff check .` |
| API en local sin base de datos | `DATA_SOURCE=files python -m uvicorn app.main:app --app-dir backend --port 8000` |
| API en local contra Supabase | `python -m uvicorn app.main:app --app-dir backend --port 8000` |
| Web en local | `cd frontend && npm run dev` |
| Comprobar el frontend | `cd frontend && npm run lint && npm run typecheck && npm test && npm run build` |
| Regenerar tipos de la API | `python scripts/export_openapi.py && cd frontend && npm run types:api` |
| Regenerar la muestra | `python scripts/make_sample.py` |
| Capturas de pantalla | `cd frontend && node scripts/screenshots.mjs` |

En PowerShell las variables se ponen así: `$env:DATA_SOURCE="files"; python -m uvicorn ...`

---

## 12. Tests: qué protegen

57 tests de Python y 8 de frontend. No persiguen cobertura; cada uno evita un error real.

| Fichero | Qué protege |
|---|---|
| `tests/test_pipeline.py` | Bronze intacto, rangos, una fila por jugadora-día, carga = suma de sRPE, nulo ≠ 0, agrupación en episodios, diccionario = columnas reales |
| `tests/test_features.py` | Ventanas exactas, sin infinitos, lo habitual excluye hoy, sin referencia con pocas respuestas, **sin dependencia del futuro** |
| `tests/test_leakage.py` | Target, conjunto en riesgo, censura, particiones, preprocesado |
| `tests/test_signals.py` | Cuándo salta (y cuándo no) una señal, escalado a prioridad, textos sin jerga |
| `backend/tests/test_api.py` | Contrato de cada endpoint, token, 404, orden de la plantilla |
| `frontend/src/lib/squad.test.ts` | Formato en español, sentido de las lecturas, filtro y orden de la tabla |

Los tests de Python ejecutan el **pipeline real sobre la muestra versionada**, por eso
funcionan en CI sin descargar nada ni usar secretos.

---

## 13. Glosario

| Término | Significado |
|---|---|
| **RPE** | Esfuerzo percibido de una sesión, de 1 a 10 |
| **sRPE / carga (UA)** | RPE × minutos de la sesión. Unidades arbitrarias |
| **Carga semanal** | Suma de la carga de los últimos 7 días |
| **ATL / CTL** | Carga aguda (media de 7 días) y crónica (media de 28 o 42 días) |
| **ACWR** | ATL ÷ CTL: carga reciente respecto a la habitual |
| **Monotonía / strain** | Media ÷ desviación de la semana; carga semanal × monotonía |
| **Bienestar (wellness)** | Cuestionario diario: fatiga, ánimo, disposición, sueño, dolor muscular, estrés |
| **Valor habitual** | Media de la jugadora en sus 28 días anteriores |
| **Rango habitual** | Valor habitual ± su variación personal |
| **Señal** | Un indicador fuera de lo habitual para esa jugadora |
| **Alerta** | Las señales de una jugadora en un día, con nivel y explicación |
| **Episodio** | Reportes de dolor de una jugadora separados por ≤ 7 días |
| **Bronze / Silver / Gold** | Dato original / limpio / integrado y listo para usar |
| **Feature** | Variable derivada (p. ej. carga semanal) |
| **Leakage** | Usar información que no estaría disponible al predecir |
| **Baseline** | Regla simple con la que se compara cualquier modelo |
| **PR-AUC** | Calidad de la ordenación cuando hay pocos positivos; su referencia es la prevalencia |
| **Leave-one-player-out** | Validar en una jugadora que el modelo no ha visto |
| **Bootstrap** | Remuestrear para obtener un intervalo de confianza |
| **RLS** | Row Level Security: permisos de Postgres a nivel de fila |
| **Puerta de calidad** | Condición para que un modelo salga al producto |

---

## 14. Decisiones y alternativas descartadas

Registro completo: [docs/decisions.md](decisions.md). Las más importantes:

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Producto = monitorización; ML = experimento | Un "predictor de lesiones" | Los datos no lo sostienen y sería irresponsable |
| Comparar con el histórico propio | Umbrales universales | Cada jugadora usa la escala a su manera |
| Gold jugadora-día sin features | Gold con todas las features | No regenerar Gold en cada experimento |
| Episodios con tolerancia de 7 días | Contar las 162 filas como lesiones | Son reportes diarios del mismo problema |
| k = 7 días | k = 1 (30 positivos) | Muestra insuficiente |
| Sin survival/DeepHit | Replicar el artículo | ~30 eventos; datos no públicos |
| Baseline como ganador | Regresión logística | Mejora no significativa; el más simple |
| Sin SHAP | Añadir SHAP | No aporta si el modelo no supera al baseline |
| `HistGradientBoosting` | XGBoost/LightGBM | Sin dependencias extra; admite nulos |
| Dos roles de BD + RLS | Service role en el backend | Mínimo privilegio |
| Render en servidor + token | Llamar a la API desde el navegador | No exponer token ni URL |
| Repositorio de ficheros además de Postgres | Solo Postgres | Ejecutar y testear sin credenciales |
| Un proyecto Vercel con dos servicios | Dos proyectos | Un dominio, menos configuración |
| Reescribir la capa de datos del frontend | Adaptar la antigua | Calculaba las alertas en el navegador sobre otro esquema |
| Mantener `master` | Renombrar a `main` | Sin valor y con riesgo para CI/despliegue |

---

## 15. Límites conocidos

1. **Molestias autorreportadas**, no lesiones diagnosticadas; sin fecha real de alta.
2. **Sesgo de reporte**: 15 de 50 jugadoras; 36 de 40 episodios en un equipo.
3. **Adherencia irregular** (12 %–99 %): sin dato no hay señal.
4. **Reglas no validadas clínicamente**; falta la validación con el fisioterapeuta.
5. **Una cohorte** femenina noruega con COVID-19 de por medio: no generalizable.
6. **Sin GPS, FC ni tests físicos** en esta fase.
7. **Datos históricos**: "hoy" es una fecha elegida, no tiempo real.
8. **Sin autenticación de usuarios** (MVP): la protección es el token entre servidores.
9. La API memoriza los equipos al arrancar: tras recargar datos hay que reiniciarla.

---

## 16. Posibles preguntas del profesor, con respuesta

**¿Por qué no hay un modelo de predicción de lesiones en la app?**
Porque lo evaluamos con rigor y no supera a una regla trivial.
- Se probaron cuatro iteraciones; la última fue prerregistrada e incluyó Cox y DeepHit.
- Con 33 inicios autorreportados en 12 jugadoras, enseñar una "probabilidad de lesión"
  sería engañoso, así que el modelo se retiró de la aplicación (decisión B,
  [resultados](models/injury_final_results.md)).

El valor del producto está en la monitorización explicable y en dos modelos de mañana que sí
superan la puerta: recuperación y disposición con GPS.

**¿Entonces el ML no sirve para nada?**
Sirve para saber qué *no* se puede afirmar: que carga y bienestar subjetivos no predicen
molestias en estos datos, y que el historial reciente es el único indicador útil (ya está
como contexto en las alertas). Además deja montado todo el marco (target, validación, tests)
para cuando haya mejores datos.

**¿Cómo sabes que no hay leakage?**
Hay tests automáticos: alterar el futuro no cambia ninguna feature pasada; el conjunto en
riesgo excluye días en lesión; el target solo mira hacia delante; el preprocesado está en el
Pipeline; las particiones no comparten tiempo ni jugadora. Y la variante con bienestar
retrasado un día da lo mismo.

**¿Por qué PR-AUC y no accuracy?**
Con un 0,9 % de positivos, decir siempre "no" acierta el 99,1 %. PR-AUC mide si los avisos
aciertan, y se compara con la prevalencia.

**¿Por qué los intervalos de confianza son tan anchos?**
Porque los positivos se concentran en 10 jugadoras y remuestreamos jugadoras, no filas.
Remuestrear filas daría intervalos estrechos pero falsos.

**¿Por qué 7 días de tolerancia para un episodio?**
Por la distribución de huecos entre reportes: casi todos de 1–5 días y un valle a partir de
6–7. Con 3 días saldrían 63 episodios (partiendo molestias continuas) y con 14, 29.

**¿Por qué 2 variaciones para alertar?**
Es una heurística calibrada por carga de revisión (12,8 % de jugadora-días con las reglas v1;
14,5 % con el semáforo de fisio de la v2). Está versionada
y es lo primero que se validaría con el fisioterapeuta.

**¿Cómo sabes que más alto es mejor en las escalas?**
Empíricamente: todas correlacionan positivamente con la disposición para entrenar, y fatiga
y dolor muscular bajan tras días de carga alta. El artículo no detalla los extremos.

**¿Por qué features fuera de Gold?**
Para no tocar Gold en cada experimento. Gold es el dato limpio e integrado; las features
son un paso posterior reproducible.

**¿Qué pasa con las jugadoras con pocos datos?**
No se alerta: aparecen como "sin referencia suficiente" o "sin datos recientes" (gris).

**¿Qué harías con datos de un club real?**
Añadir lesiones diagnosticadas con alta, GPS agregado por sesión, disponibilidad y RTP;
validar umbrales con el fisioterapeuta; autenticación; carga diaria automática.

**¿Por qué Supabase/FastAPI/Next.js?**
Postgres gestionado con seguridad por filas, API en Python (mismo lenguaje que el pipeline)
y frontend con render en servidor que oculta credenciales. Todo en planes gratuitos.

**¿Es reproducible?**
Sí: `pip install -e ".[dev]"`, `python -m pipeline.run --sample`, `pytest`. La CI lo hace en cada push.

**¿Dónde están los datos personales?**
No hay: el dataset está anonimizado por sus autores y publicado con consentimiento.

---

## 17. Guion de demo de 5 minutos

Preparación: equipo **Equipo A**, fecha **15-sep-2021** (plena temporada).

| Min | Qué enseñar | Qué decir |
|---|---|---|
| 0:00 | README (tabla "En un minuto") | Problema: muchos datos, difícil saber a quién revisar. Usuario: fisio y preparador físico. Datos: SoccerMon, abierto |
| 0:40 | **Dashboard** | "¿Cómo está mi plantilla?": 25 jugadoras, cuántas en atención y prioridad, y por qué. Bienestar del equipo hoy frente a lo habitual |
| 1:30 | **Plantilla** | Cada valor se compara con lo habitual de esa jugadora. Filtrar por *Prioridad*, ordenar, entrar en la primera |
| 2:10 | **Análisis** de esa jugadora | Alerta vigente: qué, desde cuándo, actual, habitual. Carga con su rango. Bienestar con la banda gris. "Rendimiento físico: no disponible en este dataset" (no se inventa) |
| 3:10 | **Alertas** → "Cómo se generan" | Reglas versionadas, heurísticas de producto, no clínicas |
| 3:40 | *Model insights* (final de Análisis) | "Probamos 3 modelos contra 4 baselines. Ninguno supera a 'molestia reciente'. Por eso la app no muestra probabilidades" |
| 4:20 | `docs/models/modelado.md` o el diagrama de arquitectura | Anti-leakage con tests, validación temporal y por jugadora, pipeline en un comando |
| 4:45 | Cierre | Límites y siguiente paso: validar umbrales con el fisioterapeuta y añadir datos objetivos |

Frase de cierre: *"No es una IA que predice lesiones: es una herramienta que le dice al
staff qué ha cambiado en cada jugadora y por qué, y que es honesta sobre lo que los datos no permiten afirmar."*
