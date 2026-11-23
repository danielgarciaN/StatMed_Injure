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

## 4. Variables de entrada (22)

Elegidas con el EDA, no "todas las del artículo": carga (día, 7 d, media 28 d, ACWR,
monotonía, carga frente a lo habitual, sesiones, días sin sesión), bienestar (media 7 d de
los 7 indicadores y cambio frente a lo habitual de fatiga, dolor muscular y disposición),
adherencia (cuestionarios sin responder) e historial (episodios previos, días desde la
última molestia, días con molestia en 4 semanas). No se usan GPS (no están en esta fase).

## 5. Validación, candidatos y métricas

**Validación** (sin partición aleatoria):
- **Temporal, origen móvil**: entrenar hasta jun-2020 / dic-2020 / jun-2021 y evaluar en el
  semestre siguiente. Es el escenario real de uso.
- **Leave-one-player-out**: evaluar en una jugadora nunca vista.
- **IC 95 % por bootstrap de jugadoras** (1.000 remuestreos): las filas de una jugadora no
  son independientes.

**Candidatos** (entre ellos solo cambia el modelo; mismas filas, variables, particiones y métricas):

| Tipo | Candidato | Qué hace |
|---|---|---|
| Baseline | Prevalencia | Misma probabilidad para todas |
| Baseline | Molestia reciente | Más puntuación cuanto más reciente su última molestia |
| Baseline | Regla de monitorización | Nº de señales de bienestar/carga del producto en 3 días |
| Baseline | Carga (ACWR) | Relación carga reciente / habitual |
| Modelo | Regresión logística | `class_weight="balanced"`, C = 0,1 |
| Modelo | Random Forest | 300 árboles, hojas ≥ 25 |
| Modelo | Gradient boosting | `HistGradientBoosting` de scikit-learn (sin dependencias extra; admite nulos) |

**Métricas**: PR-AUC (principal; su referencia es la prevalencia), ROC-AUC, Brier,
precisión/recall/F1/lift **revisando el 10 % de jugadora-días con mayor puntuación**, y coste
(no detectar un inicio = 10 × una revisión innecesaria). No se usa accuracy.

## 6. Resultados fuera de entrenamiento (k = 7)

| Candidato | PR-AUC temporal [IC 95 %] | PR-AUC por jugadora [IC 95 %] | ROC-AUC temporal | Recall al 10 % (temporal) | Diferencia vs mejor baseline, IC 95 % (temporal / por jugadora) |
|---|---|---|---|---|---|
| Baseline · prevalencia | 0,009 [0,002–0,022] | 0,005 [0,002–0,011] | 0,59 | 47 % | — |
| **Baseline · molestia reciente** | **0,062 [0,009–0,156]** | **0,104 [0,040–0,159]** | 0,86 | 53 % | referencia |
| Baseline · regla de monitorización | 0,007 [0,002–0,013] | 0,009 [0,003–0,017] | 0,48 | 11 % | — |
| Baseline · carga (ACWR) | 0,006 [0,002–0,011] | 0,009 [0,003–0,022] | 0,49 | 2 % | — |
| Regresión logística | 0,068 [0,006–0,198] | 0,129 [0,036–0,214] | 0,84 | 55 % | [−0,013, +0,062] / [−0,036, +0,108] |
| Random Forest | 0,051 [0,007–0,142] | 0,061 [0,023–0,114] | 0,83 | 47 % | [−0,039, +0,050] / [−0,075, +0,005] |
| Gradient boosting | 0,031 [0,006–0,107] | 0,061 [0,022–0,134] | 0,71 | 37 % | [−0,105, +0,037] / [−0,093, +0,038] |

Lectura:

- "Molestia reciente" multiplica por 7–12 la prevalencia: quien reportó hace poco, repite.
- La regresión logística queda algo por encima, pero **el intervalo de la diferencia incluye
  el 0 en las dos validaciones**. No hay evidencia de mejora.
- Random Forest y boosting no mejoran al baseline (y son menos explicables).
- La **regla de monitorización y el ACWR no ordenan mejor que el azar** (ROC ≈ 0,5).
- Con k = 3 ningún modelo supera al baseline (0,024 frente a 0,018–0,019).
- Brier: los modelos con `class_weight` inflan las probabilidades; otra razón para no
  enseñar probabilidades.

![Curvas PR temporal](img/pr_curves_rolling_origin.png)
![Curvas PR por jugadora](img/pr_curves_leave_one_player_out.png)

