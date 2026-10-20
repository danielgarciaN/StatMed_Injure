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
se simplifican las secciones y se utiliza azul/navy para la identidad. Verde, ámbar
y rojo se limitan a estados. La sidebar contiene únicamente marca y navegación.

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

## Sistema visual

La segunda pasada conserva las rutas, filtros, cálculos y contratos existentes.
La identidad usa azul `#017CBF`, navy `#073047`, blanco y superficies claras.
La escala primary 50–950 está definida en `globals.css`. Barlow se carga localmente
con `next/font/local` en pesos 400/600; su licencia OFL está en `app/fonts/`.
Los colores verde, ámbar y rojo siguen reservados para estados y eventos.

- Contenido hasta 1760 px, sidebar de 248 px en escritorio, títulos de 36 px,
  métricas de hasta 42 px y radios moderados. Analysis usa secciones abiertas y
  matrices compactas en lugar de una tarjeta por métrica.
- Cabecera del jugador con campo decorativo, avatar de 120 × 144 px y barra
  segmentada que representa el nivel existente, sin calcular riesgo nuevo.
  El avatar alternativo usa el identificador o iniciales sobre una camiseta;
  no representa un dorsal real. Las fotos de origen siguen siendo compatibles.
- Gráficos de Analysis de 380 px en escritorio y 300 px en móvil, banda azul suave, baseline
  gris azulado y puntos de alerta solo cuando existe valor ese día. El tooltip
  muestra fecha, valor, baseline y diferencia absoluta en la unidad de la variable.
- Transiciones CSS de 180–220 ms en controles y tarjetas; entrada de 260 ms
  con desplazamiento de 6 px en páginas, métricas y gráficos. Skeleton suave.
  `prefers-reduced-motion` desactiva animaciones y transiciones. No se añade
  ninguna biblioteca de animación. Los desplegables conservan controles nativos.
- Las tablas mantienen desplazamiento horizontal dentro de su contenedor cuando
  las columnas no caben; la página no se desborda. La barra superior identifica
  el contexto del club y el último dato, sin inventar equipo ni sesión personal.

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

**No se inventan observaciones en el frontend.** Los doce jugadores ficticios P001–P012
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
- Atención: el motor de demostración genera únicamente seguimiento cuando detecta
  señales. Sin señales no significa sin riesgo ni evaluación clínica realizada.
  Las alertas históricas importadas se conservan como eventos, pero no alimentan
  la prioridad ni el motor nuevo. Con datos reales el detector permanece desactivado.
- Disponibilidad y atención son dimensiones distintas; los cuatro contadores
  pueden solaparse. Las medias de plantilla excluyen ausentes, indican cobertura
  y pueden cambiar de composición entre fechas.
- «Jugadores con molestias» no se clasifica sin un umbral de origen definido.
  Se muestra cobertura de registros, evitando tratar un 1 de una escala 1–5 como
  una molestia confirmada. Los puntos de alerta del gráfico son coincidencias
  temporales y no atribuyen causalidad a la variable seleccionada.

## Analysis longitudinal

Analysis es un dossier continuo: todas las secciones están visibles a la vez.
La navegación interna contiene enlaces de salto, sin pestañas principales.
El periodo 7d/28d/90d/temporada es común a todos los bloques.

| Bloque | Métricas y comportamiento |
|---|---|
| Resumen | Jugador, periodo, disponibilidad, seguimiento, última sesión/revisión registrada y carga/fatiga/wellness frente a baseline |
| Carga y exposición | Minutos, session-RPE (carga interna), RPE, distancia, HSR, distancia y número de sprints, aceleraciones y deceleraciones; resúmenes 7d/28d |
| Bienestar y recuperación | Fatiga, sueño, estrés, molestias musculares, recuperación y wellness de origen |
| Rendimiento físico | Último/anterior/baseline/cambio de velocidad máxima de sesión, diferenciada de tests; CMJ, fuerza, movilidad y asimetrías pendientes de contrato |
| Disponibilidad e incidencias | Sesiones, señales calculadas, alertas históricas importadas, lesiones y cambios de disponibilidad existentes |

