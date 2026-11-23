-- StatMed Injury · esquema inicial (datos SoccerMon).
-- Cadena de datos: raw data -> derived metrics -> signals -> alerts -> model outputs
--   player_days / training_sessions / injury_episodes  = datos (Gold)
--   player_features                                    = métricas derivadas
--   signals                                            = señales
--   alerts                                             = alertas (nivel generado por la app)
--   model_runs                                         = resultados del experimento de ML
-- El frontend nunca accede a estas tablas: solo el backend (rol statmed_api, lectura).

create table public.teams (
  team_id text primary key,
  name text not null
);

create table public.players (
  player_id text primary key,
  team_id text not null references public.teams(team_id),
  team_name text not null,
  player_code text not null unique,
  first_date date not null,
  last_date date not null,
  observed_days integer not null,
  session_days integer not null,
  wellness_days integer not null,
  wellness_adherence double precision not null
);
create index players_team_idx on public.players(team_id);

-- Gold: una fila por jugadora y día dentro de su periodo observado.
create table public.player_days (
  player_id text not null references public.players(player_id),
  team_id text not null references public.teams(team_id),
  date date not null,
  daily_load double precision not null check (daily_load >= 0),
  n_sessions integer not null check (n_sessions >= 0),
  session_minutes double precision not null check (session_minutes >= 0),
  rpe_mean double precision,
  rpe_max double precision,
  has_session boolean not null,
  fatigue double precision,
  mood double precision,
  readiness double precision,
  sleep_duration_h double precision,
  sleep_quality double precision,
  soreness double precision,
  stress double precision,
  wellness_reported boolean not null,
  injury_reported boolean not null,
  injury_areas text,
  injury_max_severity text check (injury_max_severity in ('minor', 'major')),
  injury_episode_id text,
  in_injury_episode boolean not null,
  injury_onset boolean not null,
  illness_reported boolean not null,
  illness_symptoms text,
  match_reported boolean not null,
  team_performance double precision,
  offensive_performance double precision,
  defensive_performance double precision,
  team_match_day boolean not null,
  primary key (player_id, date)
);
create index player_days_team_date_idx on public.player_days(team_id, date);

create table public.training_sessions (
  player_id text not null references public.players(player_id),
  team_id text not null references public.teams(team_id),
  date date not null,
  session_number integer not null,
  rpe double precision not null check (rpe between 1 and 10),
  duration_min double precision not null check (duration_min > 0),
  srpe double precision not null,
  is_exact_duplicate boolean not null,
  primary key (player_id, date, session_number)
);
create index training_sessions_team_idx on public.training_sessions(team_id);

-- Métricas derivadas (features de monitorización). Fila del día t = solo datos <= t.
create table public.player_features (
  player_id text not null references public.players(player_id),
  team_id text not null references public.teams(team_id),
  date date not null,
  days_observed integer not null,
  load_7d_sum double precision,
  load_28d_sum double precision,
  atl_7d double precision,
  ctl_28d double precision,
  ctl_42d double precision,
  acwr double precision,
  monotony_7d double precision,
  strain_7d double precision,
  sessions_7d double precision,
  minutes_7d double precision,
  rpe_mean_7d double precision,
  days_since_last_session double precision,
  load_7d_usual double precision,
  load_7d_usual_std double precision,
  load_7d_z double precision,
  fatigue_usual double precision,
  fatigue_usual_std double precision,
  fatigue_z double precision,
  fatigue_7d_mean double precision,
  mood_usual double precision,
  mood_usual_std double precision,
  mood_z double precision,
  mood_7d_mean double precision,
  readiness_usual double precision,
  readiness_usual_std double precision,
  readiness_z double precision,
  readiness_7d_mean double precision,
  sleep_duration_h_usual double precision,
  sleep_duration_h_usual_std double precision,
  sleep_duration_h_z double precision,
  sleep_duration_h_7d_mean double precision,
  sleep_quality_usual double precision,
  sleep_quality_usual_std double precision,
  sleep_quality_z double precision,
  sleep_quality_7d_mean double precision,
  soreness_usual double precision,
  soreness_usual_std double precision,
  soreness_z double precision,
  soreness_7d_mean double precision,
  stress_usual double precision,
  stress_usual_std double precision,
  stress_z double precision,
  stress_7d_mean double precision,
  wellness_missing_7d double precision,
  wellness_reports_28d double precision,
  past_injury_count double precision,
  days_since_last_injury double precision,
  injury_days_28d double precision,
  primary key (player_id, date)
);
create index player_features_team_date_idx on public.player_features(team_id, date);

create table public.injury_episodes (
  episode_id text primary key,
  player_id text not null references public.players(player_id),
  start_date date not null,
  end_date date not null,
  duration_days integer not null,
  n_report_days integer not null,
  body_areas text not null,
  max_severity text not null check (max_severity in ('minor', 'major')),
  onset_observed boolean not null,
  check (end_date >= start_date)
);
create index injury_episodes_player_idx on public.injury_episodes(player_id, start_date);

