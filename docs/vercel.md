# Integración Vercel

La inspección del conector devuelve cero proyectos y cero equipos, incluso sin
filtro. `npx vercel whoami --format json` devuelve `loggedIn: false`.
No hay `.vercel/project.json` en el checkout. No se ha modificado configuración
remota ni creado un segundo proyecto. Hace falta acceso al proyecto ya vinculado.

Ajustes exactos del proyecto existente, en Settings → Build and Deployment:

| Campo | Valor |
|---|---|
| Git repository | danielgarciaN/StatMed_Injure |
| Production Branch | master |
| Root Directory | frontend |
| Framework Preset | Next.js |
| Node.js | 24.x |
| Install Command | npm ci |
| Build Command | npm run build |
| Output Directory | predeterminado de Next.js |

`frontend/vercel.json` ya fija framework, instalación y build. El Root Directory
es una propiedad del proyecto remoto y no puede fijarse desde ese archivo.
El build no necesita una API activa; las páginas consultan datos en runtime.

Mientras FastAPI sea local, Vercel no podrá alcanzar `localhost:8000`. No configurar
una URL localhost en producción. Sin `API_BASE_URL`, el frontend muestra un estado
explícito de API no configurada/disponible. No contiene una segunda copia de los mocks.

Cuando exista backend HTTPS accesible, configurar `API_BASE_URL` y `API_ACCESS_TOKEN`
como variables de servidor para los entornos correspondientes. No poner credenciales
de BD ni claves Supabase en Vercel frontend. Antes de exponer datos reales, completar
autenticación del staff y autorización del frontend: el Bearer entre servidores no
protege por sí solo la página que visita una persona.

El push a master puede activar la integración Git ya existente aunque no sea visible
desde este conector. Un build local correcto no demuestra un despliegue remoto correcto.
