-- Paridad del esquema con monitoring/player_features.parquet (iteración final).
-- * gps_known_days_7d: días GPS conocidos en 7 días (con GPS o sin registro del equipo).
--   Un día sin GPS cuando el equipo sí registró es desconocido, no 0.
-- * hsr_7d_z y las diferencias de bienestar frente a lo habitual ya las calculaba el
--   pipeline, pero faltaban en la tabla (deriva previa del esquema).
alter table public.player_features
  add column if not exists gps_known_days_7d double precision,
  add column if not exists hsr_7d_z double precision,
  add column if not exists readiness_7d_vs_usual double precision,
  add column if not exists fatigue_7d_vs_usual double precision,
  add column if not exists mood_7d_vs_usual double precision,
  add column if not exists sleep_duration_h_7d_vs_usual double precision,
  add column if not exists sleep_quality_7d_vs_usual double precision,
  add column if not exists soreness_7d_vs_usual double precision,
  add column if not exists stress_7d_vs_usual double precision;
