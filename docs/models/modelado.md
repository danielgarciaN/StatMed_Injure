# Modelado: diseño, evaluación y decisión

Código: [`src/models/`](../../src/models/), [`src/evaluation/`](../../src/evaluation/).
Resultados: [`models/results/summary.json`](../../models/results/summary.json) y notebook
[`03_models`](../../notebooks/03_models/modelos_y_evaluacion.ipynb).
Reproducir: `python -m src.models.train` (~25 min).

> **Conclusión en una línea:** ningún modelo supera de forma fiable a la regla simple
> "molestia reciente". Gana el baseline y el producto no muestra puntuaciones de modelo.

## 1. Cuatro preguntas antes de entrenar

| Pregunta | Respuesta |
|---|---|
| ¿Quién usa la salida? | Fisioterapeuta / preparador físico |
| ¿Qué decisión toma? | A quién revisar primero y si conviene ajustar la carga |
| ¿Qué se estima? | Si en los próximos días **empieza un episodio de molestias** autorreportadas. La salida al producto sería una **ordenación de prioridad + factores**, nunca una probabilidad de lesión |
| ¿Con cuánta antelación? | 7 días (principal); 1 y 3 días como contraste |

Tipo de problema: clasificación binaria muy desbalanceada, usada para **ordenar**.

## 2. Unidad, momento de uso y target

- Fila = jugadora-día. La predicción se hace **al cierre del día *t* con datos ≤ *t***.
- Target `injury_onset_next_k`: 1 si empieza un episodio en (*t*, *t+k*].
- Disponibilidad real de cada dato: la carga se reporta tras cada sesión y el bienestar una
  vez al día; ambos están al cierre del día *t*. Como el artículo no fija la hora del
  cuestionario, se probó la **variante conservadora** (bienestar con 1 día de retraso): no
  cambia los resultados (§6).

| Horizonte | Filas | Positivos | Prevalencia | Jugadoras con positivos |
|---|---|---|---|---|
| 1 día | 23.872 | 30 | 0,13 % | 10 |
| 3 días | 23.772 | 90 | 0,38 % | 10 |
| **7 días** | **23.572** | **210** | **0,89 %** | **10** |

Solo hay **30 inicios de episodio utilizables** (203 de los 210 positivos son del Equipo A).
Por eso: k = 7 como principal; k = 1 es inviable; **survival (Cox/DeepHit) se descarta**:
con ~30 eventos no hay base estadística y sería copiar el artículo sin poder sostenerlo.

## 3. Control de leakage (cada punto tiene un test en `tests/test_leakage.py`)

| Riesgo | Control |
|---|---|
| Predecir lo que ya ocurre | **Conjunto en riesgo**: se excluyen los días dentro de un episodio |
| Columnas consecuencia de la lesión | Zona, severidad, id de episodio y reportes no son variables |
| Historial que mira al futuro | `past_injury_count` y similares solo cuentan lo anterior a *t* |
| Ventanas que incluyen el futuro | Todas terminan en *t*; test: alterar datos futuros no cambia ninguna feature pasada; calcular con el histórico truncado da lo mismo |
| Estadísticos con todo el histórico | El valor habitual usa solo los 28 días previos |
| Escalado/imputación fuera del fold | Van dentro del `Pipeline` de scikit-learn (se ajustan solo con train) |
| Target cruzando train/test | **Purga**: se quitan de train los últimos 7 días antes del corte |
| Mismo episodio/jugadora en train y test | Validación temporal por bloques y leave-one-player-out |
| Inicios no observados | Episodios en los primeros 14 días de la jugadora no cuentan como positivos; se descartan sus primeros 28 días |
| Futuro no observado | Filas sin los 7 días siguientes observados se descartan (censura), no se asumen 0 |
| Variables de calendario | No hay mes, temporada ni fecha entre las variables |
| Etiqueta no observable | Solo días dentro del periodo de actividad **subjetiva**: sin cuestionario no se puede registrar una molestia (jugadores solo GPS y días GPS fuera de ese periodo quedan fuera) |

## 4. Variables de entrada (22)

Elegidas con el EDA, no "todas las del artículo": carga (día, 7 d, media 28 d, ACWR,
monotonía, carga frente a lo habitual, sesiones, días sin sesión), bienestar (media 7 d de
los 7 indicadores y cambio frente a lo habitual de fatiga, dolor muscular y disposición),
adherencia (cuestionarios sin responder) e historial (episodios previos, días desde la
última molestia, días con molestia en 4 semanas). No se usan GPS (no están en esta fase).

## 5. Validación, candidatos, resultados y decisión

Las tablas completas y actualizadas (con XGBoost, datos GPS, matriz de confusión,
análisis de errores y selección multicriterio) están en la
**[Entrega 03](../entregas/03_machine_learning.md)**, que es la fuente única de
resultados. Resumen:

- **Validación:** temporal con origen móvil (principal) y leave-one-player-out
  (generalización); IC 95 % por bootstrap de jugadores; purga de 7 días.
- **Candidatos:** 4 baselines (prevalencia, molestia reciente, regla de monitorización,
  ACWR) y 3 modelos (regresión logística, Random Forest, XGBoost).
- **Resultado (k = 7):** la regresión logística es el mejor modelo (PR-AUC 0,065 temporal /
  0,128 por jugador) frente al baseline "molestia reciente" (0,062 / 0,104), pero el IC 95 %
  de la diferencia incluye el 0 en las dos validaciones.
- **Puerta de calidad:** no superada → el modelo queda **registrado y no aprobado**
  ([model card](model_card.md)). En la iteración final el modelo de lesión se retiró de la
  aplicación ([injury_final_results.md](injury_final_results.md)).
- **Carga y bienestar** sin historial de molestias apenas superan la prevalencia; el GPS
  añade un indicio (por jugador, 0,300 → 0,323) que no se puede confirmar con validación
  temporal (7 positivos en el periodo con GPS).

Arquitectura del flujo ML (registro, inferencia, API): [ml_pipeline.md](ml_pipeline.md).

## 6. Limitaciones

30 inicios en 10 jugadoras; molestias autorreportadas, no diagnósticos; sesgo de adherencia
(el día del inicio hay cuestionario el 95 % de las veces); una cohorte; sin GPS. El artículo
de referencia (DeepHit) usa informes de lesión no públicos y variables GPS: **no intentamos
reproducir sus resultados** y no son comparables.

## 7. Qué haría falta para que un modelo tenga sentido

Lesiones diagnosticadas con fecha de alta, más eventos (más temporadas/equipos), carga
externa (GPS agregado por sesión) y adherencia alta y homogénea al cuestionario.
