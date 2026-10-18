# Vercel Services

Configuración preparada en `vercel.json` en la raíz del repositorio. Pendiente de
confirmar nombres, exposición pública y binding antes de desplegar. Services está
en Beta. La configuración anterior de `frontend/vercel.json` se ha consolidado aquí.

| Servicio | Raíz / entrada | Acceso público | Llamadas salientes |
|---|---|---|---|
| backend | backend / app.main:app (FastAPI) | /api/v1/* | PostgreSQL mediante DATABASE_URL |
| frontend | frontend (Next.js) | resto de rutas, incluido / | backend mediante BACKEND_INTERNAL_URL |

El rewrite selecciona el servicio y conserva la ruta completa: FastAPI ya declara
`/api/v1`. El catch-all va al final. `/health`, `/docs`, `/redoc` y `/openapi.json`
del backend no tienen rewrite público; desde el dominio público esas rutas las
resuelve Next.js (actualmente 404). La API versionada mantiene su Bearer.

No hay aplicación HTTP en la raíz. `pipeline/` es un CLI batch que escribe archivos
Bronze/Silver/Gold y carga PostgreSQL directamente; sigue ejecutándose fuera de
Vercel. No llama a FastAPI y no necesita un binding. Supabase es un servicio externo,
no una entrada de `services`.

## Proyecto existente

En Settings → Build and Deployment del proyecto conectado a
`danielgarciaN/StatMed_Injure`:

- Production Branch: `master`.
- Root Directory: raíz del repositorio (`.`; dejar vacío el campo), **no frontend**.
- Node.js: 24.x.
- Quitar overrides globales de framework, instalación, build y output; los servicios
  definen su framework y comandos en `vercel.json`.

No se ha cambiado configuración remota ni creado otro proyecto. La conexión
disponible no lista el proyecto existente y la CLI no tiene sesión. Un push a
master podría activar la integración Git; confirmar la configuración antes de publicarla.

## Variables de ejecución

Las variables de proyecto se comparten entre servicios. No usar `NEXT_PUBLIC_`.

| Variable | Valor / consumidor |
|---|---|
| APP_ENV | production; backend |
| DATA_SOURCE | postgres; backend |
| DATABASE_URL | DSN SSL del usuario de lectura; backend |
| API_ACCESS_TOKEN | secreto de al menos 32 caracteres; frontend y backend |
| CORS_ORIGINS | array JSON, solo si se necesita un cliente de navegador externo |

No configurar `BACKEND_INTERNAL_URL`: Vercel lo inyecta exclusivamente en el
servicio llamante (`frontend`) mediante el binding. Tiene prioridad sobre
`API_BASE_URL`, que se conserva para desarrollo independiente. No definir
`API_BASE_URL` con localhost en Vercel. El cliente consulta el binding en cada
petición de servidor, conserva su posible prefijo de ruta y no lo utiliza en
build, middleware ni código del navegador. El layout es dinámico; el build de
Next.js no necesita API ni binding.

El backend de producción requiere PostgreSQL; los mocks se reservan al desarrollo
local con el fixture de `data/samples`. No configurar `PIPELINE_DATABASE_URL` ni
`MIGRATION_DATABASE_URL` en Vercel. Falta una credencial PostgreSQL de ejecución
para probar la conexión remota. El binding no sustituye al Bearer ni a la pendiente
autenticación del staff: el token entre servidores no autentica a quien abre la web.

## Desarrollo conjunto

Desde la raíz, con dependencias Python y npm instaladas:

```powershell
npx vercel dev -L --listen 127.0.0.1:3000
```

`-L` usa configuración local sin vincular ni desplegar un proyecto; no descarga
variables remotas. `vercel dev` arranca ambos servicios, aplica los rewrites e
inyecta el binding. Para usar un proyecto vinculado y sus variables, omitir `-L`.
Las instrucciones de [desarrollo independiente](setup.md) siguen disponibles.

Comprobar `/team`, `/players` y `/api/v1/players` (con Bearer si está configurado),
y que `/health` y `/docs` públicos no exponen FastAPI. Los tests de URL verifican
prioridad del binding, prefijos y ausencia de binding durante build; las pruebas
de navegador comprueban navegación y API desconectada.

## Referencias

- [Vercel Services](https://vercel.com/docs/services)
- [Configuración por servicio](https://vercel.com/docs/services/config-reference)
- [Bindings](https://vercel.com/docs/services/bindings)
- [FastAPI](https://vercel.com/docs/frameworks/backend/fastapi)
