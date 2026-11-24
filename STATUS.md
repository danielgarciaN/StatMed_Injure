# STATUS

Última actualización: 24-nov-2026 (iteración 5) · Rama: `feat/soccermon-pipeline`

## Hecho

| Fase | Estado | Dónde |
|---|---|---|
| 0 · Auditoría | Hecho | [docs/audit.md](docs/audit.md) |
| 1 · Limpieza del repo | Hecho | Estructura `src/ pipeline/ data/ notebooks/ docs/` |
| 3–7 · SoccerMon → Bronze → Silver → Gold | Hecho | [docs/data/datos.md](docs/data/datos.md) |
| 4 · EDA | Hecho | `notebooks/01_eda` |
| 8–9 · Features, señales y alertas | Hecho | [features_y_senales.md](docs/methodology/features_y_senales.md), `notebooks/02_features` |
| 10–13 · Target, baselines, modelos, evaluación, explicabilidad | Hecho | [modelado.md](docs/models/modelado.md), `notebooks/03_models` |
| Umbrales de fisio contrastados | Hecho | [umbrales_fisio.md](docs/methodology/umbrales_fisio.md) |
| Semáforo de fisio en la app (reglas v2) | Hecho | señales `recent_complaint` / `readiness_low`, bandas P75/P90 |
| Next.js 16.4.2 → 16.4.6 (seguridad) | Hecho | `npm audit`: 0 vulnerabilidades en producción |
| 14 · Supabase + FastAPI | Hecho | `supabase/migrations`, `backend/` |
| 15 · Frontend conectado a datos reales | Hecho (tipografía Inter + Source Serif 4) | `frontend/` |
| 17 · Documentación y entregas 02/03/04 | Hecho | [docs/entregas/](docs/entregas/) |
| GPS 2020 (equipos A y B) en el pipeline | Hecho | 4.151 jugador-días agregados en streaming; [gold-schema.md](docs/data/gold-schema.md) |
| Entrega 03 · Machine Learning completa | Hecho | [03_machine_learning.md](docs/entregas/03_machine_learning.md), [model card](docs/models/model_card.md), registro en `models/` |
| Iteración 6: Predicciones funcional, disposición en producto, escenarios de validación | Hecho | Ver [docs/project-status.md](docs/project-status.md) y [escenarios](docs/product/physio_validation_scenarios.md) |
| GPS 2021 (equipos A y B) | Hecho | 5.802 jugador-días más (9.953 en total), compatibilidad verificada; disposición + GPS APROBADO, no desplegado ([detalle](docs/models/gps_and_history_experiment.md)) |
| Iteración 5: correctitud, UX de fisio, alertas, Predicciones | Hecho | Escalas verificadas, carga sin ceros falsos ([load-definitions.md](docs/data/load-definitions.md)), resumen del seguimiento, gestión de alertas, página Predicciones |
| ML iteración 4: GPS + histórico walk-forward | Hecho | GPS no aporta de forma demostrable a la recuperación (disposición EXPERIMENTAL); histórico walk-forward 0,42 frente a 0,29 de la persistencia, 17 de 17 meses ([detalle](docs/models/gps_and_history_experiment.md)) |
| ML iteración 3: lesión ampliada, DeepHit, recuperación | Hecho | Recuperación APROBADA y en producto; lesión y DeepHit rechazados ([Entrega 03](docs/entregas/03_machine_learning.md)) |
| Iteración perfil + alertas + ML (reglas v3) | Hecho | Perfil con avatar y ficha, alertas resumen→detalle, perfil de seguimiento, área de modelo, benchmark, linaje |

## Pendiente

- **16 · Validación con el fisioterapeuta** (sesión sin explicar el diseño).
- **Supabase está pausado.** Al reactivarlo: aplicar las migraciones `20261123180000_threshold_signals.sql` y
  `20261124100000_player_profile_alert_engine_ml.sql` y recargar con `python -m pipeline.run --load`.
- Aplicar también las migraciones `20261124200000_gps_and_model_outputs.sql` y `20261124300000_model_outputs_types.sql` antes de `--load`.
- Incorporar GPS de 2021 (`objective-Team*-2021.zip`, 59 GB en Zenodo) y repetir el experimento.
- UI de edición del perfil de seguimiento y de revisión de alertas (tablas y API de lectura listas).
- Opcional: GPS agregado por sesión.

## Acciones de Daniel

- **Vercel:** autorizar el equipo `danielgarcians-projects` para el conector si se quiere
  desplegar desde aquí.
- **Seguridad:** revocar el `SUPABASE_ACCESS_TOKEN` y las contraseñas de la cuenta antigua
  (`.env.old-account`, `.env.local.old-account`; no están en Git).
- **Supabase:** reactivar el proyecto `statmed-injury` desde el panel (está pausado por inactividad).
