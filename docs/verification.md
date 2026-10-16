# Verificación de entrega — 16 octubre 2026

Historia verificada: el staff abre la plantilla, entra en un jugador y consulta
métricas, wellness, disponibilidad y alertas recibidas desde FastAPI.

| Frontera | Evidencia |
|---|---|
| Backend arrancado | Uvicorn local; `/health` 200 con status ok y `/docs` 200 |
| API y contrato | 15 pruebas pytest: paginación, históricos, nulos, 404/422, token, configuración y pipeline |
| Python | Ruff y mypy pasan; pipeline crea tres capas y manifiesto success |
| Frontend | ESLint y TypeScript sin errores; build Next.js correcto para todas las rutas |
| Navegador → Next → FastAPI → fixture → UI | 2 pruebas Playwright con Edge pasan, sin errores pageerror |
| Responsive / errores | 390px sin overflow de documento; jugador desconocido muestra no encontrado |
| Esquema Supabase | 10 tablas, RLS en todas; sin SELECT para anon/authenticated |
| Seed Supabase | 12 jugadores, 14 sesiones, 168 métricas/wellness/disponibilidades, 4 alertas |
| SQL del adaptador | 16 consultas reales capturadas del repositorio ejecutadas en Supabase vía MCP |
| Constraints | Altura negativa rechazada; FK de jugador inexistente rechazada; transacción revertida |
| Roles | reader SELECT sí/INSERT no; writer INSERT sí/DELETE no |
| Supabase advisors | Seguridad: sin avisos. Rendimiento: 15 índices aún sin uso (informativo) |
| npm producción | `npm audit --omit=dev`: 0 vulnerabilidades |

## Límites explícitos

- **No se ha probado la conexión psycopg del proceso local con Supabase**: no hay
  DATABASE_URL/contraseña accesible. SQL vía MCP no sustituye esa prueba.
- No se pudo hacer `SET ROLE statmed_reader` desde MCP (permission denied). Se
  comprobaron grants y políticas en catálogo; falta prueba con login del rol real.
- Vercel no devuelve proyectos/equipos y su CLI no está autenticada. No se ha
  verificado despliegue remoto, Root Directory ni variables remotas.
- Docker no está instalado; el Dockerfile está preparado pero sin build ejecutado.
- CI está configurado en GitHub; su estado remoto se registra aparte tras el push.
- El error de API desconectada está implementado; la prueba de navegador principal
  se ejecutó contra API activa y fixture, no contra datos reales.
- Ninguna prueba valida hipótesis clínicas, umbrales, predicción ni backtesting.

## Dependencias y avisos conocidos

- TypeScript 5.9.3 fijado: el generador openapi-typescript declara peer dependency ^5.x.
- ESLint 9.39.5 fijado por compatibilidad de los plugins de Next. ESLint 10 provoca
  conflictos de peer dependencies en import/react/jsx-a11y. Revisar actualización conjunta.
- `npm audit` completo informa 5 entradas high en una misma cadena de desarrollo:
  eslint-config-next → plugin-next → fast-glob → micromatch → braces. No forma parte
  de las dependencias de producción. npm propone downgrade mayor del preset, que
  rompe la configuración actual; no se ha aplicado automáticamente.
  [Aviso de braces](https://github.com/advisories/GHSA-vfj7-8cjw-p6xm).
- Starlette emite un aviso de deprecación del adaptador httpx de TestClient; las
  pruebas pasan. No afecta al servidor HTTP de la aplicación.
- [Explicación del advisor unused_index](https://supabase.com/docs/guides/database/database-linter?lint=0005_unused_index).
  Se mantienen los índices de claves foráneas y consultas futuras; no hay carga
  de trabajo representativa que justifique eliminarlos todavía.