Exposición e intensidad tienen selectores independientes. Bienestar combina hasta
tres variables relacionadas; si el histórico mezcla escalas, muestra una variable
por vez. La referencia corresponde a la variable destacada. No se mezclan metros,
minutos y escalas subjetivas en un eje. Los últimos valores muestran su fecha;
las tendencias comparan la primera y última de las tres observaciones más recientes.
La velocidad máxima diaria es el máximo de las sesiones, no su suma ni su media.
No se inventa una unidad de velocidad si la API no la especifica.

Cambiar el periodo no constituye
backtesting: reconstruir conocimiento disponible exige también fecha de ingesta,
correcciones y versiones de reglas.

`longitudinal-sections.tsx` exporta `PlayerHeader`, `LoadExposureSection`,
`WellnessRecoverySection`, `PhysicalPerformanceSection`,
`AvailabilityIncidentsSection`, `PlayerTimeline`, `InjuryHistory` y `ModelInsights`.
Después de disponibilidad se muestran timeline global, tabla de lesiones y espacio
inactivo de modelo, sin probabilidades ni scores ficticios.

`lib/analysis-data.ts` calcula medias móviles de carga de 7/28/42 días naturales,
incluyendo el día actual. Exige cobertura completa: un cero registrado cuenta,
un día ausente no. ATL/CTL son medias aritméticas descriptivas, sin EWMA ni ACWR.
El baseline y la banda siguen usando días anteriores y son referencias distintas.

Distancia/minuto divide la suma de distancia por la suma de minutos de las mismas
sesiones. La velocidad media calculada convierte ese cociente a m/s, sin representar
velocidad en movimiento. Si una sesión carece de distancia o duración válida, el
cociente diario permanece vacío.

Los tests se agrupan por métrica, protocolo, unidad y lado. Se conserva la revisión
más reciente de cada fecha; el baseline usa días anteriores. Su gráfico requiere
tres fechas en el periodo. Las métricas de sesión se distinguen de tests físicos.

`AnalysisExtras` prepara entradas opcionales para tests, molestias manuales,
restricciones del staff, RTP, eventos y salida futura del modelo. Estos tipos viven
en `types/index.ts`, sin modificar contratos API generados. El backend actual no
envía esos recursos: se muestran estados vacíos. Las fases RTP requieren registros
manuales; no se infieren de carga o disponibilidad. Model Insights sigue inactivo.

## Alert Engine: desarrollo, no medicina

El flujo es observaciones → métricas derivadas → señales → alerta agrupada.

- `frontend/lib/attention-engine.ts` contiene funciones puras:
  `deriveFeatures`, `deriveSignals` y `demoAlerts`. Se ejecutan en el servidor
  Next desde `services/monitoring.ts`; no hay reglas médicas en React.
- Cada jugador y fecha agrupa las señales de varias variables en una alerta.
  Cada señal conserva valor, baseline, diferencia absoluta/porcentual, z-score,
  tendencia, periodo, muestra y escala. La UI explica el motivo y la versión.
- Las referencias usan solo días observados anteriores, dentro de una ventana
  configurable (28 días por defecto). Nunca completan ausencias con ceros.
  Wellness exige la misma escala que el registro actual.
- El detector demo exige 7 días anteriores y marca desviaciones absolutas de
  al menos 1,5 desviaciones estándar. **Son parámetros de prueba de software,
  no umbrales clínicos validados**. Desviación estándar cero no produce z-score
  ni señal; baseline cero no produce cambio porcentual.
- Los gráficos descriptivos siguen usando mínimo 3 días para mostrar baseline.
  Mostrar una referencia no implica cumplir los requisitos del detector.
- `DEMO_RULES` configura ventana, mínimo de días, variables, umbral estadístico
  y versión. No hay aún editor ni persistencia de reglas. La salida demo siempre
  es seguimiento: no escala a alta por número de señales ni predice lesiones.
