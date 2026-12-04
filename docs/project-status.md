# Estado del proyecto

Última actualización: 4-dic-2026 · rama `feat/soccermon-pipeline`

## DONE

| Bloque | Detalle |
|---|---|
| Pipeline | Bronze → Silver → Gold → features → señales → alertas → modelos → API, reproducible (`python -m pipeline.run`) |
| SoccerMon subjetivo | 2020–2021, MD5 verificado frente a Zenodo |
| SoccerMon completo | Los 5 ficheros del registro de Zenodo (única versión), MD5 verificado; nada pendiente de descargar |
| GPS 2020–2021 | Cuatro zips (≈ 100 GB) agregados en streaming; 9.953 jugador-días; compatibilidad entre años comprobada. Sumas de 7 días corregidas: día sin registro ≠ 0 |
| Bronze / Silver / Gold | Estado del día (sin dato ≠ descanso ≠ carga 0), escalas verificadas, diccionario de datos |
| Monitorización | Referencias individuales robustas, carga con nombres explícitos, lenguaje por estado (no por signo) |
| Alertas | Motor de reglas de seguimiento (heurísticas), resumen → detalle |
| Gestión de alertas | Pendiente / En seguimiento / Resuelta / Descartada; actuación, observación, autor y fecha (manual, solo inserción) |
| Recuperación prevista (ML) | XGBoost aprobado (puerta v2). Histórico walk-forward 0,416 frente a 0,287, 17 de 17 meses |
| Disposición prevista + GPS (ML) | Aprobado en la adenda prerregistrada; en producto desde la iteración 6. Reevaluado tras la corrección GPS: sigue APPROVED. Walk-forward 0,462 frente a 0,142, 11 de 11 meses |
| Modelo de lesión (investigación cerrada) | Iteración final prerregistrada: 6 clasificadores, Cox, riesgo discreto y DeepHit. REJECTED → **retirado de la aplicación** (decisión B); investigación conservada ([resultados](models/injury_final_results.md)) |
| Histórico de predicción | Solo fuera de muestra (reentrenamiento mensual con el pasado), alineado t → t+1 |
| Perfiles | Resumen del seguimiento (4 preguntas), carga, bienestar, gráficos, cronología, recuperación y disposición |
| Predicciones | Rankings de recuperación y disposición con filtros (el modelo de lesión ya no aparece) |

## VALIDATING

| Bloque | Qué falta |
|---|---|
| UX con fisioterapeuta | Prueba con los escenarios de [physio_validation_scenarios.md](product/physio_validation_scenarios.md) |
| Reglas estadísticas | Revisión con [physio_rules_review.md](product/physio_rules_review.md) |
| Perfiles de validación | Cuatro perfiles sintéticos integrados en el conjunto normal (fuera de los modelos); pendiente de usarlos en la prueba |
| Página Predicciones | Pendiente de valorar su utilidad real con el fisio |
| Recuperación en jugadores con carga alta | En el perfil A42 (control estable, carga alta habitual) el modelo dio Atención: revisar con el fisio si es un falso positivo útil o un sesgo |

## PENDING

- Nueva validación con fisioterapeuta (segunda ronda, tras ajustar las reglas).
- Más datos (otras temporadas o clubes, lesiones diagnosticadas, disponibilidad médica).
- Modelo de lesión: solo con datos nuevos (lesiones diagnosticadas, ≥ 100 inicios en más de 30
  jugadores) y un prerregistro nuevo.
- Presentación final.
- Conclusiones del TFM.
- Supabase (`statmed-injury`): solo están aplicadas `initial_soccermon_schema` y
  `alert_actions_for_public_deployment` (comprobado el 4-dic-2026). La app desplegada lee
  ficheros y usa Supabase únicamente para la gestión de alertas, así que no hace falta más.
  Antes de un `--load` completo hay que aplicar en orden las migraciones restantes de
  `supabase/migrations/`, incluida `20261204100000_feature_columns_parity`.

## BLOCKED / NEED MORE DATA

| Bloque | Estado |
|---|---|
| Predicción de lesión | Cerrada en este TFM: 33 inicios en 12 jugadores (dos acumulan 14) no permiten superar a la regla "molestia reciente". Necesita otra fuente de datos |
| Lesión + GPS | 8 inicios con GPS la víspera (15 en 7 días), por debajo del mínimo prerregistrado de 20: solo descriptivo |
