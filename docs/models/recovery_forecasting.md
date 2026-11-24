# Predicción de recuperación · "¿cómo responderá mañana?"

**Decisión: APPROVED** (puerta v2 prerregistrada). Modelo de producto:
`recovery-high_soreness_next_day-xgboost` — **dolor muscular de mañana por debajo de su
rango habitual**. Código: [`src/models/recovery_targets.py`](../../src/models/recovery_targets.py),
[`src/models/recovery_experiment.py`](../../src/models/recovery_experiment.py) · resultados:
`models/results/recovery_summary.json`, `models/results/profiling.json`.

## Por qué una segunda línea de ML

La lesión tiene ~30 inicios: no da para un modelo fiable. Los cambios de recuperación
ocurren a diario (miles de eventos) y responden a una pregunta útil para el staff:
**"¿cómo puede responder este jugador mañana?"**.

## Definición del target (decidida en el perfilado, antes de entrenar)

Para cada variable (dolor muscular, disposición, fatiga, bienestar medio) se compararon tres
definiciones sobre el cuestionario de **mañana** (sin cuestionario mañana → sin etiqueta):

| Target | Umbral de escala | **Caída personal (z ≤ −1)** | Percentil personal 20 |
|---|---|---|---|
| Dolor muscular alto | 34,7 % | **15,5 %** (2.342 positivos) | 53,0 % |
| Disposición baja | 14,7 % | **11,2 %** (1.694) | 40,3 % |
| Fatiga alta | 16,0 % | **13,5 %** (2.044) | 66,8 % |
| Bienestar bajo | 14,2 % | **11,5 %** (1.732) | 36,6 % |

- **Percentil:** descartado. Con escalas 1–5 hay tantos empates que "su 20 % más bajo"
  incluye su valor habitual (prevalencias del 37–67 %).
- **Umbral de escala:** no es individual y para dolor muscular es demasiado frecuente.
- **Caída personal: elegida.** Es individual, tiene prevalencia útil, positivos en 49 de 49
  jugadores y es estable entre semestres (CV 0,04–0,09). Falta la etiqueta en el 37 % de los
  días por cuestionarios no respondidos.

## Baselines (difíciles de batir)

- **Persistencia:** si hoy ya está por debajo de lo suyo, mañana también.
- **Frecuencia personal:** proporción de días "bajos" en sus 28 días previos.
- **Prevalencia.**

## Resultados (XGBoost; validación temporal / por jugador)

| Target | Mejor baseline | PR-AUC baseline | **PR-AUC XGBoost** | IC 95 % de la mejora (temp. / jugador) | Recall@10 % (modelo vs baseline) | Revisiones por acierto |
|---|---|---|---|---|---|---|
| **Dolor muscular** | persistencia | 0,273 / 0,278 | **0,386 / 0,399** | [+0,08, +0,15] / [+0,10, +0,15] | 0,32 vs 0,29 | 2,09 vs 2,26 |
| Disposición | persistencia | 0,206 / 0,207 | 0,332 / 0,388 | [+0,07, +0,18] / [+0,13, +0,23] | 0,34 vs 0,23 | 2,63 vs 3,86 |
| Fatiga | frecuencia personal | 0,209 / 0,209 | 0,298 / 0,341 | [+0,07, +0,11] / [+0,10, +0,17] | 0,27 vs 0,17 | 2,70 vs 4,25 |
| Bienestar | persistencia | 0,171 / 0,176 | 0,216 / 0,243 | [+0,03, +0,06] / [+0,05, +0,09] | 0,24 vs 0,20 | 3,72 vs 4,44 |

Prevalencias: 15,5 %, 11,2 %, 13,5 %, 11,5 %. XGBoost supera al baseline en los 3 periodos
temporales en los cuatro targets (Random Forest también, con cifras casi idénticas).

**Puerta v2:** C1–C4 cumplidos en los cuatro targets → **APPROVED**.

## ¿Es real? Auditoría de fuga

1. Alterar los datos desde t+1 no cambia ninguna variable de días ≤ t.
2. Con la etiqueta barajada, la PR-AUC cae a 0,154 = la prevalencia (0,155).
3. La ganancia sale del día t: solo con 4 variables de dolor muscular (valor de hoy, z de
   hoy, media 7 días y tendencia) ya se llega a 0,368 frente a 0,273 de la persistencia.

## Features personales (pregunta del proyecto)

| Target (XGBoost) | Solo absolutas | Absolutas + personales |
|---|---|---|
| Dolor muscular | 0,264 / 0,270 | **0,386 / 0,399** |
| Disposición | 0,316 / 0,334 | **0,332 / 0,388** |

**En recuperación, comparar al jugador consigo mismo es decisivo** (en lesión no aportaba).
Un target personal necesita variables personales.

## Elección del modelo de producto

Random Forest y XGBoost rinden igual dentro del ruido (dolor muscular: 0,397 frente a
0,386). Se eligió **XGBoost** porque tiene **SHAP exacto por fila** (TreeSHAP), requisito
del producto para enseñar factores reales. **Esta elección se tomó después de ver los
resultados y por explicabilidad, no por rendimiento.**

SHAP global (dolor muscular): dolor muscular de hoy frente a lo habitual (0,55), carga del
día (0,24), dolor muscular de 7 días (0,20), dolor muscular de hoy (0,18), RPE de hoy (0,13).

## Qué ve el staff

Perfil → "Recuperación prevista · mañana": **Normal / Seguimiento / Atención** (top 25 % y
top 10 % de las puntuaciones de validación), percentil, cobertura de datos (con cobertura
baja: "Datos insuficientes", sin nivel), factores SHAP del día y el histórico de
predicción de 90 días con los días reales por debajo de lo habitual. Dashboard: recuento de
jugadores en Atención / Seguimiento mañana. **No es un diagnóstico.**

## Iteración 5: variables de carga corregidas

Tras corregir la carga (sin dato ≠ 0), el modelo de producto queda en **0,380 / 0,391**
(antes 0,386 / 0,399) frente a 0,273 / 0,278 de la persistencia, con un IC de la mejora
de [+0,08, +0,14]. Sigue APPROVED y los cuatro targets siguen aprobados. Histórico
walk-forward: **0,416 frente a 0,287**, 17 de 17 meses.

## Histórico honesto (walk-forward, iteración 4)

El histórico que ve el staff ya no lo calcula el modelo final, sino un modelo reentrenado
cada mes con datos estrictamente anteriores. Así ninguna predicción pasada ha visto su
respuesta. En 17 meses (agosto de 2020 a diciembre de 2021), la PR-AUC es de **0,419
frente a 0,287** de la persistencia, con un IC de la mejora de [+0,10, +0,16], y gana en
**17 de 17 meses**. Añadir GPS no mejora de forma demostrable (disposición: EXPERIMENTAL).
Detalle: [gps_and_history_experiment.md](gps_and_history_experiment.md).

## Limitaciones

Autorreporte (sin cuestionario mañana no hay etiqueta, y sin cuestionario hoy no hay
predicción); escalas cortas (1–5); el score ordena y no es una probabilidad calibrada;
una cohorte.
