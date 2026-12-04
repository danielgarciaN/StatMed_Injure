# Linaje de las métricas: de la pantalla a la fuente

Para cada dato que ve el staff: en qué campo de la API llega, de qué columna sale y cómo
se calcula. **El frontend solo formatea**: no calcula referencias, ventanas, señales,
alertas ni riesgo. Todo eso ocurre en el pipeline (Python) o en el servicio de la API.

```
Bronze (zip original) → Silver (limpio) → Gold (jugador-día) → features → señales → alertas
                                                                       ↘ model_outputs (vacía)
→ Supabase / data/ → FastAPI → Next.js
```

## Carga

| Pantalla | API | Feature / Gold | Cálculo | Silver | Bronze |
|---|---|---|---|---|---|
| Carga 7 días / Carga semanal | `load.load_7d.value` | `load_7d_sum` | Suma de `daily_load` de los 7 últimos días (incluye hoy; ventana completa obligatoria) | `sessions.srpe` | `training-load/session.json`: `rpe` × `duration` |
| … habitual | `load.load_7d.usual` | `load_7d_usual` | Media de sus sumas semanales previas (12 semanas, desplazadas 7 días; mínimo 28 días) | — | — |
| Carga del día | serie `daily_load` | `player_days.daily_load` | Suma de RPE × minutos de sus sesiones del día; 0 sin sesión | `sessions.rpe`, `duration_min` | `session.json` |
| Carga 28 días | `load.load_28d_sum` | `load_28d_sum` | Suma de 28 días | idem | idem |
| Carga reciente / habitual | `load.acwr` | `acwr` | `atl_7d / ctl_28d` (nulo si 28 d = 0). Contexto, no alerta | idem | idem |
| Sesiones / minutos / RPE 7 días | `load.sessions_7d`, `minutes_7d`, `rpe_mean_7d` | idem | Suma / suma / media ponderada en 7 días | idem | idem |
| Zonas alta y muy alta del equipo | `series.load_7d_team_reference` | `pipeline_run.catalog.team_references` | P75 y P90 de `load_7d_sum` del equipo | — | — |

## Bienestar (fatiga, ánimo, disposición, sueño, dolor muscular, estrés)

| Pantalla | API | Feature / Gold | Cálculo | Silver | Bronze |
|---|---|---|---|---|---|
| Valor de hoy (p. ej. Fatiga 3,0) | `wellness[].value` | `player_days.fatigue` | Respuesta del día (nulo si no respondió; nunca 0) | `wellness.fatigue` | `wellness/fatigue.csv` (ancho → largo) |
| Habitual | `wellness[].usual` | `fatigue_usual` | Media de sus **28 días anteriores, sin hoy**; mínimo 10 respuestas | — | — |
| Rango habitual | `usual_low`–`usual_high` | `fatigue_usual_std` | Habitual ± 1 variación personal (con suelo mínimo) | — | — |
| Media 7 días / tendencia | `recent_mean`, `trend` | `fatigue_7d_mean` | Media de 7 días (mín. 3 respuestas); tendencia = media 7 d frente a habitual | — | — |
| "Por debajo de su rango habitual" | `status` | `fatigue_z` | Estado calculado en la API a partir de valor y rango | — | — |

## Registro de cuestionarios

| Pantalla | API | Feature | Cálculo | Gold | Bronze |
|---|---|---|---|---|---|
| "6 de 7 días" | `questionnaire.completed` / `.expected` | `questionnaire_completed_7d` / `questionnaire_expected_7d` | Días con cuestionario en los últimos 7 / días que lleva en el sistema (máx. 7) | `player_days.wellness_reported` | Existe alguna respuesta en `wellness/*.csv` ese día |

## Molestias

| Pantalla | API | Feature / Gold | Cálculo | Silver | Bronze |
|---|---|---|---|---|---|
| Estado: "Molestia leve / importante" | `condition` | `player_days.in_injury_episode`, `injury_max_severity` | Día dentro de un episodio | `injury_reports` | `injury/injury.csv` (`{zona: severidad}`) |
| Episodios de molestias | `injuries.episodes[]` | `injury_episodes` | Reportes separados por ≤ 7 días = mismo episodio | idem | idem |
| "Última molestia hace N días" | señal `recent_complaint` | `days_since_last_injury` | Días desde el último día de episodio, solo pasado | — | — |

## Señales, alertas y modelo

| Pantalla | API | Origen | Cálculo |
|---|---|---|---|
| Cambio detectado (señal) | `alert.signals[]` | `signals` (pipeline) | Reglas versionadas de `src/monitoring/config.py` sobre las features |
| Título de la alerta ("Carga + Bienestar") | `alert.title`, `categories` | `alerts` (pipeline) | Categorías de sus señales, en orden fijo |
| Nivel (Revisar / Prioridad) | `alert.level` | `alerts` | Máximo de sus señales; prioridad si 3+ señales principales |
| Estado de la alerta (Pendiente) | `alert.status` | `alert_reviews` (staff) | Sin fila = pendiente |
| Contexto ("Carga 7 días… Cuestionario 7 de 7") | `alert.context` | `alerts` | Solo frases cuyo dato existe |
| Análisis predictivo | `/players/{id}/prediction` | `model_outputs` | Vacía mientras ningún modelo pase la puerta de calidad |
| Tarjetas de modelos (Predicciones) | `/predictions` | catálogo `model_overview` (copia de `models/results/*_summary.json`) | `python -m pipeline.run` |

## Ficha del jugador

| Pantalla | API | Origen | Estado con SoccerMon |
|---|---|---|---|
| Nombre | `player_name` | `players.display_name` o "Jugador " + `player_code` | Código anonimizado (A01…) |
| Foto, posición, dorsal, edad, altura, peso, pierna | `photo_url`, `position_label`, … | `data/reference/player_attributes.csv` (club) | **Vacío**: no se muestra |
| Última sesión / actualización | `last_session_date`, `last_update_date` | `days_since_last_session`, `has_session`, `wellness_reported` | Calculado |
| Métricas destacadas | `monitoring_profile.priority_metrics` | `player_monitoring_profiles` o perfil por defecto (`DEFAULT_MONITORING_PROFILE`) | Perfil por defecto |
