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
| Pregunta | ¿Este dato se sale de lo habitual **en él**? | ¿Cómo puede responder mañana (dolor muscular, disposición)? |
| Aprende de | Nada (reglas versionadas) | Histórico etiquetado del propio cuestionario |
| Produce | Señales y alertas descriptivas | Nivel estimado + factores explicados |
| Código | `src/features`, `src/monitoring`, `src/alerts` | `src/models`, `src/evaluation` |
| Tabla | `signals`, `alerts` | `model_outputs` |
| API | `/teams/{id}/alerts`, `/alerts/{id}` | `/players/{id}/prediction?type=recovery\|readiness`, `/teams/{id}/predictions` |
| Interfaz | Área **"Seguimiento diario"** | Áreas **"Recuperación prevista"** y **"Disposición prevista"** (separadas) |

El modelo de lesión es solo investigación (`src/models/injury_*.py`, `survival.py`): la
iteración final lo retiró de la inferencia, la API y la interfaz.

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
| Target y conjunto en riesgo | `src/models/dataset.py` | Hecho: k = 1, 3, 7, 14; etiqueta solo observable con actividad subjetiva; tests |
| Validación | `src/evaluation/validation.py` | Hecho: origen móvil temporal (principal) + leave-one-player-out |
| Candidatos | `src/models/candidates.py` | Hecho: 4 baselines, regresión logística, Random Forest, **XGBoost** |
| Evaluación | `src/models/train.py`, `src/evaluation/metrics.py` | Hecho: PR-AUC, ROC-AUC, Brier, matriz de confusión, precisión/recall/F1 al 10 %, IC por jugador |
| Experimento GPS | `train.py · gps_experiment` | Hecho: mismas filas con y sin variables GPS |
| Análisis de errores | `train.py · error_breakdown` | Hecho: por adherencia, histórico, molestias previas, jugador y gravedad |
| Explicabilidad | `train.py` | Hecho: coeficientes (global), **SHAP exacto de XGBoost** (global) y por fila en la inferencia |
| Selección | `train.py · selection_matrix` | Hecho: rendimiento, generalización, estabilidad, coste FP/FN, explicabilidad |
| Puerta de calidad | `train.py · quality_gate` | Hecho, sin cambios desde v1. **No superada** |
| Registro | `models/trained/` (artefacto) + `models/metadata/` (ficha y `current.json`) | Hecho: `injury7d-regresion_logistica-20261123`, no aprobado |
| Inferencia | `src/models/inference.py` (la llama `pipeline.run`) | Hecho y probado: puntuación, percentil, nivel, factores por fila; **solo con modelo aprobado** |
| Salidas | `model_outputs` (Supabase) / `data/models/model_outputs.parquet` | Vacía (modelo no aprobado) |
| API y UI | `/players/{id}/prediction`, bloque del dashboard, área "Predicción del modelo" | Hecho: hoy muestra "No disponible" con el motivo real |

Orden reproducible: `make ml` = `pipeline.run` → `src.models.train` → `pipeline.run`.

## Targets a evaluar

| Target | Estado con SoccerMon |
|---|---|
| `injury_onset_next_1` | 30 positivos: inviable |
| `injury_onset_next_3` | 90 positivos: ningún modelo supera al baseline |
| `injury_onset_next_7` | 210 positivos (principal): mejor modelo ≈ baseline, sin significación |
| `injury_onset_next_14` | 367 positivos: más casos, menos accionable; mismo patrón |
| `time_to_injury` (supervivencia) | Descartado con ~30 eventos; reevaluar con más datos |

No se fija un target definitivo: depende de la calidad y la cantidad de lesiones de la
siguiente fuente (fechas de diagnóstico y alta).

## Modelos

Orden: baselines → regresión logística → Random Forest → **XGBoost**. **Supervivencia / DeepHit** solo si hay eventos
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
