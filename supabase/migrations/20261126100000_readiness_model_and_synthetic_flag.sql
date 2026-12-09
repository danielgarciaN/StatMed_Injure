-- Iteración 6.
-- 1) Nuevo modelo de producto "Disposición prevista" (model_type = 'readiness').
alter table public.model_outputs drop constraint if exists model_outputs_model_type_check;
alter table public.model_outputs add constraint model_outputs_model_type_check
  check (model_type in ('injury', 'recovery', 'readiness'));

-- 2) Marca de perfil sintético de validación (prueba con fisioterapeuta). Se muestran en la
--    app como un jugador más, pero quedan identificados y nunca entran en los modelos.
alter table public.players
  add column if not exists is_synthetic boolean not null default false;