create table public.signals (
  id bigint generated always as identity primary key,
  player_id text not null references public.players(player_id),
  team_id text not null references public.teams(team_id),
  date date not null,
  signal_type text not null check (signal_type in
    ('wellness_below_usual', 'load_above_usual', 'complaint_reported', 'illness_reported')),
  metric text not null,
  level text not null check (level in ('attention', 'priority')),
  value double precision,
  usual double precision,
  usual_low double precision,
  usual_high double precision,
  delta double precision,
  deviation double precision,
  streak integer not null,
  since_date date not null,
  detail text,
  explanation text not null,
  rules_version text not null,
  unique (player_id, date, signal_type, metric)
);
create index signals_team_date_idx on public.signals(team_id, date);

create table public.alerts (
  alert_id text primary key,
  player_id text not null references public.players(player_id),
  team_id text not null references public.teams(team_id),
  date date not null,
  level text not null check (level in ('attention', 'priority')),
  n_signals integer not null,
  title text not null,
  explanation text not null,
  context text not null,
  rules_version text not null,
  unique (player_id, date)
);
create index alerts_team_date_idx on public.alerts(team_id, date);

create table public.data_dictionary (
  table_name text not null,
  column_name text not null,
  type text not null,
  unit text not null,
  description text not null,
  nullable text not null,
  primary key (table_name, column_name)
);

create table public.pipeline_runs (
  run_id bigint generated always as identity primary key,
  started_at timestamptz not null,
  finished_at timestamptz not null,
  pipeline_version text not null,
  rules_version text not null,
  source text not null,
  summary jsonb not null
);

-- Resultados del experimento de ML (métricas, comparación, decisión). Sin binarios.
create table public.model_runs (
  run_id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  target text not null,
  shown_in_product boolean not null,
  summary jsonb not null
);

-- Seguridad: RLS en todas las tablas y dos roles propios sin privilegios de más.
--   statmed_api      solo lectura (lo usa FastAPI)
--   statmed_pipeline lectura/escritura (lo usa el paso `load` del pipeline)
-- Las contraseñas se asignan fuera de Git (ALTER ROLE ... LOGIN PASSWORD ...).
alter table public.teams enable row level security;
alter table public.players enable row level security;
alter table public.player_days enable row level security;
alter table public.training_sessions enable row level security;
alter table public.player_features enable row level security;
alter table public.injury_episodes enable row level security;
alter table public.signals enable row level security;
alter table public.alerts enable row level security;
alter table public.data_dictionary enable row level security;
alter table public.pipeline_runs enable row level security;
alter table public.model_runs enable row level security;

create role statmed_api nologin;
create role statmed_pipeline nologin;
grant usage on schema public to statmed_api, statmed_pipeline;
grant select on all tables in schema public to statmed_api;
grant select, insert, update, delete, truncate on all tables in schema public to statmed_pipeline;
grant usage on all sequences in schema public to statmed_pipeline;

create policy "teams_api_read" on public.teams for select to statmed_api using (true);
create policy "players_api_read" on public.players for select to statmed_api using (true);
create policy "player_days_api_read" on public.player_days for select to statmed_api using (true);
create policy "training_sessions_api_read" on public.training_sessions for select to statmed_api using (true);
create policy "player_features_api_read" on public.player_features for select to statmed_api using (true);
create policy "injury_episodes_api_read" on public.injury_episodes for select to statmed_api using (true);
create policy "signals_api_read" on public.signals for select to statmed_api using (true);
create policy "alerts_api_read" on public.alerts for select to statmed_api using (true);
create policy "data_dictionary_api_read" on public.data_dictionary for select to statmed_api using (true);
create policy "pipeline_runs_api_read" on public.pipeline_runs for select to statmed_api using (true);
create policy "model_runs_api_read" on public.model_runs for select to statmed_api using (true);

create policy "teams_pipeline_all" on public.teams for all to statmed_pipeline using (true) with check (true);
create policy "players_pipeline_all" on public.players for all to statmed_pipeline using (true) with check (true);
create policy "player_days_pipeline_all" on public.player_days for all to statmed_pipeline using (true) with check (true);
create policy "training_sessions_pipeline_all" on public.training_sessions for all to statmed_pipeline using (true) with check (true);
create policy "player_features_pipeline_all" on public.player_features for all to statmed_pipeline using (true) with check (true);
create policy "injury_episodes_pipeline_all" on public.injury_episodes for all to statmed_pipeline using (true) with check (true);
create policy "signals_pipeline_all" on public.signals for all to statmed_pipeline using (true) with check (true);
create policy "alerts_pipeline_all" on public.alerts for all to statmed_pipeline using (true) with check (true);
create policy "data_dictionary_pipeline_all" on public.data_dictionary for all to statmed_pipeline using (true) with check (true);
create policy "pipeline_runs_pipeline_all" on public.pipeline_runs for all to statmed_pipeline using (true) with check (true);
create policy "model_runs_pipeline_all" on public.model_runs for all to statmed_pipeline using (true) with check (true);

-- La API pública de Supabase (anon/authenticated) no se usa: se le retira el acceso.
revoke all on all tables in schema public from anon, authenticated;
