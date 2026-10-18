# Desarrollo Windows

La raíz es la carpeta que contiene este README y `frontend/`, **no** el repositorio
antiguo de la carpeta exterior. El entorno local ya está instalado.

```powershell
cd C:\Users\danie\OneDrive\Escritorio\Proyectos\StatMed_Injure\StatMed_Injure
# Para instalaciones futuras, sin activar manualmente el virtualenv:
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
```

Dos terminales:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 backend
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 frontend
```

Equivalentes:

```powershell
.\.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --reload
cd frontend
npm run dev
```

Frontend: http://localhost:3000. API: http://127.0.0.1:8000.
Para arrancar ambos bajo el mismo dominio y probar los bindings, usar
`npx vercel dev -L` desde la raíz; ver [Vercel Services](vercel.md).
Swagger: http://127.0.0.1:8000/docs. Health: `/health` devuelve `{"status":"ok"}`.
Health comprueba el proceso; no garantiza conectividad a la base. Consultar players
para comprobar el origen. En fallo PostgreSQL devuelve 503 sin sustituir datos por mock.

## Variables

| Archivo / variable | Uso |
|---|---|
| `.env` / DATA_SOURCE | mock (predeterminado) o postgres |
| `.env` / APP_ENV | development, test o production; production rechaza mock |
| `.env` / DATABASE_URL | DSN PostgreSQL de lectura para API; obligatorio con postgres |
| `.env` / API_ACCESS_TOKEN | token >=32 caracteres para proteger API postgres |
| `.env` / CORS_ORIGINS | array JSON de orígenes permitidos |
| `.env` / PIPELINE_DATABASE_URL | DSN de escritura para cargas/seeds |
| `.env` / MIGRATION_DATABASE_URL | DSN de propietario solo para migraciones |
| `frontend/.env.local` / API_BASE_URL | origen de FastAPI; solo servidor Next |
| `frontend/.env.local` / API_ACCESS_TOKEN | mismo token de API; solo servidor Next |

En Vercel Services, `BACKEND_INTERNAL_URL` lo inyecta Vercel en frontend; no se
define en archivos `.env` ni manualmente en el proyecto. Tiene prioridad sobre
`API_BASE_URL`. Las llamadas se realizan en Server Components, nunca en middleware.

Los archivos locales `.env` y `frontend/.env.local` están creados en modo mock.
No hace falta ninguna clave Supabase para probar la aplicación local.
No usar `NEXT_PUBLIC_` para tokens ni poner una service-role key en el frontend.

## Conectar el proceso Python con Supabase

El MCP permitió crear esquema y seeds, pero no expone la contraseña PostgreSQL.
La CLI Supabase tampoco tiene sesión local. Por eso no se declara verificada aún
la conexión **psycopg local → Supabase**. Falta proporcionar una credencial de conexión.

1. Obtener del panel Connect del proyecto `apojrxrchppyssqcpnhj` la URL PostgreSQL
   exacta. Preferir el Session Pooler si no hay IPv6. Usar SSL (`sslmode=require`).
2. Crear un login de lectura con pertenencia a `statmed_reader` y otro de carga con
   pertenencia a `statmed_writer`, sin superuser ni BYPASSRLS. Guardar sus URLs en
   DATABASE_URL y PIPELINE_DATABASE_URL. El owner solo en MIGRATION_DATABASE_URL.
   Los dos roles de grupo ya existen como NOLOGIN y tienen políticas RLS explícitas.
3. Generar un token de servidor >=32 caracteres, guardarlo en ambos archivos de
   entorno y establecer DATA_SOURCE=postgres. Reiniciar API y Next.
4. Probar `/api/v1/players` con Authorization Bearer y revisar la plantilla.

Para reproducir migraciones en otro **proyecto Supabase** vacío:

```powershell
.\.venv\Scripts\python scripts/migrate.py
.\.venv\Scripts\python -m scripts.seed_demo
```

`migrate.py` utiliza `supabase_migrations.schema_migrations`, una transacción y un
advisory lock; omite versiones ya aplicadas. La versión local coincide con la del
MCP. Nuevas migraciones se crean con `npx supabase migration new nombre` y se
mueven a `database/migrations/`, que es la ubicación canónica de este repositorio.
No ejecutar `supabase db push` contra una carpeta supabase/migrations vacía.
La migración inicial requiere roles del servicio Supabase (`anon`, `authenticated`)
y permisos para crear roles; no es un bootstrap genérico de PostgreSQL sin Supabase.

## Calidad y contrato

```powershell
powershell -ExecutionPolicy Bypass -File scripts/check.ps1
# Solo pruebas de navegador, usando el último build:
.\.venv\Scripts\python scripts/smoke.py
```

`check.ps1` incluye las pruebas de navegador. `smoke.py` arranca FastAPI y Next en
puertos libres con fixtures y token efímero, prueba navegación y desconexión de la API,
y detiene únicamente sus propios procesos, incluso ante un error. No altera `.env`
ni utiliza las credenciales PostgreSQL. Los logs quedan ignorados en `.artifacts/`.
En Windows usa Edge instalado; en Linux/CI, Chromium de Playwright
(`npx playwright install --with-deps chromium` desde frontend). Para depurar contra
servidores arrancados manualmente puede usarse `npx playwright test monitoring.spec.ts`.

Para regenerar tipos después de cambiar DTO:

```powershell
.\.venv\Scripts\python scripts/export_openapi.py
cd frontend
npm run types:api
```

Python 3.14 y Node 24 son las versiones verificadas. `requirements.lock` fija todas
las dependencias Python; `package-lock.json` fija npm. TypeScript 5.9 es compatible
con openapi-typescript. ESLint 9 se mantiene por los peer dependencies de los plugins
de Next; actualizar conjuntamente cuando estos soporten ESLint 10.
