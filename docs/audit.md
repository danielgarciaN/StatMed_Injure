# Auditoría inicial del repositorio (Fase 0)

Fecha: 16-nov-2026 · Rama auditada: `master` (commit `bdc40b8`) · Solo lectura: no se
cambió nada antes de escribir este informe.

## 1. Resumen

El repo contiene un MVP **funcional pero construido sobre datos sintéticos** y sobre
infraestructura de cuentas antiguas. La estructura de carpetas ya se parece a la objetivo,
pero gran parte está vacía (solo README). No hay datos reales, ni EDA, ni features, ni
modelos. La lógica de "alertas" vive en el frontend como motor de demostración.

| Área | Estado | Gravedad |
|---|---|---|
| Datos reales (SoccerMon) | No existen en el repo; todo es `synthetic.json` | Alta |
| Infraestructura (Supabase/Vercel) | Apunta a cuentas antiguas | Alta |
| Referencias al Espanyol | Presentes en código y docs | Media |
| Secretos en el historial de Git | **No se han encontrado** | — |
| Tests / lint | 23 pasan, 1 falla (codificación en Windows); ruff en verde | Baja |
| Git | Repo anidado dentro de otro repo ajeno | Media |

## 2. Git y GitHub

- **Repo anidado.** La carpeta exterior `Proyectos/StatMed_Injure/` tiene un `.git` cuyo
  remoto es `danielgarciaN/tofu-awards` (otro proyecto) y ve este repo como carpeta sin
  seguimiento. El repo real es `StatMed_Injure/StatMed_Injure/` → remoto
  `danielgarciaN/StatMed_Injure`. No se toca el repo exterior; **recomendación:** borrar
  a mano el `.git` exterior (no lo hago yo porque es de otro proyecto).
- Rama principal: `master` (no `main`), con 2 commits locales sin subir.
- Mensajes de commit mezclados: algunos Conventional Commits y otros `comit`, `comit1`.
- `gh` (GitHub CLI) no está instalado en este equipo; se trabaja con `git` directamente.
- CI (`.github/workflows/ci.yml`): razonable (ruff, mypy, pytest, lint, typecheck, build)
  pero incluye un smoke test con Playwright que alarga la ejecución y dispara solo en `master`.

### Secretos

- Historial completo revisado (`git log --all -p`) buscando JWT, claves `sb_*`,
  `service_role`, cadenas `postgres://usuario:clave@`, tokens de GitHub/Vercel y
  refs de proyecto Supabase: **sin hallazgos reales** (solo una cadena de test
  `postgresql://test:…@127.0.0.1` y hashes de `package-lock.json`).
- Nunca se commitearon `.env`, `.env.local` ni `.vercel/`. Solo `.env.example`.
- En disco (ignorados por Git) sí existen `.env` y `.env.local` con credenciales de las
  **cuentas antiguas** (`DATABASE_URL`, `PIPELINE_DATABASE_URL`, `MIGRATION_DATABASE_URL`,
  `SUPABASE_ACCESS_TOKEN`, `VERCEL_OIDC_TOKEN`, …). **Acción recomendada para Daniel:**
  revocar el `SUPABASE_ACCESS_TOKEN` antiguo y las contraseñas de los roles de la base de
  datos antigua, ya que dejan de usarse.

## 3. Configuración antigua (obsoleta)

| Dónde | Qué apunta a lo antiguo |
|---|---|
| `.vercel/project.json` | `projectId prj_9jYM…`, `orgId team_qkZy…` (cuenta Vercel antigua) |
| `README.md`, `docs/setup.md`, `docs/vercel.md`, `docs/verification.md`, `docs/architecture/inspection.md` | URL del proyecto Vercel antiguo y ref Supabase `apojrxrchppyssqcpnhj` |
| `.env`, `.env.local` | Credenciales de la base de datos y tokens antiguos |
| `backend/.vercel/` | Caché del runtime de Vercel (ignorada por Git) |
| `vercel.json` | Configuración multi-servicio (`services`) ligada al proyecto antiguo |

Cuentas nuevas comprobadas por MCP:

- **Supabase:** organización `danielgarciaN's Org` con dos proyectos **inactivos** ajenos
  (`MiriamWeb`, `portfolio`). No existe proyecto para StatMed → hay que crearlo.
- **Vercel:** el conector necesita que Daniel autorice el equipo `danielgarcians-projects`.

## 4. Datos

- `data/samples/synthetic.json` (4,7 MB) y `frontend/mocks/catalog.json`: datos
  **generados** por `scripts/generate_mock.py` (jugadores, GPS, tests físicos, lesiones
  inventadas). Están versionados en Git y son la única fuente de la app.
- `data/bronze|silver|gold/20261016…/`: salidas de una ejecución con datos sintéticos.
- `supabase/seed.sql`: semilla sintética.
- No había `subjective.zip` en `data/raw/`; se ha copiado desde Descargas (ignorado por Git).
- El esquema de BD (10 tablas: `players`, `sessions`, `player_session_metrics`,
  `wellness`, …) está pensado para GPS por sesión y **no encaja con SoccerMon**
  (dato diario por jugadora, sin GPS, sin tests físicos).

