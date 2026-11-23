# STATUS

Última actualización: 23-nov-2026 · Rama: `feat/soccermon-pipeline`

## Hecho

| Fase | Estado | Dónde |
|---|---|---|
| 0 · Auditoría | Hecho | [docs/audit.md](docs/audit.md) |
| 1 · Limpieza del repo | Hecho | Estructura `src/ pipeline/ data/ notebooks/ docs/` |
| 3–7 · SoccerMon → Bronze → Silver → Gold | Hecho | [docs/data/datos.md](docs/data/datos.md) |
| 4 · EDA | Hecho | `notebooks/01_eda` |
| 8–9 · Features, señales y alertas | Hecho | [features_y_senales.md](docs/methodology/features_y_senales.md), `notebooks/02_features` |
| 10–13 · Target, baselines, modelos, evaluación, explicabilidad | Hecho | [modelado.md](docs/models/modelado.md), `notebooks/03_models` |
| Umbrales de fisio contrastados | Hecho | [umbrales_fisio.md](docs/methodology/umbrales_fisio.md) |
| 14 · Supabase + FastAPI | Hecho | `supabase/migrations`, `backend/` |
| 15 · Frontend conectado a datos reales | Hecho (tipografía Inter + Source Serif 4) | `frontend/` |
| 17 · Documentación y entregas 02/03/04 | Hecho | [docs/entregas/](docs/entregas/) |

## Pendiente

- **16 · Validación con el fisioterapeuta** (sesión sin explicar el diseño).
- Integrar en la app la señal "molestia reciente" (≤ 14 días rojo, 15–60 ámbar) y las bandas
  P75/P90 de carga (propuesta en `umbrales_fisio.md`).
- Opcional: GPS agregado por sesión.

## Acciones de Daniel

- **Vercel:** autorizar el equipo `danielgarcians-projects` para el conector si se quiere
  desplegar desde aquí.
- **Seguridad:** revocar el `SUPABASE_ACCESS_TOKEN` y las contraseñas de la cuenta antigua
  (`.env.old-account`, `.env.local.old-account`; no están en Git).
- **Next.js:** `next build` avisa de una vulnerabilidad conocida en la versión 16.4.2; conviene actualizar.
