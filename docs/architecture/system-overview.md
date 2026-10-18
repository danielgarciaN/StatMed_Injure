# Arquitectura técnica

StatMed centraliza observaciones longitudinales y registros de revisión para el staff.
El contrato entre producto y datos es FastAPI. No se predicen lesiones, no se asignan
umbrales clínicos y no se entrenan modelos en esta fase.

```mermaid
flowchart TD
  Sources[Club / ciencia abierta / fixtures sintéticos] --> Extract[Extractores Python]
  Extract --> Bronze[Bronze: originales inmutables]
  Bronze --> Transform[Tipado, limpieza, normalización y validación]
  Transform --> Silver[Silver: contrato canónico]
  Silver --> Features[Features versionadas: extensión futura]
  Features --> Gold[Gold: información de producto y análisis]
  Gold --> Load[Carga transaccional e idempotente]
  Load --> DB[(Supabase PostgreSQL)]
  DB --> API[FastAPI /api/v1]
  Mock[Fixture de desarrollo] --> API
  API --> Next[Next.js Server Components]
  Next --> Staff[Staff]
```

```mermaid
flowchart LR
  Request[HTTP + Bearer] --> Router[Router: UUID, filtros, paginación]
  Router --> Service[Servicio: casos de uso / DTO de plantilla]
  Service --> Contract[Protocolo Repository]
  Contract --> Mock[MockRepository]
  Contract --> PG[PostgresRepository]
  PG --> Pool[Pool psycopg]
  Pool --> DB[(PostgreSQL)]
  Mock --> Fixture[JSON sintético]
  Service --> DTO[Pydantic / OpenAPI]
  DTO --> TS[Tipos TypeScript generados]
```

## Decisiones

- Monorepo sencillo, sin microservicios adicionales, colas, orquestadores ni ORM.
- Next.js App Router + TypeScript estricto + Tailwind. Recharts instalado para la
  fase Figma. Los componentes reciben DTO; no conocen columnas de la base.
- FastAPI síncrono para consultas psycopg, ejecutadas fuera del event loop por FastAPI.
  Pool de hasta 5 conexiones por proceso, límites de conexión y de consulta.
- Migraciones SQL son la única autoridad del esquema; Pydantic describe la API.
  Evitamos duplicar el esquema en modelos ORM sin necesidad actual.
- Los tipos de frontend se generan desde OpenAPI. CI detecta divergencias.
- `DATA_SOURCE=mock|postgres` selecciona el repositorio. Un nuevo dataset se mapea
  en el pipeline; el frontend y los endpoints conservan su contrato.
- `source_id` referencia el origen de cada registro. IDs internos UUID; códigos
  externos únicos por origen. `data_sources.kind` identifica datos sintéticos.
- Nulos significan ausencia, nunca cero. Las escalas wellness se registran sin
  suponer equivalencias. Distancias en metros; velocidad en m/s; duración en minutos;
  sRPE en unidades arbitrarias con la escala RPE documentada por el conector.
- No se deducen estados de lesión, alertas ni prioridad a partir de métricas.

## Plantilla y semántica temporal

`team/overview` devuelve los jugadores activos, su observación más reciente hasta
`as_of`, fechas explícitas de disponibilidad, carga y wellness, número de alertas
pendientes y mayor nivel ya almacenado. La carga es el `session_rpe` de la última
sesión, no una carga diaria acumulada. El criterio de empate es UUID, pues todavía
no hay hora de sesión. `workload_change` permanece null. `review_priority` es el
menor número manual almacenado entre alertas pendientes, o null; no se calcula
desde una escala de riesgo. Prioridades menores se interpretarían como revisión anterior.

`as_of` filtra fechas de observaciones; **no es un backtesting del estado de alertas**:
el estado es el vigente, sin historial de transiciones todavía. Antes de backtesting
se debe versionar el historial de revisiones y la disponibilidad temporal del dato.
`derived_metrics` ya conserva ventanas, `available_at`, parámetros y versión.
El split temporal, imputación aprendida, scaling y ajuste de modelos pertenecen al
futuro pipeline ML, fuera de Gold y ajustados solo con el conjunto de entrenamiento.

## Seguridad y despliegue

- RLS activo en diez tablas. Sin permisos para `anon`, `authenticated` ni PUBLIC.
- `statmed_reader` solo SELECT; `statmed_writer` SELECT/INSERT/UPDATE. Ambos NOLOGIN;
  los usuarios de conexión se provisionan aparte. No hay permisos DELETE ni BYPASSRLS.
- API con Bearer obligatorio para PostgreSQL. Comparación constante, token solo
  en servidor. No es todavía autenticación individual del staff ni autorización por club.
- Next.js consulta la API en servidor, sin credenciales de BD y con `cache: no-store`.
- **No conectar datos reales a una web accesible públicamente sin añadir identidad,
  autorización por equipo/club, auditoría y control de acceso al frontend.** El token
  entre servidores no autentica al visitante de Next.js.
- Backend local en loopback. Dockerfile preparado (no ejecutado: Docker no instalado).
- Configuración Vercel Services preparada para Next.js y FastAPI en un proyecto:
  `/api/v1/*` → backend, resto → frontend. Next.js llama a FastAPI mediante el
  binding de servidor `BACKEND_INTERNAL_URL`. Pendiente de confirmar y desplegar.
  El pipeline batch permanece fuera de Vercel. [Detalles](../vercel.md).
- El proyecto Supabase está creado y el schema/fixture aplicado. La conexión real
  del proceso Python requiere una URL PostgreSQL que el MCP no proporciona.

## Referencias técnicas contrastadas

- [RLS y grants de Supabase](https://supabase.com/docs/guides/database/postgres/row-level-security)
- [Conexiones PostgreSQL / pooler](https://supabase.com/docs/guides/database/connecting-to-postgres)
- [Next.js App Router](https://nextjs.org/docs/app/getting-started/installation)
- [Configuración Vercel](https://vercel.com/docs/projects/project-configuration)