- Solo se habilita si **todas** las fuentes son sintéticas. Con fuentes reales
  o mixtas no se generan señales; la interfaz lo indica. Los datos originales
  nunca incluyen la conclusión del nuevo motor.
- Las antiguas alertas de muestras/API quedan en `historicalAlerts`, como
  registros importados separados de las observaciones; se preservan en la timeline
  y en el detalle histórico de Analysis. Sus niveles no se reutilizan para calcular
  señales ni prioridad. No se borraron registros ni se modificó la base de datos.
- Las alertas demo se recalculan, no se escriben en Supabase, y permanecen pendientes;
  no hay revisiones ficticias ni cierre automático. El motor de desarrollo no está
  optimizado para históricos masivos.

## Plantillas y relaciones

`Team` contiene id, nombre, categoría, temporada y activo; `Player.team_id` y
`SessionMetric.team_id` preparan el contrato. Los tipos API generados siguen intactos.
También se declaran contratos futuros para tests, eventos y fecha de corte.

En fuentes sintéticas, `lib/teams.ts` asigna explícitamente P001–P006 a Juvenil A
y P007–P012 a Juvenil B. Primer Equipo, Espanyol B y Cadete A son opciones demo
sin jugadores asignados. Los nombres, pertenencia y temporada están etiquetados Demo.
No se simula una pertenencia de jugadores reales: se muestran como Plantilla sin asignar.

El selector global está en el header; la sidebar solo contiene marca y cuatro enlaces.
Guarda una cookie HTTP-only de 90 días mediante una Server Action
que valida el identificador. Al cambiar vuelve al Dashboard para no mantener abierto
un jugador del equipo anterior. La selección persiste en navegación y recargas.
El adaptador de servidor filtra jugadores, resúmenes, señales e históricos; una URL
de jugador de otra plantilla devuelve 404. Una cookie obsoleta usa la primera
plantilla activa. Esto es contexto de interfaz, **no autorización multiinquilino**:
los permisos reales por equipo deberán implementarse en backend y base de datos.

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
404, desconexión, hover, foco, tooltip, movimiento reducido, selección persistente
de equipo y exclusión entre plantillas. Pruebas del motor verifican ausencia de
datos futuros, compatibilidad de escalas, mínimos y configuración. Capturas de las cinco
vistas a 1440, 1366, 1280 y 1024 px en
`.artifacts/frontend-mvp/`, ignoradas por Git; se comprueba también overflow a 390px.

## Pendiente

Revisión/descartado de alertas requiere un endpoint autenticado de escritura y
auditoría: los botones están deshabilitados con explicación, no fingen guardar.
Backend necesitará equipos/temporadas y pertenencia histórica del jugador, filtros
`team_id`, autorización por equipo, tests con protocolo/unidad/lado y eventos
tipados (partido, RTP, molestia, revisión). También un servicio de señales versionadas,
persistencia/auditoría de revisiones, fechas de observación e ingesta y consultas agregadas
por ventana. Los endpoints actuales, Vercel y Supabase se conservan.

Un fisio/PF debe validar variables, protocolos y dirección de escalas, ventanas/mínimos,
umbrales, combinaciones, periodos de entrenamiento normales y tolerancia al ruido.
La prioridad, caducidad, agrupación y repetición de avisos requieren validación.
Percentiles y modelos más complejos son extensiones futuras, no
indicadores activados por defecto. No hay ML, probabilidades de lesión ni interpretación
automática de asimetrías. Pendientes: contratos reales, validación, datos, autenticación,
backtesting y publicación de esta iteración.

## Verificación de esta iteración

Pasan lint, TypeScript, build de producción, 18 pruebas unitarias y nueve pruebas de
navegador (ocho con API mock y una con API desconectada). Se comprueban las cinco
vistas a 1440/1366/1280/1024 px, ausencia de overflow, selector en header, sidebar con
cuatro enlaces, dossier continuo, filtros, tooltips, foco y movimiento reducido.
Las capturas por vista y sección están en `.artifacts/frontend-mvp/`.
No se han creado commits ni realizado despliegues en esta iteración.
