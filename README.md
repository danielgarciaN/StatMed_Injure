# StatMed Injury

**Monitorización preventiva y apoyo a la decisión para el staff de un equipo de fútbol.**
Trabajo Final de Máster (Data Science / IA) · Daniel García Nilo.

> ¿Cómo está la plantilla hoy? ¿Quién requiere revisión? ¿Qué ha cambiado en este jugador
> respecto a lo que es habitual *en él*? ¿Qué explica una alerta?

No predice lesiones ni diagnostica: ayuda a fisioterapeutas y preparadores físicos a
**interpretar conjuntamente** carga y bienestar comparando a cada jugador con su propio histórico.
La interfaz usa masculino genérico; los datos de SoccerMon proceden de futbolistas femeninas.

![Dashboard](docs/entregas/img/00_dashboard_pantalla.png)

## En un minuto

| | |
|---|---|
| **Problema** | Los clubes tienen muchos datos longitudinales por jugadora; lo difícil es saber qué ha cambiado y a quién revisar |
| **Usuarios** | Fisioterapeutas, preparadores físicos, readaptadores, staff médico |
| **Datos** | [SoccerMon](https://zenodo.org/records/10033832) (CC BY 4.0): 2 equipos femeninos noruegos, 2020–2021, 50 jugadoras. Solo la parte subjetiva (carga sRPE, bienestar, molestias) |
| **Producto** | App web con 4 pantallas: Dashboard, Plantilla, Alertas, Análisis |
| **Núcleo** | Capa estadística explicable: valor actual vs. valor habitual de cada jugadora → señales → alertas con texto |
| **ML** | Experimento evaluado con rigor. **Resultado: ningún modelo supera a la regla "molestia reciente"**, así que el producto no muestra puntuaciones de modelo |

## Arquitectura

```mermaid
flowchart LR
    Z[(Zenodo<br/>SoccerMon)] --> B[Bronze] --> S[Silver] --> G[Gold<br/>jugadora-día]
    G --> F[Features] --> M[Señales<br/>y alertas] --> DB[(Supabase)]
    G -.-> ML[Experimento ML] -.->|solo métricas| DB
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
| [`models/results/`](models/results/) | Métricas del experimento (`summary.json`); sin binarios |
| [`supabase/migrations/`](supabase/migrations/) | Esquema versionado de la base de datos (RLS) |
| [`backend/`](backend/) | API FastAPI: router → servicio → repositorio → base de datos |
| [`frontend/`](frontend/) | Next.js + TypeScript strict + Tailwind + Recharts |
| [`tests/`](tests/), [`backend/tests/`](backend/tests/) | Pipeline, features, **leakage**, señales y contrato de la API |
| [`docs/`](docs/) | Documentación (ver abajo) |

## Resultados clave

**Datos** — 25.533 jugadora-días en Gold; cuestionario respondido el 67 % de los días. Las
162 filas de lesión del dataset son reportes diarios: agrupadas, **40 episodios** en 15 jugadoras.

**Monitorización** — Alerta en el 14,5 % de los jugadora-días: unas 3,7 alertas diarias en un
equipo de 21 jugadoras. Cada una explica qué cambió, desde cuándo y frente a qué valor habitual.
Reglas v2: incluyen el semáforo de fisio (molestia en los últimos 14 días = prioridad).

**Modelo** (¿empieza un episodio de molestias en 7 días?; 210 positivos de 23.572, 0,9 %):

| Candidato | PR-AUC temporal | PR-AUC jugadora no vista |
|---|---|---|
| Baseline · prevalencia | 0,009 | 0,005 |
| **Baseline · molestia reciente** | **0,062** | **0,104** |
| Baseline · regla de monitorización | 0,007 | 0,009 |
| Regresión logística | 0,068 | 0,129 |
| Random Forest | 0,051 | 0,061 |
| Gradient boosting | 0,031 | 0,061 |

La ventaja de la regresión logística no es significativa (el IC 95 % de la diferencia incluye
el 0 en ambas validaciones) y desaparece al quitar el historial de molestias: carga y bienestar
no aportan señal predictiva en estos datos. **Gana el baseline.** Detalle: [docs/models/modelado.md](docs/models/modelado.md).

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
python -m pipeline.run               # dataset completo: copia antes subjective.zip a data/raw/

# 2) Experimento de ML (opcional, ~25 min, necesita el dataset completo)
python -m src.models.train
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
| [ML: objetivo y arquitectura](docs/models/ml_pipeline.md) | Monitorización vs modelo, flujo hasta `model_outputs` |
| [Arquitectura](docs/architecture/arquitectura.md) · [Despliegue](docs/architecture/despliegue.md) | Diagramas, base de datos, infraestructura |
| [Decisiones](docs/decisions.md) | Registro de decisiones y alternativas descartadas |
| [Auditoría inicial](docs/audit.md) | Estado del repo antes de este trabajo |
| Entregas | [02 · Datos](docs/entregas/02_datos_y_preparacion.md) · [03 · Machine Learning](docs/entregas/03_machine_learning.md) · [04 · Frontal y UX](docs/entregas/04_diseno_frontal_ux.md) |

## Límites conocidos

Molestias autorreportadas (no diagnósticos) · solo 15 jugadoras reportan alguna · sesgo de
adherencia al cuestionario · una única cohorte · sin GPS ni tests físicos · reglas de alerta
no validadas clínicamente · sin autenticación de usuarios (MVP).

## Datos y licencia

Datos: Midoglu, C. et al. *SoccerMon: A Large-Scale Multivariate Soccer Athlete Health,
Performance, and Position Monitoring Dataset.* Scientific Data 11, 553 (2024).
DOI `10.5281/zenodo.10033832`. Licencia CC BY 4.0. Código: ver [LICENSE](LICENSE).
