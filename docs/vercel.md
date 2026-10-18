# Vercel Services

Configuración preparada en `vercel.json` en la raíz del repositorio. El propietario confirmó
los nombres, la exposición pública, el binding y el despliegue el 18 de octubre de 2026. Services está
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

Proyecto indicado por el propietario:
[statmed_injure](https://vercel.com/danielgarcianilo9-8113/statmed_injure), equipo
`danielgarcianilo9-8113` (`team_qkZyP9DtIubXCLrgtS93jiwx`).

- Production Branch: `master`.
- Root Directory: raíz del repositorio (`.`; dejar vacío el campo), **no frontend**.
- Node.js: 24.x.
- Quitar overrides globales de framework, instalación, build y output; los servicios
  definen su framework y comandos en `vercel.json`.

Acceso comprobado el 18 de octubre de 2026: el conector devuelve 403, pero la CLI
ya está autenticada y esta carpeta está vinculada al proyecto existente
`prj_9jYMKdUC63VV5JlnRrEg3IpMCD4t`. GitHub apunta al repositorio correcto y a master.
Root Directory es la raíz, el preset es Services y Node.js es 24.x.

Ya existe un despliegue de producción con build READY:
`dpl_Dg9YHafp6iXJCoJtKhs2yTRHDJvd`. La comprobación autorizada mediante `vercel curl`
devuelve 200 en `/team`, pero muestra el error de API; `/api/v1/players` devuelve
500. Los logs confirman que intenta abrir `/var/data/samples/synthetic.json`:
sin variables configuradas arranca en modo mock, cuyo fixture es local.
Ese diagnóstico corresponde al despliegue anterior. Ya se configuraron para Production
DATABASE_URL y API_ACCESS_TOKEN como Secret, y APP_ENV/DATA_SOURCE como Config.
El resultado de la nueva publicación se recoge en [verificación](verification.md).
La CLI creó un acceso de automatización al comprobar el despliegue protegido;
no se desactivó Deployment Protection.

## Variables de ejecución

Las variables de proyecto se comparten entre servicios. No usar `NEXT_PUBLIC_`.

| Variable | Valor / consumidor |
|---|---|
| APP_ENV | production; backend |
| DATA_SOURCE | postgres; backend |
| DATABASE_URL | DSN SSL del usuario de lectura; backend |
| API_ACCESS_TOKEN | secreto de al menos 32 caracteres; frontend y backend |
| CORS_ORIGINS | array JSON, solo si se necesita un cliente de navegador externo |

Guardar `DATABASE_URL` y `API_ACCESS_TOKEN` como variables de tipo **Secret** en
Settings → Environment Variables del proyecto, para el entorno correspondiente.
`APP_ENV` y `DATA_SOURCE` son configuración. Usar un token propio de producción y
no dar acceso a datos de producción a previews. Las variables se aplican a los
nuevos despliegues. [Gestión de variables](https://vercel.com/docs/environment-variables/managing-environment-variables).

No configurar `BACKEND_INTERNAL_URL`: Vercel lo inyecta exclusivamente en el
servicio llamante (`frontend`) mediante el binding. Tiene prioridad sobre
`API_BASE_URL`, que se conserva para desarrollo independiente. No definir
`API_BASE_URL` con localhost en Vercel. El cliente consulta el binding en cada
petición de servidor, conserva su posible prefijo de ruta y no lo utiliza en
build, middleware ni código del navegador. El layout es dinámico; el build de
Next.js no necesita API ni binding.

El backend de producción requiere PostgreSQL; los mocks se reservan al desarrollo
local con el fixture de `data/samples`. No configurar `PIPELINE_DATABASE_URL` ni
`MIGRATION_DATABASE_URL` ni `SUPABASE_ACCESS_TOKEN` en Vercel. La credencial
statmed_api_vercel tiene solo lectura y su conexión SSL ya está comprobada.
El binding no sustituye al Bearer ni a la pendiente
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

En este Windows, CLI 64.5.0 necesitó un launcher temporal `python3` porque solo
existía `python`. Esa adaptación fue local, en `.artifacts`, y no forma parte del
despliegue Linux de Vercel. La evidencia y los límites están en
[verificación](verification.md).

Comprobar `/team`, `/players` y `/api/v1/players` (con Bearer si está configurado),
y que `/health` y `/docs` públicos no exponen FastAPI. Los tests de URL verifican
prioridad del binding, prefijos y ausencia de binding durante build; las pruebas
de navegador comprueban navegación y API desconectada.

## Preparación del agente

Se ha seguido [get-started.md](https://vercel.com/get-started.md): CLI 64.5.0
instalada globalmente y autenticada como `danielgarcianilo9-8113`; plugin Vercel
ya instalado y disponible. No se ha instalado un segundo paquete de skills.

MCP compartido `https://mcp.vercel.com` añadido a la configuración de usuario de
Codex (`C:/Users/danie/.codex/config.toml`); OAuth completado y `codex mcp list`
informa `enabled / OAuth`. La sesión actual aún no carga ese servidor nuevo:
la llamada `resources/list` devuelve `unknown MCP server 'vercel'`. Falta recargar
las herramientas o iniciar otra sesión y comprobar `list_teams` y la búsqueda de
documentación del servidor nuevo. Esto no impide gestionar el proyecto por CLI.

## Referencias

- [Vercel Services](https://vercel.com/docs/services)
- [Configuración por servicio](https://vercel.com/docs/services/config-reference)
- [Bindings](https://vercel.com/docs/services/bindings)
- [FastAPI](https://vercel.com/docs/frameworks/backend/fastapi)
