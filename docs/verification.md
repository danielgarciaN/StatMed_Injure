# Verificación de entrega — 16 octubre 2026

Seguimiento: 18 octubre 2026. Se ha automatizado el ciclo de pruebas de navegador
con servidores propios, puertos libres y limpieza de procesos al terminar.

## Frontend funcional — 18 octubre

Se reemplazan las vistas básicas por Dashboard, Plantilla, Perfil, Alertas y
Análisis; /team conserva la plantilla y / redirige a /dashboard. Se inspeccionó la
referencia Figma en Edge y se adaptó a la arquitectura existente. Detalle de diseño,
datos y cálculo en [frontend](frontend.md).

Verificación local: lint, TypeScript y build pasan; las ocho rutas se construyen.
23 tests Python y 10 tests Node (bindings y cálculos) pasan. Las seis pruebas de
navegador de navegación, filtros, alertas, análisis, responsive y 404 pasan,
además de una séptima con API desconectada. Se repitieron las siete pruebas con
el backend usando la conexión real PostgreSQL a Supabase: resultado correcto,
sin escrituras en la base. Capturas de 1440/1366/1024 px revisadas; sin overflow
de documento, también a 390px. La tabla permite scroll horizontal dentro de su
contenedor cuando no caben las columnas. Sin errores JavaScript en los recorridos.

Los tests de cálculos comprueban agregación de varias sesiones diarias, ausencia
distinta de cero, ventanas completas, exclusión de valores futuros del baseline,
separación de escalas, atención derivada solo de alertas y edad por fecha de cumpleaños.
Esta verificación corresponde al nuevo código local; el despliegue remoto
descrito a continuación corresponde a la versión anterior del frontend.

## Conexión y despliegue verificados — 18 octubre

- Supabase original `apojrxrchppyssqcpnhj`: tres usuarios con conexión SSL real,
  lectura para API local/Vercel y escritura limitada para la carga. Sin cambios de proyecto.
- `scripts/check.ps1` completo pasa: 23 tests Python, 3 tests de bindings,
  lint, tipos, build y 3 pruebas de navegador con fixtures.
