# Registro de decisiones

Una entrada corta por decisión: contexto, decisión, alternativa descartada y por qué.
Las D1–D10 vienen del encargo del proyecto; las siguientes (A…) se toman durante el trabajo.

## Decisiones de producto (del encargo)

**D1 · Desvinculación del Espanyol.** Contexto: el proyecto nació pensando en datos del club; ya no dependemos de ellos. Decisión: se elimina toda referencia al club; se mantiene el color `#017CBF`. Equipos reales del dataset: Equipo A / Equipo B. Descartado: mantener equipos ficticios (Primer Equipo, Juvenil A…) → serían datos inventados.

**D2 · Género.** SoccerMon son equipos femeninos. La UI dice "jugadoras"; el modelo de datos usa `player`. Descartado: masculino genérico → no describe los datos.

**D3 · Feature engineering fuera de Gold.** Gold = player-day limpio e integrado. Las features de monitorización estables viven en `src/features/` como paso posterior. Lo específico de un experimento (target, escalado, selección) se queda en modelado. Descartado: meter features en Gold → obligaría a regenerar Gold en cada experimento.

**D4 · Granularidad player-day**, con tabla secundaria player-session para la carga. Verificado en el EDA.

**D5 · Modelo como experimento evaluado.** Baseline + alternativas con el mismo rigor; salida al producto cautelosa.

**D6 · Producto = monitorización.** La capa estadística explicable es el núcleo; el ML es un módulo complementario ("Model insights").

**D7 · ACWR/ATL/CTL** se calculan y estudian, sin regla automática "ACWR alto = lesión". Se contrastan los precalculados del dataset con implementación propia.

**D8 · Mocks** solo en `frontend/src/mocks/`, activables con `NEXT_PUBLIC_USE_MOCKS=true` y con banner "Datos de demostración".

**D9 · Alertas.** `alert_level` no existe en el dataset: lo genera la app. Separación nombrada: `raw data → derived metrics → signals → alerts → model outputs`.

**D10 · Lo que SoccerMon no tiene** (GPS inicial, CMJ, fuerza, RTP…) se muestra como estado vacío explícito, nunca con datos inventados.

## Decisiones tomadas durante el trabajo

**A1 · Rama principal `master`.** Contexto: el encargo habla de `main`, pero el repo usa `master` y la CI y el despliegue cuelgan de ella. Decisión: se mantiene `master` como rama principal. Descartado: renombrar a `main` → cambio remoto sin valor para el proyecto y con riesgo de romper integraciones.

**A2 · No tocar el repo exterior.** Contexto: la carpeta contenedora tiene un `.git` de otro proyecto (`tofu-awards`). Decisión: se trabaja solo en el repo anidado y se documenta. Descartado: borrar el `.git` exterior → no es de este proyecto y es irreversible.

**A3 · Sustituir (no adaptar) el ETL sintético.** Contexto: el pipeline existente convertía un JSON sintético en 10 tablas genéricas pensadas para GPS por sesión. Decisión: pipeline nuevo específico de SoccerMon en `src/`; se retiran el generador sintético, la semilla y el esquema antiguo. Descartado: mapear SoccerMon al esquema antiguo → tablas vacías (GPS, tests) y un Gold que no es player-day.

**A5 · Semáforo de fisio en las reglas (v2).** Contexto: el análisis de umbrales ([umbrales_fisio.md](methodology/umbrales_fisio.md)) muestra que solo el tiempo desde la última molestia separa con claridad. Decisión: señal `recent_complaint` (1–14 días, prioridad); 15–60 días como contexto "en seguimiento"; `readiness_low` (≤ 5/10) solo acompaña a otras señales; bandas P75/P90 del equipo en la carga semanal como referencia. Descartado: alertar por ACWR > 1,5 o subida > 15 % (sin asociación en los datos) y que la disposición baja alerte sola (alertas del 14,5 % al 20,3 % con evidencia débil).