**Riesgo principal:** datos ficticios presentados en una app que parece real. La UI marca
algunos equipos como "Demo", pero no hay un banner global.

## 5. Pipeline y `src/`

- `pipeline/run_pipeline.py` + `src/{ingestion,transformation,features,storage}`: ETL
  genérico JSON → 10 tablas canónicas. Bronze/Silver/Gold existen como concepto, pero
  Silver y Gold son casi idénticos y "Gold" no es una tabla player-day.
- `src/alerts`, `src/cleaning`, `src/evaluation`, `src/models`, `src/monitoring`,
  `src/utils`: **solo README** (vacías).
- Duplicidad de estructura: `pipeline/src/` (paquetes vacíos) y `src/` (código real).
- `notebooks/*`, `models/*`, `database/*`: solo README. `database/` duplica `supabase/`.
- Test que falla: `pipeline/tests/test_pipeline.py` lee un JSON sin `encoding="utf-8"`
  (falla en Windows con cp1252).

## 6. Backend (FastAPI)

- Bien estructurado: `api → services → repositories` con repositorio mock y Postgres,
  token Bearer entre servidores, pool de conexiones, tests.
- Problema: expone tablas crudas genéricas (`/players/{id}/metrics`, `/wellness`, …) y
  **no** el contrato que necesita el producto (plantilla con estado, señales, alertas
  explicadas, timeline, episodios). `MockRepository` forma parte del código de producción.

## 7. Frontend (Next.js 16, React 19, Tailwind 4, Recharts)

- Lo que funciona y se conserva: layout, sidebar con las 4 secciones, selector de equipo,
  componentes de UI y gráficos, estados `loading/error`, tipado generado desde OpenAPI.
- Problemas:
  - **La lógica de señales/alertas está en el navegador** (`lib/attention-engine.ts`,
    `lib/monitoring.ts`, 700 líneas): calcula baselines y z-scores en el frontend, con
    modo "demo". Debe moverse a Python (capa de monitorización) y servirse por API.
  - **Equipos inventados** en `lib/teams.ts`: "Juvenil A", "Primer Equipo", **"Espanyol B"**,
    "Cadete A", con asignación manual de jugadores.
  - Mocks mezclados con código real (`mocks/adapter.ts` importado desde `lib/` y `features/`).
  - El frontend descarga todo el histórico paginado de cada jugadora para calcular en cliente.
  - Lenguaje masculino ("jugador") y ruta extra `/team`.
  - Componentes muy grandes (`longitudinal-sections.tsx`, 821 líneas).

## 8. Referencias al Espanyol

`frontend/lib/teams.ts` ("Espanyol B"), `docs/frontend.md`, `docs/architecture/inspection.md`
y documentación asociada. Se eliminan todas (decisión D1); se mantiene el color `#017CBF`.

## 9. Calidad, dependencias y archivos temporales

- Python 3.14 en `.venv`; `pyproject.toml` declara `py312`. Faltan dependencias de
  ciencia de datos (scikit-learn, pyarrow, matplotlib, jupyter).
- `requirements.lock` + 3 `requirements*.txt` + `pyproject.toml` sin dependencias:
  tres sitios para lo mismo.
- `.artifacts/` (capturas, bundles de la sesión anterior con Codex): ignorado por Git, se
  puede borrar en local.
- `.mypy_cache`, `.pytest_cache`, `.ruff_cache`, `.venv`: correctamente ignorados.
- `backend/Dockerfile` y `.dockerignore`: no se usan en el despliegue.
- Scripts solo en PowerShell (`scripts/*.ps1`); no hay Makefile.

## 10. Contraste con el documento de objetivos

| Objetivo | Estado actual | Acción |
|---|---|---|
| Datos SoccerMon de extremo a extremo | No | Fases 3–7 |
| Gold player-day + features | No | Fases 5–6 |
| Señales/alertas en backend, explicadas | En frontend, modo demo | Fase 7 |
| ML con anti-leakage | No existe | Fase 8 |
| Supabase/Vercel nuevos | Antiguos | Fase 2 y 11 |
| Mocks aislados con banner | Mezclados | Fase 10 |
| Sin Espanyol, "jugadoras", Equipo A/B | No | Fases 1 y 10 |
| Documentación de defensa y entregas | Parcial y obsoleta | Fase 12 |

## 11. Plan de limpieza derivado

1. Sustituir el ETL sintético por el pipeline SoccerMon en `src/` (un solo sitio) y
   eliminar `pipeline/src/`, `database/`, `Dockerfile`, seeds y generadores sintéticos.
2. Nuevo esquema Supabase (migración nueva en proyecto nuevo; la migración antigua se retira).
3. Rehacer el contrato del backend alrededor del producto; mock fuera del backend.
4. Frontend: conservar UI, quitar motor de cálculo en cliente, equipos ficticios y mocks mezclados.
5. Un único `pyproject.toml` con dependencias, Makefile, CI simplificada.
6. Documentación reescrita con datos reales.