- Producción: `dpl_EyxR71GrGDPTxHg5rWMhRJsPUH1B`, READY, build de 42 segundos.
  [Web](https://statmedinjure-danielgarcianilo9-8113.vercel.app/team).
- Peticiones remotas autenticadas con `vercel curl`: `/api/v1/status` devuelve
  200 con `data_source=postgres`; `/api/v1/players` devuelve los 12 jugadores.
  Sin Bearer devuelve 401. `/team` devuelve 200 con P001–P012 renderizados por Next
  mediante el binding. `/health` y `/docs` públicos devuelven 404.
- Logs del nuevo despliegue: cero registros de error en la ventana comprobada
  de diez minutos. Esta revisión puntual no equivale a monitorización continua.
- Deployment Protection sigue activo. Solo hay datos sintéticos; falta autenticación
  de staff para usar datos reales. Las pruebas remotas son HTTP; Playwright se ejecutó localmente.

Vercel Services, verificación local del 18 octubre: CLI 64.5.0 detecta los dos
servicios. Mediante `vercel dev -L`, `/api/v1/players` devuelve 401 sin token y 200
con token; `/health`, `/docs` y `/api/not-a-backend-route` públicos devuelven 404.
`/team` devuelve 200 con P001–P012 renderizados mediante el binding inyectado por
Vercel, sin servidor en localhost:8000. En Windows se usó un launcher temporal
`python3` para el ejecutable Python disponible. Un primer arranque de Next falló;
tras reiniciar la CLI pasaron estas comprobaciones HTTP. No es un despliegue remoto.

También pasan 3 tests de resolución de URL del binding, además de los 15 tests
Python, lint, tipos, build y las 3 pruebas de navegador contra servidores propios.

Ampliación del backend: 23 tests Python pasan. El nuevo `/api/v1/status` verifica
el acceso a datos con autenticación, acepta un dataset vacío y responde 503 ante
falta de conexión, permisos o tablas. Una prueba usa un pool psycopg real contra
un puerto local sin servidor y confirma que `/health` sigue respondiendo 200.
La configuración rechaza mocks en Vercel Preview/Production y valida los límites
del pool. La conexión efectiva con Supabase está verificada con psycopg y FastAPI.

Historia verificada: el staff abre la plantilla, entra en un jugador y consulta
métricas, wellness, disponibilidad y alertas recibidas desde FastAPI.

| Frontera | Evidencia |
|---|---|
| Backend arrancado | Uvicorn local; `/health` 200 con status ok y `/docs` 200 |
| API y contrato | 23 pruebas pytest: paginación, históricos, nulos, 404/422, token, configuración y pipeline |
| Python | Ruff y mypy pasan; pipeline crea tres capas y manifiesto success |
| Frontend | ESLint y TypeScript sin errores; build Next.js correcto para todas las rutas |
| Navegador → Next → FastAPI → fixture → UI | 2 pruebas Playwright con Edge pasan, sin errores pageerror |
| API desconectada | Tercera prueba de navegador: muestra el error y no presenta datos mock como respuesta alternativa |
| Responsive / errores | 390px sin overflow de documento; jugador desconocido muestra no encontrado |
| Esquema Supabase | 10 tablas, RLS en todas; sin SELECT para anon/authenticated |
| Seed Supabase | 12 jugadores, 14 sesiones, 168 métricas/wellness/disponibilidades, 4 alertas |
| SQL del adaptador | 16 consultas reales capturadas del repositorio ejecutadas en Supabase vía MCP |
| Constraints | Altura negativa rechazada; FK de jugador inexistente rechazada; transacción revertida |
| Roles | reader SELECT sí/INSERT no; writer INSERT sí/DELETE no |
| Supabase advisors | Seguridad: sin avisos. Rendimiento: 15 índices aún sin uso (informativo) |
| npm producción | `npm audit --omit=dev`: 0 vulnerabilidades |

## Límites explícitos

- Conexión SSL real verificada con los tres usuarios de ejecución. FastAPI devuelve
  200 en status, jugadores, plantilla, alertas y los cinco históricos; autenticación
  ausente devuelve 401, paginación funciona y un jugador inexistente devuelve 404.
  El escritor inserta y actualiza en una transacción revertida; DELETE está denegado.
  UPDATE está denegado al lector. No se modificaron las muestras existentes.
- Vercel: conector sin permiso (403), pero CLI autenticada y carpeta vinculada al
  proyecto `statmed_injure`. Raíz, preset Services y enlace GitHub/master correctos.
  Despliegue anterior `dpl_Dg9YHafp6iXJCoJtKhs2yTRHDJvd` READY, entonces sin variables.
  Peticiones autorizadas: `/team` 200 con error de API y `/api/v1/players` 500.
  Logs anteriores: FileNotFoundError del fixture local en modo mock. Ahora están
  configuradas las cuatro variables de Production y el usuario confirmó el despliegue.
  El flujo remoto del nuevo despliegue sí se comprobó, como se recoge arriba.
- Docker no está instalado; el Dockerfile está preparado pero sin build ejecutado.
- La primera [ejecución de CI](https://github.com/danielgarciaN/StatMed_Injure/actions/runs/38953532512)
  terminó correctamente en Python y frontend. El workflow ahora también ejecuta
  las pruebas de navegador con Chromium en Linux.
- Las pruebas de navegador utilizan exclusivamente fixtures, no datos reales.
- Ninguna prueba valida hipótesis clínicas, umbrales, predicción ni backtesting.

## Publicación en GitHub

Los seis bloques iniciales se publicaron mediante el conector GitHub porque Git
Credential Manager no tenía autenticación disponible para push por terminal.
Se verificó la igualdad de cada árbol de archivos y se sincronizaron los objetos
de commit locales con los remotos. La rama continúa siendo master, sin alterar
el repositorio de la carpeta exterior. La CLI Git puede requerir autenticación
para futuros pushes manuales; esto es independiente del acceso mediante conector.

Las pruebas de CI siguen la [configuración oficial de Playwright](https://playwright.dev/docs/ci).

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
