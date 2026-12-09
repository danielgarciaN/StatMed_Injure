# StatMed Injury

[![CI](https://github.com/danielgarciaN/StatMed_Injure/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/danielgarciaN/StatMed_Injure/actions/workflows/ci.yml)

**Monitorización preventiva y apoyo a la decisión para el staff de un equipo de fútbol.**
Trabajo Final de Máster (Data Science / IA) · Daniel García Nilo.

**Demo en producción: <https://statmed-injury.vercel.app>**

Este es mi TFM. Partí de una pregunta que me hicieron en un club profesional: con tantos
datos diarios por jugador, ¿cómo sabe el fisio a quién revisar hoy? Construí el pipeline de
datos sobre SoccerMon, la capa de monitorización, los modelos y la aplicación web; en este
repositorio está todo, incluidos los experimentos que no salieron como esperaba.

> ¿Cómo está la plantilla hoy? ¿Quién requiere revisión? ¿Qué ha cambiado en este jugador
> respecto a lo que es habitual *en él*? ¿Qué explica una alerta?

**No predice lesiones ni diagnostica**: el modelo de lesión se investigó a fondo y se
retiró de la aplicación al no superar la puerta de calidad prerregistrada. La app ayuda a
fisioterapeutas y preparadores físicos a **interpretar conjuntamente** carga y bienestar comparando a cada jugador con su propio histórico.
La interfaz usa masculino genérico; los datos de SoccerMon proceden de futbolistas femeninas.

![Dashboard](docs/entregas/img/00_dashboard_pantalla.png)

## En un minuto

| | |
|---|---|
| **Problema** | Los clubes tienen muchos datos longitudinales por jugador; lo difícil es saber qué ha cambiado y a quién revisar |
| **Usuarios** | Fisioterapeutas, preparadores físicos, readaptadores, staff médico |
| **Datos** | [SoccerMon](https://zenodo.org/records/10033832) (CC BY 4.0), los 5 ficheros del registro: 2 equipos femeninos noruegos, 2020–2021. Subjetivo (sRPE, bienestar, molestias) + **GPS STATSports 2020–2021 de ambos equipos (≈ 100 GB, procesados en streaming)**. 78 jugadores reales, 30.336 jugador-días, 9.953 con GPS |
| **Producto** | App web con 5 pantallas: Dashboard, Plantilla, Alertas (con gestión del staff), Análisis (perfil con resumen del seguimiento, recuperación y disposición previstas) y Predicciones (rankings de recuperación y disposición para mañana) |
| **Monitorización** | Capa estadística: valor actual vs. habitual de cada jugador → señales → alertas. **No es ML** |
| **ML** | Puerta de calidad prerregistrada. **En producto:** recuperación prevista (XGBoost, 0,38 frente a 0,27 de la persistencia) y disposición prevista + GPS (walk-forward 0,46 frente a 0,14). **Riesgo de lesión (7 días): RECHAZADO y retirado de la app** en la iteración final: 6 clasificadores, Cox, riesgo discreto y DeepHit; ninguno supera a la regla "molestia reciente" ([resultados](docs/models/injury_final_results.md)) |

## Arquitectura

**Monitorización estadística ≠ Machine Learning.** Dos ramas que salen del mismo Gold y
nunca se mezclan:

```
SoccerMon (subjetivo + GPS)
        ↓
    Pipeline (Bronze → Silver → Gold)
        ↓
      Gold (jugador-día)
        ├── Monitorización → Señales → Alertas          "¿qué está pasando?"
        ├── ML recuperación → model_outputs (aprobado)  "¿cómo responderá mañana?"
        ├── ML disposición + GPS → model_outputs (aprobado)
        └── ML lesión → solo investigación (retirado de la app)
                        ↓
                 FastAPI → App (perfil: Seguimiento · Recuperación prevista · Disposición prevista)
```

```mermaid
flowchart LR
    Z[(Zenodo<br/>SoccerMon)] --> B[Bronze] --> S[Silver] --> G[Gold<br/>jugador-día]
    Z2[(GPS 2020–2021<br/>4 zips ≈ 100 GB)] -->|streaming,<br/>agregado| S
    G --> F[Features] --> M[Señales<br/>y alertas] --> DB[(Supabase)]
    F --> ML[Experimento ML<br/>+ registro] --> INF[Inferencia] -->|model_outputs<br/>solo si aprobado| DB
    DB --> API[FastAPI] --> WEB[Next.js] --> U((Staff))
```

Más diagramas (flujo de datos, ERD, alertas, ML, despliegue): [docs/architecture/arquitectura.md](docs/architecture/arquitectura.md).

## Mapa del repositorio

| Carpeta | Qué hay |
|---|---|
| [`pipeline/`](pipeline/) | Orquestación: un comando ejecuta todo el flujo de datos |
| [`src/`](src/) | Lógica reproducible: `ingestion` (Bronze), `cleaning` (Silver), `transformation` (Gold), `features`, `monitoring` (señales), `alerts`, `models`, `evaluation`, `storage` (carga a BD) |
| [`data/`](data/) | Capas de datos (fuera de Git) + **muestra real de 6 jugadoras** en `data/samples/` |
| [`notebooks/`](notebooks/) | Exploración y lectura de resultados: EDA, validación de señales, modelos |
| [`models/results/`](models/results/) | Métricas y registros de los experimentos (`*_summary.json`, `*_log.txt`); sin binarios |
| [`supabase/migrations/`](supabase/migrations/) | Esquema versionado de la base de datos (RLS) |
| [`backend/`](backend/) | API FastAPI: router → servicio → repositorio → base de datos |
| [`frontend/`](frontend/) | Next.js + TypeScript strict + Tailwind + Recharts |
| [`tests/`](tests/), [`backend/tests/`](backend/tests/) | Pipeline, features, **leakage**, señales y contrato de la API |
| [`docs/`](docs/) | Documentación (ver abajo) |

## Resultados clave

**Datos** — 30.336 jugador-días reales en Gold (78 jugadores), de los que 9.953 tienen GPS
agregado (distancia, alta velocidad, sprint, aceleraciones). Las 162 filas de lesión del
dataset son reportes diarios: agrupadas, **40 episodios**; **33 inicios observados en 12
jugadores** (dos acumulan 14). Esquema:
[docs/data/gold-schema.md](docs/data/gold-schema.md).

**Monitorización** — Alerta en el 14,5 % de los jugador-días: unas 3,7 alertas diarias en un
equipo de 21 jugadores. Cada una explica qué cambió, desde cuándo y frente a qué valor habitual.
Reglas v2: incluyen el semáforo de fisio (molestia en los últimos 14 días = prioridad).

**Modelo de lesión (iteración final, prerregistrada)** — ¿empieza un episodio de molestias
en 7 días? Hay 23.665 filas en riesgo con 210 positivas, que corresponden a 30 inicios.

| Candidato | PR-AUC temporal | PR-AUC jugador no visto | Episodios anticipados (top 10 %, temporal) | Puerta v2 |
|---|---|---|---|---|
| **Baseline · molestia reciente** | **0,062** | **0,104** | 10 de 19 | — |
| Logística, imputación causal (elegida) | 0,052 | 0,134 | 12 de 19 | REJECTED |
| Logística, mediana del equipo | 0,064 | 0,134 | 14 de 19 | EXPERIMENTAL |
| XGBoost | 0,054 | 0,113 | 9 de 19 | REJECTED |
| Cox · DeepHit (C-index temporal) | 0,765 · 0,682 frente a 0,853 de la regla | | | no supera |

Ninguna mejora es significativa (el IC 95 % incluye el 0) y en el último semestre el modelo
elegido queda por debajo de la regla. **Decisión B:** el modelo de lesión se retira de la
aplicación y la investigación se conserva. Detalle:
**[resultados finales](docs/models/injury_final_results.md)** ·
[Entrega 03](docs/entregas/03_machine_learning.md) · [model card](docs/models/model_card.md).

**Umbrales de revisión (criterio de fisio contrastado)** — Se probaron 21 umbrales prácticos
(ACWR > 1,5, subida semanal > 15 %, monotonía > 2, 7 días sin descanso, sueño < 7 h…). El
único sólido es el **tiempo desde la última molestia**: con una molestia en los últimos 14
días, el 17–21 % inicia otra en 7 días, frente al 0,2 % de quien nunca ha reportado. Los
umbrales clásicos de carga no se sostienen aquí (riesgo relativo ≈ 1). Propuesta de semáforo:
[docs/methodology/umbrales_fisio.md](docs/methodology/umbrales_fisio.md).

## Cómo ejecutar

Requisitos: Python ≥ 3.12 y Node ≥ 22.

```bash
# 0) Instalar
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cd frontend && npm ci && cd ..

# 1) Datos → Bronze → Silver → Gold → features → señales/alertas
python -m pipeline.run --sample      # con la muestra versionada (no descarga nada)
python -m pipeline.run               # dataset completo: subjective.zip (+ objective-Team*.zip si están) en data/raw/
python -m pipeline.run --no-validation-players   # solo SoccerMon (sin los 4 perfiles sintéticos de validación)

# 2) Experimento de ML + inferencia (~25 min, necesita el dataset completo)
python -m src.models.train
python -m pipeline.run               # vuelve a ejecutar la inferencia con el modelo registrado
python -m src.evaluation.thresholds   # umbrales de fisio (~1 min)

# 3) API  →  http://127.0.0.1:8000/docs
DATA_SOURCE=files python -m uvicorn app.main:app --app-dir backend --port 8000
#   PowerShell:  $env:DATA_SOURCE="files"; python -m uvicorn app.main:app --app-dir backend --port 8000

# 4) Web  →  http://localhost:3000
cd frontend && npm run dev

# Comprobaciones
python -m ruff check . && python -m pytest -q
cd frontend && npm run lint && npm run typecheck && npm test && npm run build
```

- `DATA_SOURCE=files` hace que la API lea `data/` directamente (sin base de datos). Con
  `DATA_SOURCE=postgres` (por defecto) lee de Supabase usando `DATABASE_URL` de `.env`.
- Cargar en Supabase: `python -m pipeline.run --load` (requiere `PIPELINE_DATABASE_URL`).
- Con `make`: `make setup`, `make pipeline-sample`, `make test`, `make api`, `make web`.
- Obtener el dataset: [data/README.md](data/README.md). Variables: [.env.example](.env.example).

## Documentación

| Documento | Para qué |
|---|---|
| [**Guía del proyecto**](docs/guia_del_proyecto.md) | Todo explicado de principio a fin: cómo funciona, decisiones, preguntas frecuentes y guion de demo |
| [Datos](docs/data/datos.md) | Fuente, licencia, capas, diccionario, calidad y EDA |
| [Features, señales y alertas](docs/methodology/features_y_senales.md) | Cómo se calcula lo "habitual" y cuándo se alerta (con ejemplo numérico) |
| [Modelado](docs/models/modelado.md) | Target, anti-leakage, validación, resultados y decisión |
| [Umbrales de fisio](docs/methodology/umbrales_fisio.md) | Qué números justifican revisar a una jugadora, contrastados con los datos |
| [Producto](docs/product/producto.md) | Pantallas, perfil del jugador, alertas, vocabulario |
| [Benchmark profesional](docs/product/competitive-benchmark.md) | VALD, Kitman, Smartabase, Catapult, Teamworks: qué aplicar y qué no |
| [Auditoría de textos](docs/product/auditoria-textos.md) | Qué texto viene de datos y qué se eliminó |
| [Linaje de métricas](docs/data/metric-lineage.md) | De la pantalla a la columna de origen |
| [Métricas, escalas y lenguaje](docs/data/metric-definitions.md) · [Carga y estado del día](docs/data/load-definitions.md) | Escalas verificadas, orientación, auditoría de carga, sin dato ≠ descanso ≠ 0 |
| [Resumen, alertas y cronología](docs/product/resumen-alertas-timeline.md) · [Predicciones](docs/models/prediction-definitions.md) | Resumen del seguimiento, gestión de alertas, página Predicciones |
| [Estado del proyecto](docs/project-status.md) | DONE / VALIDATING / PENDING / BLOCKED |
| [Revisión de reglas con fisio](docs/product/physio_rules_review.md) | Preguntas para pasar de heurística a regla informada por la práctica |
| [Esquema Gold y GPS](docs/data/gold-schema.md) | Inventario de los zips, Bronze/Silver/Gold con GPS, volumen |
| [Model cards](docs/models/model_card.md) | Recuperación y disposición + GPS (aprobados); lesión (rechazado, retirado) |
| [**Lesión · resultados finales**](docs/models/injury_final_results.md) · [prerregistro](docs/models/injury_final_preregistration.md) | Iteración final del modelo de lesión y decisión B |
| [Predicción de lesión](docs/models/injury_forecasting.md) · [Recuperación](docs/models/recovery_forecasting.md) · [DeepHit](docs/models/deephit_experiment.md) · [Puerta de calidad](docs/models/quality_gate.md) | Experimentos ML de la iteración 3 |
| [ML: objetivo y arquitectura](docs/models/ml_pipeline.md) | Monitorización vs modelo, flujo hasta `model_outputs` |
| [Arquitectura](docs/architecture/arquitectura.md) · [Despliegue](docs/architecture/despliegue.md) | Diagramas, base de datos, infraestructura |
| [Decisiones](docs/decisions.md) | Registro de decisiones y alternativas descartadas |
| [Auditoría inicial](docs/audit.md) | Estado del repo antes de este trabajo |
| Entregas | [02 · Datos](docs/entregas/02_datos_y_preparacion.md) · [03 · Machine Learning](docs/entregas/03_machine_learning.md) · [04 · Frontal y UX](docs/entregas/04_diseno_frontal_ux.md) |

## Límites conocidos

Molestias autorreportadas (no diagnósticos) · solo 15 jugadoras reportan alguna · sesgo de
adherencia al cuestionario · una única cohorte · GPS solo en días de sesión con dispositivo · sin tests físicos · reglas de alerta
no validadas clínicamente · sin autenticación de usuarios (MVP).

## Datos y licencia

Datos: Midoglu, C. et al. *SoccerMon: A Large-Scale Multivariate Soccer Athlete Health,
Performance, and Position Monitoring Dataset.* Scientific Data 11, 553 (2024).
DOI `10.5281/zenodo.10033832`. Licencia CC BY 4.0. Código: ver [LICENSE](LICENSE).
