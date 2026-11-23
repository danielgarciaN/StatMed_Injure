-- Reglas 2026.11-v2: señales del semáforo de fisio (docs/methodology/umbrales_fisio.md).
--   recent_complaint  molestia en los últimos 14 días (prioridad)
--   readiness_low     disposición <= 5/10 (acompaña a otras señales; no alerta sola)
-- Solo amplía los valores permitidos: no borra ni modifica datos.

alter table public.signals drop constraint if exists signals_signal_type_check;
alter table public.signals add constraint signals_signal_type_check check (signal_type in (
  'wellness_below_usual',
  'load_above_usual',
  'complaint_reported',
  'illness_reported',
  'recent_complaint',
  'readiness_low'
));
