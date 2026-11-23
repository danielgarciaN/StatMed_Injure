# Entrega 03 · Machine Learning

**Proyecto:** StatMed Injury · **Autor:** Daniel García Nilo · TFM Data Science / IA (Evolve)

> **En una frase:** se diseñó y evaluó con rigor un experimento para anticipar el inicio de
> molestias a 7 días. **Ningún modelo supera de forma fiable a una regla simple ("molestia
> reciente")**, así que el producto no muestra probabilidades de lesión. Ese resultado
> negativo, bien medido, es la conclusión principal, y se ha traducido en umbrales de
> revisión útiles para el fisioterapeuta.

---

## 1. Planteamiento: qué decisión apoya

| Pregunta | Respuesta |
|---|---|
| Usuario | Fisioterapeuta / preparador físico |
| Decisión | A quién revisar primero y si ajustar la carga |
| Qué se estima | ¿**Empieza un episodio de molestias** en los próximos *k* días? |
| Cuándo | Al cierre del día *t*, con datos ≤ *t* |
| Salida prevista | Orden de prioridad + factores. **Nunca** "esta jugadora se va a lesionar" |

Tipo: clasificación binaria muy desbalanceada, usada para **ordenar**.

## 2. Target y tamaño real del problema

| Horizonte | Filas | Positivos | Prevalencia |
|---|---|---|---|
| 1 día | 23.872 | 30 | 0,13 % |
| 3 días | 23.772 | 90 | 0,38 % |
| **7 días (principal)** | **23.572** | **210** | **0,89 %** |

Solo **30 inicios de episodio utilizables**, en 10 jugadoras (203 de 210 positivos en el
Equipo A). Consecuencias:

- *k* = 7 como horizonte principal (con *k* = 1 no hay casos suficientes).
- **Survival / DeepHit se descarta**: con ~30 eventos no hay base estadística, y el artículo
  de referencia usó informes de lesión no públicos. Copiarlo sería no poder defenderlo.

## 3. Control de leakage (cada punto tiene su test)

| Riesgo | Control |
|---|---|
| Predecir lo que ya ocurre | Se excluyen los días dentro de un episodio |
| Variables que son consecuencia de la lesión | Zona, severidad e id de episodio no son variables |
| Ventanas que miran al futuro | Todas terminan en *t*; test: alterar el futuro no cambia ninguna feature pasada |
| Escalado fuera del fold | Dentro del `Pipeline` de scikit-learn |
| Target cruzando train/test | Purga de 7 días antes de cada corte |
| Misma jugadora en train y test | Validación leave-one-player-out |
| Futuro no observado | Filas sin los 7 días siguientes se descartan (censura) |
| Calendario | Sin mes ni temporada como variables |

## 4. Variables (22) y candidatos

**Variables**, elegidas con el EDA: carga (día, 7 d, 28 d, ACWR, monotonía, carga frente a
lo habitual, sesiones, días sin sesión), bienestar (medias de 7 días y cambio frente a lo
habitual), adherencia e historial de molestias.

| Tipo | Candidato |
|---|---|
| Baseline | Prevalencia (azar informado) |
| Baseline | **Molestia reciente** (más prioridad cuanto más reciente la última molestia) |
| Baseline | Regla de monitorización del producto (nº de señales en 3 días) |
| Baseline | Carga (ACWR) |
| Modelo | Regresión logística (`class_weight="balanced"`, C = 0,1) |
| Modelo | Random Forest (300 árboles, hojas ≥ 25) |
| Modelo | Gradient boosting (`HistGradientBoosting`) |

Mismas filas, variables, particiones y métricas para todos: solo cambia el modelo.

## 5. Validación y métricas

- **Temporal (origen móvil)**: entrenar hasta jun-2020 / dic-2020 / jun-2021, evaluar el
  semestre siguiente. Es el uso real.
- **Leave-one-player-out**: generalizar a una jugadora nunca vista.
- **IC 95 % por bootstrap de jugadoras** (las filas de una jugadora no son independientes).
- Métrica principal **PR-AUC** (referencia = prevalencia); además ROC-AUC, Brier, y
  precisión/recall revisando el 10 % de jugadora-días con mayor puntuación. **No se usa accuracy**
  (un modelo que dice siempre "no" acertaría el 99,1 %).

## 6. Resultados (k = 7, fuera de entrenamiento)

| Candidato | PR-AUC temporal [IC 95 %] | PR-AUC por jugadora [IC 95 %] | ROC-AUC temporal |
|---|---|---|---|
| Baseline · prevalencia | 0,009 [0,002–0,022] | 0,005 [0,002–0,011] | 0,59 |
| **Baseline · molestia reciente** | **0,062 [0,009–0,156]** | **0,104 [0,040–0,159]** | **0,86** |
| Baseline · regla de monitorización | 0,007 [0,002–0,013] | 0,009 [0,003–0,017] | 0,48 |
| Baseline · ACWR | 0,006 [0,002–0,011] | 0,009 [0,003–0,022] | 0,49 |
| Regresión logística | 0,068 [0,006–0,198] | 0,129 [0,036–0,214] | 0,84 |
| Random Forest | 0,051 [0,007–0,142] | 0,061 [0,023–0,114] | 0,83 |
| Gradient boosting | 0,031 [0,006–0,107] | 0,061 [0,022–0,134] | 0,71 |

![Curvas PR temporal](../models/img/pr_curves_rolling_origin.png)

**Lectura:**

1. "Molestia reciente" multiplica por 7–12 la prevalencia.
2. La regresión logística queda algo por encima, pero el **IC 95 % de la diferencia incluye
   el 0** en las dos validaciones ([−0,013, +0,062] y [−0,036, +0,108]).
3. **ACWR y la regla de monitorización no ordenan mejor que el azar** (ROC ≈ 0,5).

### ¿De dónde sale la señal? (sensibilidad, regresión logística)

| Variante | PR-AUC temporal | Por jugadora |
|---|---|---|
| Todas las variables | 0,068 | 0,129 |
| **Solo historial de molestias (3 variables)** | **0,067** | **0,139** |
| Sin historial (solo carga + bienestar) | 0,022 | 0,042 |
| Bienestar con 1 día de retraso | 0,071 | 0,125 |

**Carga y bienestar no aportan señal predictiva en estos datos.** Lo que ordena es quién ha
tenido molestias antes. El modelo señala **personas**, no **momentos**.

## 7. Selección y puerta de calidad

Matriz ponderada (rendimiento 40 %, explicabilidad 30 %, coste de predicción 15 %, coste de
reentrenamiento 15 %): **gana el baseline "molestia reciente" (3,60)** por delante de la
regresión logística (3,55), Random Forest (2,40) y boosting (2,15).

**Puerta de calidad:** un modelo solo llega al producto si su ventaja sobre el mejor baseline
es significativa en **las dos** validaciones. Ninguno la pasa → `shown_in_product = false`.
La sección *Model insights* de la app explica este resultado en lugar de mostrar puntuaciones.

## 8. Explicabilidad

Coeficientes de la regresión logística (variables estandarizadas) e importancia por
permutación del Random Forest. No se añade SHAP: con modelos que no superan al baseline no
aporta y añade una dependencia pesada. Los coeficientes principales son de exposición
reciente, indicadores de dato ausente e historial; el único de bienestar con peso (calidad
del sueño) tiene signo contraintuitivo → el modelo capta *quién y cuándo reporta*, no fisiología.

## 9. De ML a criterio de fisio: umbrales de revisión contrastados

Como el modelo no supera a la regla simple, la pregunta útil para el staff es: **¿qué números
concretos justifican revisar a una jugadora?** Se probaron 21 umbrales de la práctica de
fisioterapia y la literatura (ACWR > 1,5, subida semanal > 15 %, monotonía > 2, 7 días sin
descanso, sueño < 7 h, disposición ≤ 5/10…) midiendo su **riesgo relativo** con IC por
bootstrap de jugadoras. Documento completo: [umbrales_fisio.md](../methodology/umbrales_fisio.md).

![Riesgo relativo por umbral](../methodology/img/umbrales_riesgo_relativo.png)

| Días desde la última molestia | Inicio de nueva molestia en 7 días |
|---|---|
| Nunca ha reportado | 0,2 % |
| **1–14 días** | **17–21 %** |
| 15–60 días | 3–5 % |
| Más de 60 días | 0,7 % |

- **Sólido:** molestia en las últimas 4 semanas (RR 23 [10–63]).
- **Indicio:** disposición ≤ 5/10 (RR 3,0 [0,9–7,3]), monotonía > 2 y strain alto (RR ≈ 1,8).
- **No se sostiene aquí:** ACWR > 1,5 (RR 1,0), subida semanal > 15 % (0,9), carga alta del equipo (1,0).

Propuesta resultante, ya **integrada en la app (reglas v2)**: **rojo** = molestia en los
últimos 14 días; 15–60 días "en seguimiento"; disposición ≤ 5 como señal acompañante; la
**carga** como zonas de referencia (P75/P90 del equipo) en las gráficas, no como alerta de riesgo.

## 10. Limitaciones y qué haría falta

30 inicios en 10 jugadoras; molestias autorreportadas; sesgo de adherencia; una cohorte; sin
GPS. Para que un modelo tuviera sentido harían falta lesiones diagnosticadas con fecha de
alta, más temporadas y equipos, carga externa (GPS) y adherencia alta al cuestionario.

**Reproducir:** `python -m src.models.train` (~25 min) y `python -m src.evaluation.thresholds`
(~1 min). Resultados en [`models/results/`](../../models/results/); lectura guiada en el
notebook [`03_models`](../../notebooks/03_models/modelos_y_evaluacion.ipynb); detalle en
[modelado.md](../models/modelado.md).
