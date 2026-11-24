# Supabase

Proyecto: `statmed-injury` (región París). Esquema versionado en [`migrations/`](migrations/),
en orden por fecha:

| Migración | Qué hace |
|---|---|
| `20261116130000_initial_soccermon_schema.sql` | Tablas Gold, features, señales, alertas, ejecuciones; roles `statmed_api` (lectura) y `statmed_pipeline` (escritura); RLS |
| `20261123180000_threshold_signals.sql` | Reglas v2: admite las señales `recent_complaint` y `readiness_low` |
| `20261124100000_player_profile_alert_engine_ml.sql` | Reglas v3: ficha del jugador, registro de cuestionarios, categorías de señales/alertas, `alert_reviews`, `player_monitoring_profiles`, `model_outputs` |
| `20261124300000_model_outputs_types.sql` | `model_outputs` con `model_type` (injury/recovery), `model_name`, `data_coverage` y nivel `insufficient_data` |
| `20261124200000_gps_and_model_outputs.sql` | Columnas GPS agregadas en `player_days`/`player_features`, `players.gps_days`; `model_outputs` con percentil, nivel bajo/moderado/elevado y fecha de inferencia |

## Cómo aplicar y cargar

1. Aplicar las migraciones pendientes (SQL editor de Supabase, `supabase db push` o el conector MCP).
2. Cargar los datos del pipeline: `python -m pipeline.run --load` (usa `PIPELINE_DATABASE_URL`
   de `.env`). La carga es idempotente: vacía y rellena las tablas derivadas; `pipeline_runs`
   y `model_runs` guardan el historial.

Si el proyecto está pausado (plan gratuito tras días sin uso), reactívalo desde el panel de
Supabase antes de aplicar o cargar.
