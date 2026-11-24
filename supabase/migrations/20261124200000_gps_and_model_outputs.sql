-- Datos objetivos (GPS STATSports, agregados por jugador-día) y salidas reales del modelo.
-- Solo añade columnas / amplía restricciones. El GPS crudo (10 Hz) NUNCA entra en la base
-- de datos: solo las métricas agregadas que calcula el pipeline.

alter table public.players add column if not exists gps_days integer;

alter table public.player_days
  add column if not exists has_gps boolean not null default false,
  add column if not exists gps_active_min double precision,
  add column if not exists total_distance_m double precision,
  add column if not exists distance_per_min double precision,
  add column if not exists avg_speed_kmh double precision,
  add column if not exists max_speed_kmh double precision,
  add column if not exists hsr_distance_m double precision,
  add column if not exists sprint_distance_m double precision,
  add column if not exists sprint_count double precision,
  add column if not exists accelerations double precision,
  add column if not exists decelerations double precision,
  add column if not exists hr_mean double precision,
  add column if not exists hr_max double precision;

alter table public.player_features
  add column if not exists distance_7d_sum double precision,
  add column if not exists hsr_7d_sum double precision,
  add column if not exists sprint_7d_sum double precision,
  add column if not exists accdec_7d_sum double precision,
  add column if not exists max_speed_28d double precision,
  add column if not exists gps_days_7d double precision,
  add column if not exists hsr_acwr double precision;

-- model_outputs: puntuación, percentil frente a las predicciones de validación, nivel en
-- tres categorías y fecha de inferencia. Solo se rellena con un modelo APROBADO.
alter table public.model_outputs
  add column if not exists percentile integer,
  add column if not exists created_at timestamptz not null default now();
alter table public.model_outputs drop constraint if exists model_outputs_level_check;
alter table public.model_outputs add constraint model_outputs_level_check
  check (level in ('low', 'moderate', 'elevated'));
