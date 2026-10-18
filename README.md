# StatMed Injure

Base de una aplicación para consultar y analizar datos de futbolistas. Ya hay
pantallas, API, esquema de base de datos y carga de ejemplo. Hoy funciona con
**datos sintéticos**; aún no hay modelos predictivos ni reglas clínicas.

## El proyecto en un minuto

```text
Datos → pipeline (limpia y carga) → Supabase (guarda)
                                  ↑
Usuario → frontend (pantallas) → backend (consulta y valida)
```

Vercel aloja frontend y backend en un solo proyecto. GitHub guarda el código y
comprueba automáticamente que pasa los tests. Supabase guarda los datos, no el código.

## Las carpetas que necesitas conocer

| Carpeta | Para qué sirve | Cuándo tocarla |
|---|---|---|
| frontend/ | Next.js: dashboard, plantilla, perfil, alertas y análisis | Al cambiar la interfaz |
| backend/ | API FastAPI: valida peticiones y consulta datos | Al cambiar qué devuelve la aplicación |
| pipeline/ | Importa, limpia y carga datos con Python | Cuando llegue el dataset |
| database/ | SQL que define tablas y permisos | Al cambiar el modelo de datos |
| data/ | Archivos de entrada y resultados de la preparación | Al trabajar con datos |
| scripts/ | Atajos de instalación, pruebas y mantenimiento | Para ejecutar tareas |
| docs/ | Explicaciones técnicas | Como referencia |

No necesitas trabajar dentro de node_modules, .venv, .next, __pycache__ ni las
carpetas de caché: son dependencias o archivos generados. .github contiene la
configuración de las comprobaciones automáticas.

En data/, Bronze conserva el original, Silver lo normaliza y Gold prepara la carga.
Son pasos de un mismo pipeline, no tres aplicaciones. Los datos reales no se suben a Git.

## Estado real

- **Local:** backend conectado a Supabase con muestras de 12 jugadores; tests y build pasan.
  La API dispone de un estado protegido en /api/v1/status para comprobar acceso a datos.
- **Supabase:** proyecto activo, 10 tablas con permisos y muestras sintéticas cargadas.
  Conexiones SSL y permisos verificados con usuarios propios de lectura y carga.
- **GitHub:** repositorio privado conectado; historial y CI configurados.
- **Vercel:** dos servicios desplegados; API en /api/v1/* y web en el resto.
  Variables configuradas y conexión web → backend → Supabase comprobada.
  La comprobación del despliegue se recoge en [verificaciones](docs/verification.md).
- **Frontend MVP:** cinco pantallas con filtros, gráficos, baseline individual y eventos.
  [Guía del frontend](docs/frontend.md): componentes, datos, cálculos y pendientes.
- **Pendiente de producto:** dataset real, revisión persistente de alertas y autenticación del staff.

## Abrir y ejecutar

Abre en el IDE **esta carpeta**, la que contiene este README, frontend y backend.
La carpeta exterior contiene otro repositorio y no es la raíz de esta aplicación.

Desde aquí, en dos terminales:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 backend
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 frontend
```

Web: http://localhost:3000. Documentación de API local: http://127.0.0.1:8000/docs.
Para comprobar el proyecto: powershell -ExecutionPolicy Bypass -File scripts/check.ps1.

## Cuentas y credenciales

1. **Vercel:** acceso por CLI ya autorizado al proyecto
   [statmed_injure](https://vercel.com/danielgarcianilo9-8113/statmed_injure).
   Raíz, GitHub y variables de producción configurados.
   [Configuración completa](docs/vercel.md).
2. **Supabase:** conectado al [proyecto original](https://supabase.com/dashboard/project/apojrxrchppyssqcpnhj).
   DATABASE_URL y PIPELINE_DATABASE_URL ya preparados en .env; DATA_SOURCE=postgres.
   La API solo lee; el pipeline inserta y actualiza. Vercel tiene otro usuario de lectura.
3. **Token entre servidores:** API_ACCESS_TOKEN ya preparado en .env y
   frontend/.env.local de este equipo. Ambos archivos están ignorados por Git.
   Vercel tiene un secreto propio de producción.

No hacen falta anon key, service_role key ni claves de OpenAI para la arquitectura
actual. BACKEND_INTERNAL_URL lo genera Vercel: no se rellena manualmente.
No pegar contraseñas en el chat. [Credenciales y pasos](docs/setup.md).

No hacen falta más claves para ejecutar la aplicación. El token de administración
de Supabase queda únicamente en .env.local de la raíz y no se despliega.

Referencia: [arquitectura](docs/architecture/system-overview.md) ·
[base de datos](database/schema/README.md) · [verificaciones](docs/verification.md).
