-- Reglas 2026.11-v3: perfil del jugador, motor de alertas estructurado y área de ML.
-- Solo añade columnas y tablas (nada se borra). Las tablas nuevas que escribe el staff
-- (alert_reviews, player_monitoring_profiles) NO se vacían en la recarga del pipeline.

-- 1) Ficha del jugador. SoccerMon no tiene estos datos: quedan nulos hasta que el club
--    los aporte (data/reference/player_attributes.csv).
alter table public.players
  add column if not exists display_name text,
  add column if not exists shirt_number integer,
  add column if not exists position text check (position in
    ('POR', 'DFC', 'LD', 'LI', 'MCD', 'MC', 'MP', 'EXT', 'DC')),
  add column if not exists birth_date date,
  add column if not exists height_cm double precision,
  add column if not exists weight_kg double precision,
  add column if not exists dominant_foot text check (dominant_foot in ('right', 'left', 'both')),
  add column if not exists photo_url text;

-- 2) Registro de cuestionarios (completados / esperados en 7 días).
alter table public.player_features
  add column if not exists questionnaire_completed_7d double precision,
  add column if not exists questionnaire_expected_7d double precision,
  add column if not exists questionnaire_completion_rate_7d double precision;

-- 3) Motor de alertas: categoría y sentido de cada señal; categorías de la alerta.
alter table public.signals
  add column if not exists category text check (category in ('load', 'wellness', 'complaint', 'illness')),
  add column if not exists direction text check (direction in ('up', 'down'));
alter table public.alerts add column if not exists categories text;

-- 4) Estado de revisión de las alertas (persistente: no lo toca la recarga del pipeline).
create table if not exists public.alert_reviews (
  alert_id text primary key,
  status text not null default 'pending' check (status in ('pending', 'reviewed', 'dismissed')),
  reviewed_at timestamptz,
  reviewed_by text,
  note text
);

-- 5) Perfil de seguimiento configurable por jugador (lo editaría el staff).
--    Sin clave foránea a players a propósito: la recarga hace TRUNCATE ... CASCADE y
--    borraría la configuración del staff.
create table if not exists public.player_monitoring_profiles (
  player_id text primary key,
  priority_metrics text[] not null default '{}',
  reference_window_days integer not null default 28 check (reference_window_days between 7 and 120),
  custom_limits jsonb not null default '{}'::jsonb,
  tests text[] not null default '{}',
  rtp_phase text,
  updated_by text,
  updated_at timestamptz not null default now()
);

-- 6) Salidas del modelo (solo si un modelo pasa la puerta de calidad; hoy vacía).
create table if not exists public.model_outputs (
  player_id text not null references public.players(player_id),
  date date not null,
  model_version text not null,
  target text not null,
  horizon_days integer not null,
  score double precision not null,
  level text not null check (level in ('elevated', 'usual')),
  factors jsonb not null default '[]'::jsonb,
  primary key (player_id, date, model_version)
);

-- Seguridad: mismas reglas que el resto (API lee; pipeline escribe lo derivado).
alter table public.alert_reviews enable row level security;
alter table public.player_monitoring_profiles enable row level security;
alter table public.model_outputs enable row level security;
grant select on public.alert_reviews, public.player_monitoring_profiles, public.model_outputs to statmed_api;
grant select, insert, update, delete, truncate on public.model_outputs to statmed_pipeline;
create policy "alert_reviews_api_read" on public.alert_reviews for select to statmed_api using (true);
create policy "profiles_api_read" on public.player_monitoring_profiles for select to statmed_api using (true);
create policy "model_outputs_api_read" on public.model_outputs for select to statmed_api using (true);
create policy "model_outputs_pipeline_all" on public.model_outputs for all to statmed_pipeline using (true) with check (true);
