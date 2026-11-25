# Estado del proyecto

Última actualización: 24-nov-2026 · rama `feat/soccermon-pipeline`

## DONE

| Bloque | Detalle |
|---|---|
| Pipeline | Bronze → Silver → Gold → features → señales → alertas → modelos → API, reproducible (`python -m pipeline.run`) |
| SoccerMon subjetivo | 2020–2021, MD5 verificado frente a Zenodo |
| GPS 2020–2021 | Cuatro zips (≈ 100 GB) agregados en streaming; 9.953 jugador-días; compatibilidad entre años comprobada |
| Bronze / Silver / Gold | Estado del día (sin dato ≠ descanso ≠ carga 0), escalas verificadas, diccionario de datos |
| Monitorización | Referencias individuales robustas, carga con nombres explícitos, lenguaje por estado (no por signo) |
| Alertas | Motor de reglas de seguimiento (heurísticas), resumen → detalle |
| Gestión de alertas | Pendiente / En seguimiento / Resuelta / Descartada; actuación, observación, autor y fecha (manual, solo inserción) |
| Recuperación prevista (ML) | XGBoost aprobado (puerta v2). Histórico walk-forward 0,416 frente a 0,287, 17 de 17 meses |
| Disposición prevista + GPS (ML) | Aprobado en la adenda prerregistrada; en producto desde la iteración 6. Walk-forward 0,464 frente a 0,142, 11 de 11 meses |
| Histórico de predicción | Solo fuera de muestra (reentrenamiento mensual con el pasado), alineado t → t+1 |
| Perfiles | Resumen del seguimiento (4 preguntas), carga, bienestar, gráficos, cronología, recuperación y disposición |
| Predicciones | Rankings de recuperación y disposición con filtros; lesión visible como experimental, sin ranking |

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
- Reevaluar el modelo de lesión cuando haya más episodios.
- Posible DeepHit u otros modelos de supervivencia (solo con más eventos).
- Presentación final.
- Conclusiones del TFM.
- Supabase: aplicar las migraciones pendientes (`20261125100000`, `20261126100000`) antes de `--load`.

## BLOCKED / NEED MORE DATA

| Bloque | Estado |
|---|---|
| **Modelo de lesión** | **Experimental · no validado para uso operativo.** Congelado: no se entrena ni se ajusta hasta tener más episodios y cobertura. 33 inicios observados en 10–15 jugadores; 18 con GPS la víspera |
| Lesión + GPS | 18 inicios con GPS (< 20 prerregistrados): solo descriptivo |
