-- Iteración 5 · P0 y gestión de alertas.
-- 1) Estado del día y carga desconocida (SIN DATO ≠ DESCANSO ≠ CARGA 0).
alter table public.player_days
  alter column daily_load drop not null,
  add column if not exists team_sessions integer,
  add column if not exists day_state text check (day_state in
    ('match', 'training', 'injured', 'ill', 'team_rest', 'no_data')),
  add column if not exists load_known boolean;

-- 2) Métricas de carga con nombre explícito y cobertura.
alter table public.player_features
  add column if not exists load_7d_known_days double precision,
  add column if not exists load_28d_known_days double precision,
  add column if not exists load_7d_usual_weeks double precision,
  add column if not exists load_28d_weekly_mean double precision,
  add column if not exists load_7d_vs_usual_ratio double precision;

-- 3) Gestión de alertas: registro MANUAL del staff (solo inserciones, nunca se edita ni
--    se borra). El estado actual de una alerta es el de su última actuación. Sin clave
--    foránea a alerts a propósito: la recarga del pipeline hace TRUNCATE ... CASCADE y
--    borraría el trabajo del staff. Lo escribe la API (rol statmed_api).
create table if not exists public.alert_actions (
  action_id uuid primary key default gen_random_uuid(),
  alert_id text not null,
  player_id text not null,
  status text not null check (status in ('pending', 'in_follow_up', 'resolved', 'dismissed')),
  action text,
  note text,
  author text not null check (length(trim(author)) > 0),
  created_at timestamptz not null default now()
);
create index if not exists alert_actions_alert_idx on public.alert_actions (alert_id, created_at);

alter table public.alert_actions enable row level security;
grant select, insert on public.alert_actions to statmed_api;
create policy "alert_actions_api_read" on public.alert_actions for select to statmed_api using (true);
create policy "alert_actions_api_insert" on public.alert_actions for insert to statmed_api with check (true);

-- alert_reviews (iteración anterior) queda como histórico de solo lectura.

-- 4) Predicciones: resultado real al que se refiere cada predicción (recuperación: estado
--    del día t+1). Permite comparar prediction(t) con outcome(t+1) sin desfases.
alter table public.model_outputs
  add column if not exists observed_outcome boolean;