### Sensibilidad (PR-AUC de la regresión logística)

| Variante | Temporal | Por jugadora |
|---|---|---|
| Todas las variables | 0,068 | 0,129 |
| Bienestar con 1 día de retraso | 0,071 | 0,125 |
| **Solo historial de molestias (3 variables)** | **0,067** | **0,139** |
| Sin historial de molestias (carga + bienestar) | 0,022 | 0,042 |

**Carga y bienestar no aportan señal predictiva en estos datos.** Lo único que ordena es
quién ha reportado antes, que es justo lo que ya hace el baseline. Y no había fuga por el
momento del cuestionario.

### Análisis de errores (revisando el 10 % con mayor puntuación)

| | Inicios evaluados | Con algún aviso en los 7 días previos | Falsos avisos (días) | % de falsos avisos en solo 3 jugadoras |
|---|---|---|---|---|
| Baseline molestia reciente (temporal) | 18 | 10 | 1.990 | 45 % |
| Regresión logística (temporal) | 18 | 15 | 1.990 | 33 % |
| Baseline molestia reciente (por jugadora) | 26 | 16 | 2.217 | 38 % |
| Regresión logística (por jugadora) | 26 | 21 | 2.244 | 38 % |

Para captar 10–15 inicios hay que revisar ~2.000 jugadora-días, y los avisos se concentran
en las pocas jugadoras que ya habían reportado: el modelo señala **personas**, no **momentos**.
Los inicios no captados son primeras molestias de jugadoras sin historial.

### Explicabilidad

Se usan los **coeficientes de la regresión logística** (variables estandarizadas) y la
**importancia por permutación** del Random Forest en el último periodo de test. No se añade
SHAP: con modelos que no superan al baseline no aporta, y evita una dependencia pesada.
Los coeficientes mayores son de exposición reciente (llevar días sin sesión baja la
puntuación), de indicadores de dato ausente y de historial. Entre los de bienestar solo
destaca la calidad del sueño, y con signo contraintuitivo (mejor sueño → más puntuación):
indicio de que el modelo capta patrones de quién y cuándo reporta más que fisiología.

## 7. Selección (matriz 1–4 ponderada)

Pesos: rendimiento 40 %, explicabilidad 30 %, coste de predicción 15 %, coste de reentrenamiento 15 %.

| Candidato | Rendimiento | Explicabilidad | Coste predicción | Coste reentreno | **Total** |
|---|---|---|---|---|---|
| **Baseline · molestia reciente** | 3 | 4 | 4 | 4 | **3,60** |
| Regresión logística | 4 | 3 | 4 | 3 | 3,55 |
| Baseline · regla de monitorización | 2 | 4 | 4 | 4 | 3,20 |
| Baseline · prevalencia / ACWR | 1 | 4 | 4 | 4 | 2,80 |
| Random Forest | 3 | 2 | 2 | 2 | 2,40 |
| Gradient boosting | 2 | 2 | 3 | 2 | 2,15 |

Con resultados estadísticamente indistinguibles, gana el más simple (navaja de Ockham).

## 8. Decisión y uso en el producto

**Puerta de calidad:** un modelo solo sale al producto si el IC 95 % de su diferencia de
PR-AUC frente al mejor baseline queda por encima de 0 **en las dos validaciones**. Ninguno
la supera (`shown_in_product = false`).

- El producto **no muestra puntuaciones ni probabilidades de modelo**.
- La sección *Model insights* enseña este resultado con sus cautelas (lo sirve
  `/api/v1/model-insights`).
- Lo aprovechable ya está en la monitorización: el historial reciente de molestias aparece
  como contexto en las alertas y en la ficha.
- ¿Suficiente para el MVP? Sí: el MVP es la monitorización explicable; el ML queda como
  experimento evaluado y documentado.

## 9. Limitaciones

30 inicios en 10 jugadoras; molestias autorreportadas, no diagnósticos; sesgo de adherencia
(el día del inicio hay cuestionario el 95 % de las veces); una cohorte; sin GPS. El artículo
de referencia (DeepHit) usa informes de lesión no públicos y variables GPS: **no intentamos
reproducir sus resultados** y no son comparables.

## 10. Qué haría falta para que un modelo tenga sentido

Lesiones diagnosticadas con fecha de alta, más eventos (más temporadas/equipos), carga
externa (GPS agregado por sesión) y adherencia alta y homogénea al cuestionario.
