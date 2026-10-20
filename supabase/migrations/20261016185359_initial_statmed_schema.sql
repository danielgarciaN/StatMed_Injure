-- Canonical schema. No clinical rules or automatic alerts.
create table public.data_sources (
  id uuid primary key default gen_random_uuid(),
  name text not null unique,
  kind text not null check (kind in ('synthetic', 'club', 'open_science')),
  description text not null,
  license text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.players (
  id uuid primary key default gen_random_uuid(),
  source_id uuid not null references public.data_sources(id),
  external_id text not null,
  display_name text not null,
  position text,
  birth_date date,
  birth_year integer check (birth_year between 1900 and 2200),
  height_cm double precision check (height_cm > 0),
  weight_kg double precision check (weight_kg > 0),
  dominant_foot text check (dominant_foot in ('left', 'right', 'both', 'unknown')),
  photo_url text,
  active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique(source_id, external_id),
  check (birth_date is null or birth_year is null or extract(year from birth_date) = birth_year)
);

create table public.sessions (
  id uuid primary key default gen_random_uuid(),
  source_id uuid not null references public.data_sources(id),
  external_id text not null,
  date date not null,
  session_type text not null check (session_type in ('training','match','recovery','gym','other')),
  duration_minutes double precision check (duration_minutes >= 0),
  team text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique(source_id, external_id)
);
create index sessions_date_idx on public.sessions(date desc);

create table public.player_session_metrics (
  id uuid primary key default gen_random_uuid(),
  source_id uuid not null references public.data_sources(id),
  player_id uuid not null references public.players(id),
  session_id uuid not null references public.sessions(id),
  minutes double precision check (minutes >= 0),
  total_distance double precision check (total_distance >= 0),
  high_speed_distance double precision check (high_speed_distance >= 0),
  sprint_distance double precision check (sprint_distance >= 0),
  sprint_count integer check (sprint_count >= 0),
  max_speed double precision check (max_speed >= 0),
  accelerations integer check (accelerations >= 0),
  decelerations integer check (decelerations >= 0),
  rpe double precision check (rpe >= 0),
  session_rpe double precision check (session_rpe >= 0),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique(player_id, session_id)
);
create index metrics_session_idx on public.player_session_metrics(session_id);

create table public.wellness (
  id uuid primary key default gen_random_uuid(),
  source_id uuid not null references public.data_sources(id),
  player_id uuid not null references public.players(id),
  date date not null,
  fatigue double precision,
  sleep_quality double precision,
  muscle_soreness double precision,
  stress double precision,
  recovery double precision,
  wellness_score double precision,
  scale_name text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique(player_id, date)
);

create table public.availability (
  id uuid primary key default gen_random_uuid(),
  source_id uuid not null references public.data_sources(id),
  player_id uuid not null references public.players(id),
  date date not null,
  status text not null check (status in ('available','modified','partial','unavailable','injured')),
  notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique(player_id, date)
);

create table public.injuries (
  id uuid primary key default gen_random_uuid(),
  source_id uuid not null references public.data_sources(id),
  player_id uuid not null references public.players(id),
  start_date date not null,
  end_date date,
  body_area text,
  injury_type text,
  mechanism text,
  severity text,
  days_lost integer check (days_lost >= 0),
  recurrence boolean,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  check (end_date is null or end_date >= start_date)
);
create index injuries_player_date_idx on public.injuries(player_id, start_date desc);

create table public.physical_tests (
  id uuid primary key default gen_random_uuid(),
  source_id uuid not null references public.data_sources(id),
  player_id uuid not null references public.players(id),
  date date not null,
  test_type text not null,
  value double precision,
  unit text,
  protocol text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index tests_player_date_idx on public.physical_tests(player_id, date desc);

create table public.alerts (
  id uuid primary key default gen_random_uuid(),
  source_id uuid not null references public.data_sources(id),
  player_id uuid not null references public.players(id),
  occurred_at timestamptz not null,
  alert_type text not null,
  severity text not null check (severity in ('low','medium','high')),
  metric text,
  current_value double precision,
  baseline_value double precision,
  deviation double precision,
  reason text not null,
  status text not null default 'pending' check (status in ('pending','reviewed','dismissed')),
  review_priority integer check (review_priority >= 0),
  rule_version text,
  reviewed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  check ((status = 'pending' and reviewed_at is null) or
         (status <> 'pending' and reviewed_at is not null)),
  check (reviewed_at is null or reviewed_at >= occurred_at)
);
create index alerts_player_date_idx on public.alerts(player_id, occurred_at desc);
create index alerts_pending_idx on public.alerts(occurred_at desc) where status = 'pending';

create table public.derived_metrics (
  id uuid primary key default gen_random_uuid(),
  source_id uuid not null references public.data_sources(id),
  player_id uuid not null references public.players(id),
  date date not null,
  metric text not null,
  value double precision,
  unit text,
  window_days integer not null default 1 check (window_days > 0),
  window_start date not null,
  window_end date not null,
  available_at timestamptz not null,
  computation_version text not null,
  parameters jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique(player_id, date, metric, window_days, computation_version),
  check (window_start <= window_end and window_end <= date)
);

create function public.statmed_touch_updated_at() returns trigger
language plpgsql set search_path = '' as $$
begin
  new.updated_at = now();
  return new;
end;
$$;
revoke all on function public.statmed_touch_updated_at() from public;

-- Group roles; deployment login roles receive membership separately.
create role statmed_reader nologin;
create role statmed_writer nologin;
grant usage on schema public to statmed_reader, statmed_writer;

do $$
declare t text;
begin
  foreach t in array array['data_sources','players','sessions','player_session_metrics',
    'wellness','availability','injuries','physical_tests','alerts','derived_metrics'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from anon, authenticated, public', t);
    execute format('grant select on public.%I to statmed_reader', t);
    execute format('grant select, insert, update on public.%I to statmed_writer', t);
    execute format('create policy server_read on public.%I for select to statmed_reader using (true)', t);
    execute format('create policy pipeline_read on public.%I for select to statmed_writer using (true)', t);
    execute format('create policy pipeline_insert on public.%I for insert to statmed_writer with check (true)', t);
    execute format('create policy pipeline_update on public.%I for update to statmed_writer using (true) with check (true)', t);
    execute format('create trigger touch_updated_at before update on public.%I for each row execute function public.statmed_touch_updated_at()', t);
    if t <> 'data_sources' then
      execute format('create index %I on public.%I(source_id)', t || '_source_idx', t);
    end if;
  end loop;
end;
$$;
