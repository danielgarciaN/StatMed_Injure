# STATUS

Última actualización: 16-nov-2026 · Rama: `feat/soccermon-pipeline`

## Fase actual

**Fase 1 — Limpieza/organización** (en curso), en paralelo con el EDA de SoccerMon.

## Hecho

- **Fase 0 · Auditoría** → [docs/audit.md](docs/audit.md). Sin secretos en el historial de Git.
- `data/raw/subjective.zip` copiado (ignorado por Git).
- Registro de decisiones iniciado → [docs/decisions.md](docs/decisions.md).

## Pendiente

Fases 1–13 del plan (limpieza, infraestructura, Bronze, EDA, Silver/Gold, features,
señales, ML, carga + API, frontend, despliegue, documentación, revisión final).

## Bloqueos / acciones de Daniel

- **Vercel:** autorizar el equipo `danielgarcians-projects` para el conector (enlace de
  un solo uso que se genera al llegar al despliegue).
- **Rotación recomendada:** el `SUPABASE_ACCESS_TOKEN` y las contraseñas de base de datos
  de la cuenta antigua siguen en `.env`/`.env.local` locales (no en Git). Revocarlos.
- `gh` no está instalado; se usa `git` directamente.

## Decisiones tomadas

Ver [docs/decisions.md](docs/decisions.md) (D1–D10, A1–A3).
