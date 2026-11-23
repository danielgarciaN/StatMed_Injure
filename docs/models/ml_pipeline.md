# Machine Learning: objetivo de investigación y arquitectura

## Objetivo

> Estudiar si el histórico de monitorización permite estimar un **aumento del riesgo de
> lesión** dentro de un horizonte futuro.

Es una **pregunta de investigación**, no una promesa. El primer experimento
([modelado.md](modelado.md)) dio una respuesta negativa honesta: con los datos públicos de
SoccerMon (30 inicios de episodio utilizables), ningún modelo supera a la regla "molestia
reciente". La arquitectura queda preparada para repetir el estudio con más datos.

## Dos sistemas que no se mezclan

| | Monitorización estadística | Modelo de ML |
|---|---|---|
| Pregunta | ¿Este dato se sale de lo habitual **en él**? | ¿Se parece este momento a los que precedieron lesiones de otros? |
| Aprende de | Nada (reglas versionadas) | Histórico etiquetado con lesiones |
| Produce | Señales y alertas descriptivas | Nivel estimado + factores explicados |
| Código | `src/features`, `src/monitoring`, `src/alerts` | `src/models`, `src/evaluation` |
| Tabla | `signals`, `alerts` | `model_outputs` |
| API | `/teams/{id}/alerts`, `/alerts/{id}` | `/players/{id}/prediction`, `/model-insights` |
| Interfaz | Área **"Seguimiento diario"** | Área **"Modelo"** (separada) |

## Flujo

```mermaid
flowchart LR
    G[Gold jugador-día] --> F[Features ≤ t]
    F --> S[Partición cronológica<br/>+ leave-one-player-out]
    S --> T[Entrenamiento]
    T --> E[Evaluación vs baselines<br/>PR-AUC, IC por jugador]
    E --> X[Explicabilidad]
    E --> Q{Puerta de calidad}
    Q -- no --> N[model_outputs vacía<br/>UI: No disponible todavía]
    Q -- sí --> A[Artefacto] --> I[Inferencia diaria] --> O[model_outputs] --> API --> UI
```

| Paso | Dónde | Estado |
|---|---|---|
| Target y conjunto en riesgo | `src/models/dataset.py` | Hecho: k = 1, 3, 7 días; anti-leakage con tests |
| Validación | `src/evaluation/validation.py` | Hecho: origen móvil temporal + leave-one-player-out |
| Candidatos | `src/models/candidates.py` | Hecho: 4 baselines, regresión logística, Random Forest, gradient boosting |
| Evaluación | `src/evaluation/metrics.py` | Hecho: PR-AUC, ROC-AUC, Brier, recall al 10 %, IC por bootstrap de jugadores |
| Explicabilidad | `src/models/train.py` | Hecho a nivel global (coeficientes, permutación). Por fila: pendiente (SHAP) |
| Puerta de calidad | `src/models/train.py` | Hecho: mejora significativa frente al mejor baseline en las dos validaciones |
| Artefacto | `models/artifacts/` | No se guarda (ningún modelo aprobado) |
| Inferencia | `src/models/inference.py` | Hecho el esqueleto: tabla vacía con esquema y estado del modelo |
| Salidas | `model_outputs` (Supabase) | Tabla creada (migración v3); vacía |
| API y UI | `/players/{id}/prediction`, sección "Análisis predictivo" | Hecho: "No disponible todavía" con el motivo real |

## Targets a evaluar

| Target | Estado con SoccerMon |
|---|---|
| `injury_onset_next_1` | 30 positivos: inviable |
| `injury_onset_next_3` | 90 positivos: ningún modelo supera al baseline |
| `injury_onset_next_7` | 210 positivos (principal): ningún modelo supera al baseline |
| `time_to_injury` (supervivencia) | Descartado con ~30 eventos; reevaluar con más datos |

No se fija un target definitivo: depende de la calidad y la cantidad de lesiones de la
siguiente fuente (fechas de diagnóstico y alta).

## Modelos

Orden: baselines → regresión logística → Random Forest → gradient boosting. Hoy el boosting
es `HistGradientBoosting` de scikit-learn, de la misma familia que **XGBoost**; se cambiará a
XGBoost solo si aporta algo medible. **Supervivencia / DeepHit** solo si hay eventos
suficientes y mejora a los anteriores; no se usa porque aparezca en un artículo.

## Qué mostrará el perfil cuando haya un modelo aprobado

Nivel estimado (Elevado / Habitual), horizonte ("próximos 7 días"), fecha de la última
actualización y **factores asociados** de la explicación real de esa fila (p. ej. SHAP).
Nunca una probabilidad de lesión ni factores escritos a mano.

## Pendiente antes de entrenar modelos reales

1. Más eventos: lesiones diagnosticadas con fecha de alta (otro club o más temporadas).
2. GPS agregado por sesión (carga externa).
3. Explicación por fila (SHAP) y guardado del artefacto aprobado.
4. Inferencia programada que escriba `model_outputs` cada día.
5. Recalibrar la puerta de calidad con el nuevo volumen de datos.
