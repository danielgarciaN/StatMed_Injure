# Model cards

## 0. Disposición prevista + GPS · `readiness-gps-low_readiness_next_day-xgboost` — **APPROVED** (en producto desde la iteración 6)

| | |
|---|---|
| Tarea | ¿Marcará mañana el jugador menor disposición para entrenar de lo habitual para él? (z(t+1) ≤ −1) |
| Tipo | XGBoost con las 49 variables de recuperación más 15 GPS (carga del día y de 7 días) |
| Ámbito | Solo días con cuestionario y sesión GPS (junio–diciembre 2020, febrero–noviembre 2021) |
| Aprobación | Adenda prerregistrada (commit `4371b85`), puerta v2 sin cambios: con GPS 0,478 / 0,496 frente a 0,425 / 0,462 sin GPS; IC 95 % de la mejora [+0,02, +0,09] / [+0,01, +0,06] |
| Reevaluación (iteración final) | Tras corregir las sumas GPS de 7 días (día sin registro ≠ 0): 0,474 / 0,503, IC inferior +0,020 / +0,017 → **sigue APPROVED**. Versión `…-20261204` |
| Histórico (walk-forward) | 11 meses: PR-AUC 0,462 frente a 0,142 de la persistencia; gana en 11 de 11 |
| Salida | Normal / Seguimiento / Atención (umbrales de su validación temporal), percentil y factores con valor |
| Limitaciones | Sin GPS no hay estimación; disposición es subjetiva (no es disponibilidad médica); no es una predicción de lesión |

## 1. Recuperación · `recovery-high_soreness_next_day-xgboost` — **APPROVED** (en producto)

| | |
|---|---|
| Tarea | ¿Estará mañana el dolor muscular del jugador por debajo de su rango habitual? (z(t+1) ≤ −1 frente a sus 28 días previos) |
| Tipo | XGBoost (hiperparámetros elegidos con validación interna cronológica), 49 variables: estado de hoy, contexto de 7 días, comparaciones personales, historial |
| Datos | 15.142 jugador-días con cuestionario hoy y mañana; 2.342 positivos (15,5 %); 49 jugadores |
| Rendimiento | PR-AUC 0,386 temporal / 0,399 por jugador frente a 0,273 / 0,278 de la persistencia; IC 95 % de la mejora [+0,08, +0,15] / [+0,10, +0,15]; mejor en los 3 periodos |
| Puerta v2 | C1–C4 cumplidos → APPROVED |
| Salida | Score → percentil → Normal / Seguimiento / Atención (top 25 % / top 10 %); "Datos insuficientes" con cobertura baja; factores TreeSHAP por fila |
| Uso previsto | Anticipar qué jugadores conviene preguntar por su recuperación mañana. No es un diagnóstico ni una probabilidad calibrada |
| Limitaciones | Requiere el cuestionario de hoy; escalas cortas; una cohorte; autorreporte |

| Histórico (walk-forward) | 17 meses, reentrenamiento mensual: PR-AUC 0,416 frente a 0,287 (iteración 5, carga corregida; 0,419 en la iteración 4); gana en 17 de 17 meses. Las salidas históricas las genera ese walk-forward y cada una guarda el resultado real del día siguiente |
| GPS | No mejora de forma demostrable (puerta v2 frente al modelo sin GPS: REJECTED). Disposición + GPS: EXPERIMENTAL |

Los modelos de disposición, fatiga y bienestar también están aprobados y registrados; el
producto muestra solo dolor muscular para no multiplicar alertas.

## 2. Lesión · iteración final — **REJECTED · retirado de la aplicación (decisión B)**

Prerregistro `974cbf5`. Candidato elegido con los cortes 1–2: regresión logística con
imputación causal "último valor ≤ 7 días + mediana personal" (LR-abs-locf). PR-AUC 0,052 /
0,134 frente a 0,062 / 0,104 de "molestia reciente"; IC de la mejora [−0,053, +0,014] /
[−0,027, +0,096] → REJECTED. Ningún candidato cumple C1; Cox, riesgo discreto y DeepHit no
superan a la regla simple en el tiempo. **El modelo de lesión no aparece en la aplicación**;
la investigación se conserva. Detalle: [injury_final_results.md](injury_final_results.md).

## 2b. Lesión · `injury7d-regresion_logistica-v3` — **REJECTED** (iteración 3)

Iteración 3 con features absolutas + personales y ajuste interno: PR-AUC 0,059 / 0,110
frente a 0,062 / 0,104 de la regla "molestia reciente"; IC de la mejora incluye el 0. No
escribe `model_outputs`. Detalle: [injury_forecasting.md](injury_forecasting.md).

## 3. Lesión (iteración 2) · `injury7d-regresion_logistica-20261123`

| | |
|---|---|
| Estado | **Registrado, NO aprobado** (no pasa la puerta de calidad): no genera `model_outputs` |
| Tipo | Regresión logística (`class_weight="balanced"`, C = 0,1), imputación mediana + indicador de nulo + escalado, dentro de un `Pipeline` de scikit-learn |
| Tarea | Ordenar jugador-días según la probabilidad de que **empiece un episodio de molestias en los 7 días siguientes** |
| Target | `injury_onset_next_7` (episodio = reportes de dolor separados por ≤ 7 días; solo inicios observados) |
| Variables | 22: carga interna, bienestar (media 7 d y cambio frente a lo habitual), adherencia e historial de molestias. Lista exacta en `models/metadata/<versión>.json` |
| Datos de entrenamiento | SoccerMon subjetivo, 2 equipos femeninos noruegos, 06-feb-2020 → 24-dic-2021; 23.572 jugador-días, 210 positivos, 50 jugadores (10 con positivos) |
| Validación | Temporal con origen móvil (principal) y leave-one-player-out; IC 95 % por bootstrap de jugadores |
| Rendimiento | PR-AUC 0,065 temporal / 0,128 por jugador (baseline "molestia reciente": 0,062 / 0,104); diferencia no significativa |
| Umbrales de nivel | Elevado = top 10 % de las puntuaciones de validación; moderado = siguiente 15 % (en los metadatos) |
| Explicación por predicción | Coeficiente × valor estandarizado de cada variable en esa fila |
| Artefacto | `models/trained/<versión>.joblib` (fuera de Git; se regenera con `make ml`) |

## Uso previsto

Priorizar a quién revisar, como complemento de la monitorización estadística. **No** es
un diagnóstico, **no** es una probabilidad calibrada de lesión y **no** sustituye al
criterio del fisioterapeuta.

## Limitaciones

- Pocos eventos (210 positivos de ~30 inicios) y concentrados en el equipo A.
- Molestias **autorreportadas**: sin cuestionario no hay etiqueta (sesgo de adherencia).
- El modelo prioriza a **personas con historial**; casi no anticipa primeras molestias.
- Una cohorte (fútbol femenino noruego, 2020–2021, COVID-19): no generalizable sin más.
- Las probabilidades están infladas por `class_weight`: solo se usan para ordenar.

## Consideraciones éticas

Datos anonimizados (CC BY 4.0). El nivel del modelo no debe usarse para decisiones de
selección o contrato. Un nivel "elevado" significa "conviene revisar", nunca "lesionado".

## Cómo se reabriría

El modelo de lesión se retiró de la aplicación (inferencia, API y frontend). Reabrirlo exige
datos nuevos (lesiones diagnosticadas, más clubes o temporadas), un prerregistro nuevo y
volver a integrar su salida en el producto; no basta con cambiar un registro.
