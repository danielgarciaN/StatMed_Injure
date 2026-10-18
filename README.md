# StatMed Injure

Base técnica de un TFM de Data Science / IA para monitorización preventiva de
futbolistas. Centraliza datos longitudinales, facilita comparar al jugador con
su propio histórico y prepara la revisión priorizada del staff de rendimiento,
preparación física y fisioterapia.

**No predice lesiones ni establece umbrales médicos.** Las alertas son registros
para revisión; no se han implementado reglas clínicas, modelos ML ni resultados de estudio.
La interfaz actual es mínima; el diseño definitivo espera los archivos de Figma.

## Arranque rápido en Windows

Trabajar en `StatMed_Injure/StatMed_Injure`, la carpeta con este README.
Las dependencias y archivos de entorno locales ya están instalados/configurados.

```powershell
# En una terminal desde la raíz:
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 backend
# En otra terminal desde la misma raíz:
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 frontend
```

- Interfaz: http://localhost:3000
- API: http://127.0.0.1:8000
- Swagger: http://127.0.0.1:8000/docs
- Para otro equipo: `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`.

[Guía de instalación, variables y PostgreSQL](docs/setup.md).

## Arquitectura y stack

Fuentes → pipeline Python/pandas → Bronze → Silver → Gold → Supabase PostgreSQL
→ FastAPI/Pydantic → Next.js/TypeScript/Tailwind → staff.

La API es el contrato estable. El repositorio mock y el PostgreSQL implementan la
misma interfaz. Un nuevo origen se normaliza en el pipeline sin rehacer frontend ni
backend. Recharts queda instalado para las próximas visualizaciones.

```text
frontend/          Next.js App Router, componentes, features, servicios y tipos
backend/           FastAPI: api → services → repositories → psycopg
pipeline/          extract → transform → features → load; independiente de FastAPI
database/          migraciones SQL, documentación de esquema y seeds
data/              Bronze/Silver/Gold ignorados; única muestra sintética permitida
docs/              arquitectura, configuración, verificación y despliegue
scripts/           instalación, arranque, calidad, contrato, migraciones y seed
.github/workflows/ lint, tipos, tests y build
```

[Diagramas y decisiones](docs/architecture/system-overview.md) ·
[Modelo entidad-relación](database/schema/README.md) · [Pipeline](pipeline/README.md).

## API inicial

| Método | Ruta |
|---|---|
| GET | `/` |
| GET | `/health` |
| GET | `/api/v1/players` |
| GET | `/api/v1/players/{player_id}` |
| GET | `/api/v1/players/{player_id}/metrics` |
| GET | `/api/v1/players/{player_id}/wellness` |
| GET | `/api/v1/players/{player_id}/availability` |
| GET | `/api/v1/players/{player_id}/injuries` |
| GET | `/api/v1/players/{player_id}/alerts` |
| GET | `/api/v1/alerts` |
| GET | `/api/v1/team/overview` |

UUID internos en las rutas; códigos P001–P012 en external_id/display_name.
Colecciones: `limit` (1–500, predeterminado 100) y `offset`. Históricos:
`date_from`/`date_to` inclusivos. Alertas: `status`. Plantilla: `as_of`.
Errores 404 para jugador inexistente, 422 para filtros inválidos y 503 si falla el origen.
No hay endpoints de escritura ni revisión de alertas en esta fase.

## Supabase y datos

Proyecto existente: `apojrxrchppyssqcpnhj` (eu-west-1). Migración aplicada y
verificada. Tablas: `data_sources`, `players`, `sessions`, `player_session_metrics`,
`wellness`, `availability`, `injuries`, `physical_tests`, `alerts`, `derived_metrics`.
Todas con RLS; el navegador no tiene acceso directo. Roles de lectura/escritura
separados; secretos únicamente en los procesos de servidor.

Fixture: 12 jugadores anónimos, 14 sesiones, 168 observaciones por cada una de las
tablas métricas/wellness/disponibilidad, 4 alertas y 1 fuente synthetic.
**No es dato del estudio, no es evidencia científica y no se usará para resultados.**
[Generación y carga reproducible](database/seeds/README.md).

El MCP accede a Supabase, pero falta una credencial PostgreSQL para conectar el
proceso local. El arranque predeterminado usa mock de forma explícita; no hay fallback
silencioso. No se han subido secretos ni datos reales a Git.

## Calidad

```powershell
powershell -ExecutionPolicy Bypass -File scripts/check.ps1
# Solo navegador (usa el build existente y arranca/detiene sus propios servidores):
.\.venv\Scripts\python scripts/smoke.py
```

pytest, Ruff, mypy; TypeScript estricto, ESLint y build Next.js. Tipos TypeScript
generados desde OpenAPI; CI comprueba que no diverjan. Locks de Python y npm.
Las pruebas de navegador verifican navegación, móvil y API desconectada con datos
sintéticos; se ejecutan automáticamente desde `check.ps1` y GitHub Actions.
[Evidencia y límites de verificación](docs/verification.md).

## Estado y siguientes pasos

- Funcional en local: API, plantilla, jugadores, perfil, alertas y pipeline de ejemplo.
- Supabase: esquema y fixture aplicados. Pendiente credencial PostgreSQL de ejecución.
- GitHub: commits por bloques, CI y push a master; se conserva la licencia inicial.
- Vercel: configuración de dos servicios (Next.js y FastAPI) en `vercel.json`,
  con binding frontend → backend; pendiente de confirmar y desplegar.
  El proyecto remoto no es visible con la conexión actual; [configuración](docs/vercel.md).
- Pendiente: diseños Figma, dataset real y diccionario de variables; conectores de
  origen, validación de calidad/unidades, autenticación del staff, criterios de alertas
  fundamentados y backtesting. ML únicamente si los datos y el diseño del estudio lo permiten.

La carpeta exterior contiene un Git de otro proyecto con cambios previos; se ha
preservado sin modificar. [Inspección inicial](docs/architecture/inspection.md).
