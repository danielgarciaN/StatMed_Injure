# Frontend de monitorización

Se conserva Next.js App Router, TypeScript estricto, Tailwind, Recharts y la
capa de acceso al backend. Lucide aporta los iconos. No se modifican Vercel,
Supabase, los permisos de base de datos ni los secretos.

## Pantallas

| Ruta | Uso |
|---|---|
| /dashboard | Disponibilidad, atención, jugadores prioritarios y tendencia de equipo |
| /players | Tabla con búsqueda, posición, disponibilidad, atención y ordenación |
| /team | La misma plantilla; conserva los enlaces existentes |
| /players/[id] | Métricas, baseline, evolución, eventos, bienestar y alertas |
| /alerts | Filtros por nivel, estado, jugador y periodo; detalle de cada señal |
| /analysis | Selección de jugador, variable y periodo; histórico y eventos |
| / | Redirección a /dashboard |

Referencia visual inspeccionada en navegador:
[Performance Monitor](https://pogo-boar-83667906.figma.site/).
Se conservan la jerarquía de tarjetas, el espacio en blanco y la navegación lateral;
se simplifican las secciones y se utiliza navy/royal para la identidad. Verde, ámbar
y rojo se limitan a estados. El usuario de la sidebar es un workspace sin sesión
personal; no representa una autenticación implementada.

## Dónde tocar

- `frontend/app/`: rutas y carga de datos en servidor.
- `frontend/features/monitoring/`: las vistas e interacciones.
- `frontend/components/`: sidebar, topbar, tarjetas, badges, avatar, selectores,
  gráfico, sparklines, timeline y estados de carga/error/vacío.
- `frontend/services/monitoring.ts`: llamadas FastAPI, paginación y deduplicación
  por petición. Carga de históricos de plantilla limitada a cuatro peticiones simultáneas.
- `frontend/lib/monitoring.ts`: transformaciones y comparaciones descriptivas.
- `frontend/app/globals.css`: colores, tipografía, tablas y adaptación por anchura.

Los antiguos componentes de tabla y alertas se sustituyeron por estos componentes
compartidos para evitar mantener dos interfaces.

## Endpoints y datos

Se utilizan exclusivamente GET sobre los endpoints existentes:

```text
/api/v1/team/overview
/api/v1/players
/api/v1/players/{id}
/api/v1/alerts
/api/v1/players/{id}/metrics
/api/v1/players/{id}/wellness
/api/v1/players/{id}/availability
/api/v1/players/{id}/injuries
/api/v1/players/{id}/alerts
```

La lectura sigue siendo servidor Next → binding BACKEND_INTERNAL_URL → FastAPI.
En desarrollo independiente se conserva API_BASE_URL. El token permanece en
servidor. Los selectores y filtros operan sobre los resultados tipados.
La paginación continúa mientras haya páginas de 500 registros; si supera 50.000
registros por recurso, muestra error en lugar de truncar silenciosamente.

**No se añadieron mocks al frontend.** Los doce jugadores ficticios P001–P012
proceden de `data/samples/synthetic.json` cuando FastAPI está en modo mock, o de
las muestras ya cargadas en Supabase cuando usa PostgreSQL. La etiqueta
«Datos sintéticos» depende de las fuentes de la API. Un error de conexión se muestra
como error; no se sustituye por un dataset de ejemplo oculto.

Las métricas ausentes permanecen ausentes: no se inventan nombres, dorsales,
fotografías, wellness agregado, GPS, tests ni datos personales.

## Significado de las comparaciones

- La vista termina en la última fecha con datos y la muestra explícitamente;
  no etiqueta registros antiguos como «hoy». En plantilla, cada disponibilidad
  conserva su propia fecha. Los periodos del gráfico son 7d, 28d, 90d y temporada
  (desde el 1 de julio, una convención de visualización documentada).
- Carga: suma de `session_rpe` por día; RPE y wellness: media de los registros del
  día. Distancia, minutos y aceleraciones: suma diaria. Un cero es un dato válido;
  un día sin registro nunca se convierte en cero.
- Carga 7d/28d: suma registrada en esa ventana, mostrando días con datos.
  Comparación contra la ventana anterior de igual duración únicamente cuando
  ambas están completas. **Esta comparación no es el baseline móvil del gráfico.**
- Baseline del gráfico y bienestar: media de días registrados durante los 28 días
  anteriores, excluyendo el día actual y futuros. Requiere tres días; indica
  tamaño de muestra en la tabla accesible. La banda es ±1 desviación estándar,
  limitada a valores no negativos, y es descriptiva, no un umbral clínico.
- Wellness compara solo la misma escala identificada. No se mezclan cuestionarios
  diferentes ni se convierte la escala demo 1–5 a /10. No se calcula wellness total
  si el origen no lo proporciona.
- Atención: alta si hay alerta alta pendiente; atención si hay otras pendientes;
  normal si hay observaciones y ninguna pendiente; sin datos si no hay observaciones.
  Los cambios numéricos no generan nuevas alertas. «Normal» no significa sin riesgo.
- Disponibilidad y atención son dimensiones distintas; los cuatro contadores
  pueden solaparse. Las medias de plantilla excluyen ausentes, indican cobertura
  y pueden cambiar de composición entre fechas.
- «Jugadores con molestias» no se clasifica sin un umbral de origen definido.
  Se muestra cobertura de registros, evitando tratar un 1 de una escala 1–5 como
  una molestia confirmada. Los puntos de alerta del gráfico son coincidencias
  temporales y no atribuyen causalidad a la variable seleccionada.

## Ejecutar y comprobar

Desde la raíz del repositorio, en dos terminales:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 backend
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 frontend
```

Abrir http://localhost:3000/dashboard. Las credenciales locales existentes sirven;
no es necesario proporcionar claves nuevas.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/check.ps1
```

Incluye lint, TypeScript, build, pruebas numéricas y Playwright: navegación,
búsqueda/filtros/ordenación, análisis, gráficos sin datos, alertas en lectura,
404 y desconexión. Capturas de 1440, 1366 y 1024 px en
`.artifacts/frontend-mvp/`, ignoradas por Git; se comprueba también overflow a 390px.

## Pendiente

Revisión/descartado de alertas requiere un endpoint autenticado de escritura y
auditoría: los botones están deshabilitados con explicación, no fingen guardar.
No hay múltiples equipos en el contrato actual, por lo que no aparece un selector
ficticio. Faltan los tipos de sesión y tests físicos en la API, datos reales y
autenticación de personal. Antes de escalar a históricos grandes conviene un endpoint
agregado y consultas por ventana en servidor; el MVP consulta los históricos
existentes y limita su concurrencia. No se han creado reglas clínicas ni modelos.
