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
| `.env` / DB_POOL_MAX_SIZE | máximo de conexiones por proceso (1–20; predeterminado 5) |
| `.env` / DB_POOL_TIMEOUT | espera de conexión, en segundos (>0 y <=7; predeterminado 5) |
| `.env` / API_ACCESS_TOKEN | token >=32 caracteres para proteger API postgres |
| `.env` / CORS_ORIGINS | array JSON de orígenes permitidos |
| `.env` / PIPELINE_DATABASE_URL | DSN de escritura para cargas/seeds |
| `.env` / MIGRATION_DATABASE_URL | DSN de propietario solo para migraciones |
| `frontend/.env.local` / API_BASE_URL | origen de FastAPI; solo servidor Next |
| `frontend/.env.local` / API_ACCESS_TOKEN | mismo token de API; solo servidor Next |

En Vercel Services, `BACKEND_INTERNAL_URL` lo inyecta Vercel en frontend; no se
define en archivos `.env` ni manualmente en el proyecto. Tiene prioridad sobre
`API_BASE_URL`. Las llamadas se realizan en Server Components, nunca en middleware.

Este equipo ya usa PostgreSQL: `.env` contiene las URLs de lectura y carga,
y `frontend/.env.local` contiene el token compartido con FastAPI. Una instalación
nueva puede usar mock con `.env.example`, sin claves Supabase.
No usar `NEXT_PUBLIC_` para tokens ni poner una service-role key en el frontend.

`GET /health` comprueba que el proceso responde. `GET /api/v1/status`, protegido
por el mismo Bearer que la API, comprueba acceso a la tabla de jugadores y devuelve
el origen (`mock` o `postgres`). Una base vacía es válida; conexión fallida, permisos
insuficientes o tabla ausente devuelven 503 sin mostrar detalles de conexión.
Vercel Preview y Production rechazan el modo mock local aunque no se haya definido
APP_ENV, para detectar la falta de configuración antes de intentar leer el fixture.

## Conectar el proceso Python con Supabase

La conexión real está verificada contra el proyecto original
`apojrxrchppyssqcpnhj`. Se crearon tres usuarios con contraseñas distintas:

| Usuario | Permisos / destino |
|---|---|
| statmed_api_local | Lectura, DATABASE_URL del .env local |
| statmed_loader_local | Lectura, inserción y actualización, PIPELINE_DATABASE_URL local |
| statmed_api_vercel | Lectura, DATABASE_URL de producción en Vercel |

Todos heredan los grupos RLS correspondientes, sin superuser, BYPASSRLS ni DELETE.
Se comprobó una inserción y actualización con el usuario de carga y se revirtió
la transacción; no quedaron filas de prueba. El entorno local usa DATA_SOURCE=postgres.
No fue necesario restablecer la contraseña del propietario ni cambiar de proyecto.

Las URLs usan SSL y el Transaction pooler obtenido de la API de Supabase.
La API desactiva prepared statements (`prepare_threshold=None`). Para migraciones
que necesitan una sesión, usar Session pooler o conexión directa y guardar la URL
administrativa en MIGRATION_DATABASE_URL; este campo no es necesario para arrancar
la aplicación. [Guía de conexión](https://supabase.com/docs/guides/database/connecting-to-postgres).

`SUPABASE_ACCESS_TOKEN` queda en `.env.local` de la raíz para administración.
No es una contraseña PostgreSQL y no se instala en Vercel. No sobrescribir ese
archivo con `vercel env pull`: contiene configuración local de Supabase.
`API_ACCESS_TOKEN` es otro secreto: protege las llamadas de Next a FastAPI;
los entornos local y producción tienen tokens distintos. No hacen falta claves
`anon`, `service_role` ni de IA. `BACKEND_INTERNAL_URL` lo genera Vercel.

Para comprobar la conexión, consultar `/api/v1/status` con el Bearer local y abrir
la plantilla. Una instalación nueva necesita sus propias credenciales; los archivos
.env de este equipo no se versionan ni se incluyen en el despliegue.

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
