# Despliegue e infraestructura

Todo lo anterior a noviembre de 2026 (proyectos de Supabase/Vercel de otra cuenta) está
**obsoleto y desvinculado** del código. Esta es la infraestructura vigente.

## Recursos

| Servicio | Recurso | Notas |
|---|---|---|
| GitHub | `danielgarciaN/StatMed_Injure` | Rama principal `master`; trabajo en `feat/soccermon-pipeline` |
| Supabase | Proyecto `statmed-injury` (ref `hijmenmtjeedwhvwluty`, región `eu-west-3`, plan gratuito) | Postgres 17, RLS en todas las tablas |
| Vercel | Equipo `danielgarcians-projects` | Un proyecto con dos servicios (frontend + backend) |

## Supabase

- Esquema: [`supabase/migrations/20261116130000_initial_soccermon_schema.sql`](../../supabase/migrations/20261116130000_initial_soccermon_schema.sql).
- Roles (creados en la migración sin contraseña; la contraseña se asigna fuera de Git con
  `alter role ... login password '...'`):
  - `statmed_api`: solo lectura. Lo usa FastAPI (`DATABASE_URL`, pooler puerto 6543).
  - `statmed_pipeline`: lectura/escritura. Lo usa la carga (`PIPELINE_DATABASE_URL`, puerto 5432).
- `anon` y `authenticated` no tienen permisos: la API REST pública de Supabase no expone nada.
- Avisos de Supabase (`get_advisors`): seguridad **sin avisos**; rendimiento solo avisos
  informativos de índices aún no usados.
- Carga: `python -m pipeline.run --load`. Es **idempotente**: en una transacción vacía las
  tablas y las recarga (~20 s). Si falla, no cambia nada. `pipeline_runs` guarda el historial.
- Se usa `INSERT` por lotes porque Postgres no permite `COPY` con RLS para roles sin privilegios.

## Backend en Vercel

Decisión: **un único proyecto de Vercel con dos servicios** (`vercel.json` → `services`):
el frontend Next.js y el backend FastAPI como función Python. Motivos: un solo dominio (sin
CORS entre dominios), un solo despliegue por `push` y la URL interna del backend se inyecta
sola en el frontend (`BACKEND_INTERNAL_URL`). Alternativa descartada: dos proyectos
separados (más variables que mantener sincronizadas) o un servidor aparte (coste y operación).
Región de las funciones: `cdg1` (París), junto a la base de datos.

## Variables de entorno

| Variable | Dónde | Para qué |
|---|---|---|
| `DATABASE_URL` | Backend (Vercel, `.env`) | Conexión de solo lectura (rol `statmed_api`) |
| `API_ACCESS_TOKEN` | Backend y frontend (servidor) | Token compartido, ≥ 32 caracteres |
| `APP_ENV` | Backend | `production` exige token |
| `CORS_ORIGINS` | Backend | Lista JSON de orígenes permitidos |
| `PIPELINE_DATABASE_URL` | Solo en local (`.env`) | Escritura (rol `statmed_pipeline`) |
| `API_BASE_URL` | Frontend en local | URL del backend (`http://127.0.0.1:8000`) |
| `NEXT_PUBLIC_USE_MOCKS` | Frontend | `true` = modo demostración con banner |

Nunca hay secretos en el repo: solo [`.env.example`](../../.env.example) y
[`frontend/.env.example`](../../frontend/.env.example).

## Ejecución local (siempre disponible)

```bash
# 1) Datos (elige una)
python -m pipeline.run --sample        # muestra versionada, sin descargar nada
python -m pipeline.run                 # dataset completo (data/raw/subjective.zip)

# 2) Backend  (DATA_SOURCE=files lee data/ sin necesidad de Supabase)
DATA_SOURCE=files python -m uvicorn app.main:app --app-dir backend --port 8000
#   PowerShell:  $env:DATA_SOURCE="files"; python -m uvicorn app.main:app --app-dir backend --port 8000

# 3) Frontend
cd frontend && npm ci && npm run dev   # http://localhost:3000
```

## Comprobación del despliegue

1. `GET /health` → `{"status":"ok"}` (público).
2. `GET /api/v1/teams` con `Authorization: Bearer <token>` → Equipo A y Equipo B.
3. Abrir `/dashboard` y comprobar que aparecen las jugadoras del Equipo A.

## CI

[`.github/workflows/ci.yml`](../../.github/workflows/ci.yml): `ruff` + `pytest` (los tests
ejecutan el pipeline completo sobre la muestra, sin secretos) y `eslint` + `tsc` + tests +
`next build` del frontend.
