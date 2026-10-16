# Inspección inicial (16 de octubre de 2026)

- Raíz real: `StatMed_Injure/StatMed_Injure`. La carpeta exterior contiene un Git de
  `tofu-awards` con eliminaciones staged previas: no se toca ni se incluye en commits.
- GitHub: `danielgarciaN/StatMed_Injure`, privado, rama `master`, commit inicial
  `4fb7180`, únicamente LICENSE. `git fetch` confirma sincronización.
- Sin AGENTS.md, código, variables de entorno de aplicación ni configuración local
  de Vercel/Supabase en el repositorio inicial.
- Supabase: único proyecto accesible `apojrxrchppyssqcpnhj`, eu-west-1,
  PostgreSQL 17.11, ACTIVE_HEALTHY. Schema public vacío, sin migraciones.
  Los schemas internos auth/storage/realtime/etc. se conservan.
- Vercel: consultas de proyectos (con y sin filtro) y equipos devuelven listas
  vacías. La conexión declarada por el autor no es visible desde este conector.
  No se crea otro proyecto ni se reemplaza la integración existente.
- Entorno disponible: Windows, Node 24, npm 11, Python 3.14, Git.

Las credenciales de los conectores MCP no equivalen a credenciales de ejecución
para FastAPI. Se verificará por separado el acceso PostgreSQL desde el proceso local.
