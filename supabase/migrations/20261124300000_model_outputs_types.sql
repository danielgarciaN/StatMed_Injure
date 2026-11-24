-- Iteración ML 3: dos tipos de modelo en model_outputs (lesión y recuperación) y cobertura
-- de datos por predicción. Solo se escriben salidas de modelos APROBADOS (puerta v2).
-- La recarga del pipeline vacía y rellena esta tabla (es derivada).

truncate table public.model_outputs;

alter table public.model_outputs
  add column if not exists model_type text not null default 'injury'
    check (model_type in ('injury', 'recovery')),
  add column if not exists model_name text not null default '',
  add column if not exists data_coverage text check (data_coverage in ('high', 'medium', 'low'));

alter table public.model_outputs drop constraint if exists model_outputs_level_check;
alter table public.model_outputs add constraint model_outputs_level_check
  check (level in ('low', 'moderate', 'elevated', 'insufficient_data'));

create index if not exists model_outputs_type_date_idx on public.model_outputs (model_type, date);
