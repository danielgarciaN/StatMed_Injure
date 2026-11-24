-- Iteración 6.
-- 1) Nuevo modelo de producto "Disposición prevista" (model_type = 'readiness').
alter table public.model_outputs drop constraint if exists model_outputs_model_type_check;
alter table public.model_outputs add constraint model_outputs_model_type_check
  check (model_type in ('injury', 'recovery', 'readiness'));

-- 2) Marca de jugador sintético. En la base real siempre es false: los escenarios de
--    validación (DEMO) solo existen en el conjunto local data/demo y nunca se cargan aquí.
alter table public.players
  add column if not exists is_synthetic boolean not null default false;
