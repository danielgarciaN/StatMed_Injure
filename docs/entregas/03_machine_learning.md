# Entrega 03 · Machine Learning

**Proyecto:** StatMed Injury · **Autor:** Daniel García Nilo · TFM Data Science / IA (Evolve)

> **Resumen.** Se diseñó, entrenó y evaluó un modelo para **ordenar a los jugadores según
> la probabilidad de que empiece un episodio de molestias en los 7 días siguientes**.
> Se compararon 4 baselines con regresión logística, Random Forest y XGBoost, con
> validación temporal y por jugador, sobre el Gold de SoccerMon ampliado con datos GPS. El
> mejor modelo (regresión logística) iguala o mejora ligeramente a la regla simple
> "molestia reciente", pero **la mejora no es estadísticamente significativa**. Por eso
> **no se despliega una predicción operativa**: la aplicación muestra el área de modelo
> con su estado real y el experimento, y el staff sigue apoyándose en la monitorización
> estadística.

Código: [`src/models/`](../../src/models/), [`src/evaluation/`](../../src/evaluation/) ·
Resultados: [`models/results/summary.json`](../../models/results/summary.json) · Lectura
guiada: notebook [`03_models`](../../notebooks/03_models/modelos_y_evaluacion.ipynb) ·
Ficha: [model_card.md](../models/model_card.md) · Arquitectura:
[ml_pipeline.md](../models/ml_pipeline.md). Reproducir: `make ml` (pipeline → entrenamiento →
inferencia; ~25 min).

---

## 1. Qué problema resuelve el modelo

**Usuario:** fisioterapeuta y preparador físico. **Decisión que apoya:** a quién revisar
primero y si conviene ajustar la carga.

El producto tiene **dos capas que no se mezclan**:

| | Monitorización estadística | Machine Learning |
|---|---|---|
| Pregunta | ¿Qué ha cambiado **en este jugador** respecto a su propio histórico? | ¿Se parece su patrón actual a los que **precedieron molestias** en otros jugadores? |
| Método | Reglas versionadas sobre su referencia individual (no aprende) | Modelo entrenado con el histórico etiquetado |
| Salida | Señales y alertas descriptivas ("hay cambios que revisar") | Nivel estimado a 7 días (bajo / moderado / elevado) con factores |
| En la app | Área **"Seguimiento diario"** | Área **"Predicción del modelo"** |

**Objetivo de investigación:** estudiar si el histórico de monitorización permite estimar
un aumento del riesgo de molestias en un horizonte corto. El modelo **no diagnostica** ni
afirma que un jugador "se va a lesionar": su salida es una **prioridad de revisión**.

**Output más defendible (decidido con los datos):** con 210 positivos y probabilidades mal
calibradas por el desbalance, una probabilidad de lesión no es defendible. Sí lo es una
**ordenación**: puntuación → percentil frente a las predicciones de validación → nivel
(elevado = 10 % con mayor puntuación, que es el volumen de revisión evaluado; moderado = el
15 % siguiente; bajo = resto). Survival / time-to-injury se descartó: ~30 inicios de
episodio no sostienen un modelo de supervivencia (DeepHit no se usa por aparecer en un
artículo).

## 2. Datos de entrada y salida

### Origen: Gold

| Fuente | Contenido | Capa |
|---|---|---|
| SoccerMon subjetivo | sRPE por sesión, bienestar diario (7 ítems), molestias por zona, enfermedad | `data/gold/player_days.parquet` |
| **SoccerMon objetivo (nuevo)** | GPS STATSports 2020, equipos A y B: **69 GB descomprimidos, 4.162 jugador-días**; agregados en streaming a 4.151 jugador-días (distancia, alta velocidad, sprint, aceleraciones) | columnas GPS de `player_days` |
| Features | Ventanas que solo usan datos ≤ *t* | `data/monitoring/player_features.parquet` |

Gold: **64 jugadores** (14 solo con GPS) y **27.911 jugador-días**. Detalle:
[gold-schema.md](../data/gold-schema.md).

### Target

`injury_onset_next_7` = 1 si **empieza un episodio de molestias en (*t*, *t*+7]**. Se
construye solo con el futuro como **etiqueta**, nunca como variable
(`src/models/dataset.py`). Un episodio agrupa reportes de dolor separados por ≤ 7 días.

| Horizonte | Positivos | Mejor baseline (PR-AUC temporal / por jugador) | Mejor modelo (temporal / por jugador) |
|---|---|---|---|
| 1 día | 30 | 0,008 / 0,013 | 0,013 / 0,017 |
| 3 días | 90 | 0,024 / 0,038 | 0,019 / 0,054 |
| **7 días (elegido)** | **210** | **0,062 / 0,104** | **0,065 / 0,128** |
| 14 días | 367 | 0,118 / 0,171 | 0,112 / 0,200 |

**7 días:** con 1 y 3 días no hay casos suficientes, y 14 días es menos accionable (una
revisión hoy por algo que puede pasar dentro de dos semanas) sin mejorar frente al baseline.

### Conjunto en riesgo y anti-leakage

Fila = jugador-día, predicción al cierre del día *t* con datos ≤ *t*. Se excluyen:
- los días dentro de un episodio;
- los primeros 28 días de actividad;
- las filas sin los 7 días siguientes observados (censura);
- los días **sin actividad subjetiva**, nuevo en esta iteración. Las molestias solo se
  registran en el cuestionario, así que los jugadores con solo GPS o los días GPS fuera de
  ese periodo no tienen una etiqueta observable. Al detectarlo se corrigió: 1.888 filas
  que habrían entrado como falsos negativos.

**Filas finales: 23.572 · positivos: 210 (0,89 %) · 50 jugadores · 10 con positivos (203
del equipo A).** Cada control tiene su test en `tests/test_leakage.py`.

### Variables (22) y GPS (6, experimento aparte)

- **Carga interna:** carga del día, carga semanal, CTL28, ACWR, monotonía, carga semanal
  frente a lo habitual, sesiones y días sin sesión.
- **Bienestar:** media de 7 días de los 7 ítems y cambio frente a lo habitual de fatiga,
  dolor muscular y disposición.
- **Adherencia:** cuestionarios sin responder.
- **Historial:** episodios previos, días desde la última molestia y días con molestia en 4
  semanas.
- **GPS:** distancia, alta velocidad, sprint y aceleraciones de 7 días, velocidad máxima de
  28 días, y alta velocidad reciente frente a la habitual.

Análisis de variables **solo con el periodo de entrenamiento inicial**:
- **Missingness:** `days_since_last_injury` falta en el 70 % de las filas (nunca tuvo
  molestias) y los z de bienestar en el 48 %. Los modelos lineales y RF imputan con un
  indicador de dato ausente; XGBoost trata los nulos de forma nativa.
- **Redundancia (Spearman ≥ 0,85):** HSR–sprint 0,96, distancia–aceleraciones 0,94,
  carga–sesiones 0,86. Se documenta; no se eliminan variables a mano por ver resultados.
- La frecuencia cardiaca solo existe en el 26 % de los días GPS y **no se usa**.

### Salida del modelo (contrato con el frontend)

`model_outputs` (Supabase) / `data/models/model_outputs.parquet`:
`player_id, date, model_version, target, horizon_days, score, percentile, level
(low/moderate/elevated), factors (JSON: contribuciones reales de la fila), created_at`.
La API la expone en `GET /api/v1/players/{id}/prediction` y el resumen de equipo en el
dashboard. **Solo se escribe si el modelo registrado está aprobado**: hoy está vacía.

## 3. Baseline y selección de modelos

### Candidatos (mismas filas, variables, particiones y métricas)

| Tipo | Candidato | Qué hace |
|---|---|---|
| Baseline | Prevalencia | Misma probabilidad para todos (predictor mayoritario) |
| Baseline | **Molestia reciente** | Más prioridad cuanto más reciente la última molestia (regla de fisio) |
| Baseline | Regla de monitorización | Nº de señales estadísticas de los últimos 3 días |
| Baseline | Carga (ACWR) | Relación carga reciente / habitual |
| Modelo | Regresión logística | `class_weight="balanced"`, C = 0,1, imputación + escalado en el Pipeline |
| Modelo | Random Forest | 300 árboles, hojas ≥ 25 |
| Modelo | XGBoost | 250 árboles de profundidad 3, regularizado, nulos nativos |

Los baselines son más sencillos que cualquier modelo: no se llama "baseline" a un Random
Forest.

### Selección multicriterio (no "el mejor AUC")

Pesos: rendimiento temporal 30 %, generalización por jugador 15 %, estabilidad entre
periodos 10 %, coste operativo (FN = 10 × FP) 15 %, explicabilidad 30 %.

| Candidato | Rend. | Gener. | Estab. | Coste | Explic. | **Total** |
|---|---|---|---|---|---|---|
| **Baseline · molestia reciente** | 3 | 3 | 2 | 4 | 4 | **3,35** |
| **Regresión logística** | 4 | 4 | 2 | 3 | 3 | **3,35** |
| Baseline · prevalencia | 2 | 1 | 3 | 2 | 4 | 2,55 |
| Random Forest | 3 | 2 | 1 | 3 | 2 | 2,35 |
| Baseline · regla de monitorización | 1 | 2 | 4 | 1 | 4 | 2,35 |
| Baseline · ACWR | 1 | 1 | 3 | 1 | 4 | 2,10 |
| XGBoost | 2 | 3 | 1 | 2 | 2 | 2,05 |

Empate: ante el empate gana la opción más simple. La regresión logística es el mejor
**modelo** y queda registrada (`injury7d-regresion_logistica-20261123`), **no aprobada**.

## 4. Validación y evaluación

**Validación** (nunca partición aleatoria):
- **Principal: temporal con origen móvil.** Entrenar hasta jun-20 / dic-20 / jun-21 y
  evaluar el semestre siguiente, con purga de 7 días. Es el uso real.
- **Secundaria: leave-one-player-out.** Mide si generaliza a un jugador nuevo.
- **IC 95 %** por bootstrap de **jugadores** (1.000 remuestreos).

**Métricas:** PR-AUC (principal; referencia = prevalencia), ROC-AUC, Brier y matriz de
confusión, precisión, recall y F1 **revisando el 10 % con mayor puntuación**. No se usa
accuracy: un modelo que dice siempre "no" acertaría el 99,1 %.

### Resultados (k = 7, fuera de entrenamiento)

| Candidato | PR-AUC temporal [IC 95 %] | PR-AUC por jugador [IC 95 %] | ROC-AUC temp. | Precisión@10 % | Recall@10 % | F1@10 % |
|---|---|---|---|---|---|---|
| Prevalencia | 0,009 [0,002–0,022] | 0,005 [0,002–0,011] | 0,59 | 0,031 | 0,47 | 0,057 |
| **Molestia reciente** | **0,062 [0,009–0,156]** | **0,104 [0,040–0,159]** | 0,86 | 0,034 | 0,53 | 0,064 |
| Regla de monitorización | 0,007 [0,002–0,013] | 0,009 [0,003–0,017] | 0,48 | 0,007 | 0,11 | 0,013 |
| ACWR | 0,006 [0,002–0,011] | 0,009 [0,003–0,022] | 0,49 | 0,002 | 0,02 | 0,003 |
| **Regresión logística** | **0,065 [0,006–0,194]** | **0,128 [0,037–0,210]** | 0,83 | 0,033 | 0,51 | 0,062 |
| Random Forest | 0,049 [0,007–0,138] | 0,061 [0,022–0,123] | 0,83 | 0,031 | 0,47 | 0,057 |
| XGBoost | 0,034 [0,005–0,102] | 0,092 [0,031–0,160] | 0,74 | 0,027 | 0,42 | 0,051 |

**Diferencia regresión logística − molestia reciente (IC 95 %):** temporal [−0,015, +0,058]
· por jugador [−0,035, +0,103]. **Incluye el 0 en ambas.**

![Curvas PR temporal](../models/img/pr_curves_rolling_origin.png)

**Matriz de confusión (validación temporal, revisando 2.062 jugador-días = 10 %):**

| | TP | FP | FN | TN |
|---|---|---|---|---|
| Molestia reciente | 70 | 1.992 | 63 | 18.498 |
| Regresión logística | 68 | 1.994 | 65 | 18.496 |
| XGBoost | 56 | 2.006 | 77 | 18.484 |

**Qué significa operativamente:**
- **Falsos positivos:** por cada aviso que acierta hay unos 29 en vano. Cada uno cuesta
  una conversación de minutos; es asumible solo si el volumen diario es pequeño (unos 2–3
  jugadores por equipo).
- **Falsos negativos:** la mitad de los inicios no se anticipa. Casi todos son primeras
  molestias de jugadores sin historial.

### ¿Aporta el GPS?

Mismas 6.028 filas con cobertura GPS (84 positivos, 6 jugadores, todos del equipo A):

| Variables | Reg. logística, por jugador | Reg. logística, cronológico (7 positivos) | Baseline molestia reciente |
|---|---|---|---|
| Subjetivas | 0,300 | 0,019 | 0,169 / 0,040 |
| Subjetivas + GPS | **0,323** | 0,030 | 0,169 / 0,040 |
| Solo GPS + carga | 0,009 | 0,136 | 0,169 / 0,040 |

El GPS **añade algo** cuando se combina con las variables subjetivas (0,300 → 0,323), pero
la validación cronológica solo tiene 7 positivos: es un **indicio**, no evidencia. Por eso
el modelo principal usa solo variables subjetivas, y el GPS queda como primera línea de
trabajo cuando se incorporen las temporadas de 2021 (59 GB adicionales en Zenodo).

### Sensibilidad: ¿de dónde sale la señal? (regresión logística, PR-AUC temporal / por jugador)

| Variante | PR-AUC |
|---|---|
| Todas las variables | 0,065 / 0,128 |
| Solo historial de molestias (3 variables) | 0,067 / 0,139 |
| Sin historial de molestias | 0,022 / 0,040 |
| Bienestar con 1 día de retraso | 0,067 / 0,126 |

Lo que ordena es **quién ha tenido molestias antes**. Carga y bienestar por sí solos
apenas superan la prevalencia. El retraso del cuestionario no cambia nada, así que no hay
fuga por la hora del reporte.

### Análisis de errores (validación temporal, top 10 %)

| Situación | Molestia reciente: recall / falsas alarmas | Reg. logística: recall / falsas alarmas |
|---|---|---|
| Cuestionario completo en 7 días | 0,65 / 11,7 % | 0,60 / 6,9 % |
| Faltan 4–7 cuestionarios | 0,33 / 9,2 % | 0,38 / **17,9 %** |
| Con molestias previas | 0,59 / 28,0 % | 0,56 / 16,0 % |
| **Sin molestias previas** | **0,00** / 0 % | **0,07** / 6,4 % |
| < 3 meses de histórico | — | 0,21 / 7,5 % |
| Episodios con dolor importante anticipados | 6 de 7 | **7 de 7** |
| Episodios leves anticipados | 4 de 12 | **7 de 12** |
| Inicios anticipados en total | 10 de 18 | **14 de 18** |

**Lectura:**
- Ambos fallan sobre todo en **primeras molestias** y cuando faltan cuestionarios, que es
  donde el modelo dispara falsas alarmas.
- El modelo anticipa más episodios con el mismo volumen de revisión, pero concentra los
  avisos en pocos jugadores: el 33 % de las falsas alarmas cae en 3 jugadores.
- Por jugador, dos jugadores con 28 y 42 días positivos dominan las métricas. De los cinco
  jugadores con un único episodio, el baseline no anticipa ninguno en 4 casos y la
  regresión logística en 3.
- SoccerMon no distingue lesión aguda de sobrecarga; la gravedad reportada es lo más
  cercano.

### Explicabilidad

- **Regresión logística:** coeficientes estandarizados. Pesan sobre todo la exposición
  reciente (días sin sesión), los indicadores de dato ausente, la calidad del sueño (con
  signo contraintuitivo) y la monotonía.
- **XGBoost:** media del |SHAP| exacto (TreeSHAP). Por orden: días desde la última
  molestia (0,85), disposición de 7 días (0,47), calidad del sueño (0,46) y carga semanal
  frente a la habitual (0,33).
- En producción, cada predicción llevaría sus **factores reales por fila** (SHAP o
  coeficiente × valor), nunca escritos a mano.

## 5. Decisión y uso en el producto

**Puerta de calidad**, fijada antes del experimento y sin cambios desde la v1: un modelo
solo llega al producto si el IC 95 % de su mejora de PR-AUC frente al mejor baseline queda
**por encima de 0 en las dos validaciones**.

> **Decisión: no desplegar una predicción operativa.** La regresión logística es
> prometedora (mejor PR-AUC en ambas validaciones y 14 de 18 inicios frente a 10), pero su
> ventaja no es estadísticamente distinguible del azar con 210 positivos en 10 jugadores.
> Mostrar niveles de riesgo sería afirmar más de lo que los datos permiten.

**Qué ve el usuario hoy:**
1. **Perfil del jugador**, arriba: dos tarjetas lado a lado.
   - **Seguimiento diario · estadística individual:** "¿Qué está ocurriendo ahora?", con su
     nivel de seguimiento.
   - **Predicción del modelo · Machine Learning:** "¿Qué estima el modelo a corto plazo?",
     con "No disponible".
2. **Sección "Predicción del modelo"**, abajo: qué hace el modelo, motivo exacto de que no
   haya predicción y versión registrada. Debajo, el experimento: horizontes, candidatos y
   cautelas.
3. **Dashboard:** el bloque "Predicción del modelo" **no aparece** (solo con un modelo
   aprobado).

![Perfil con seguimiento diario frente a predicción del modelo y carga externa GPS (15-oct-2020)](img/07_perfil_gps_2020.png)

**Qué verá cuando un modelo se apruebe** (la ruta está construida y probada con tests):
- **Inferencia:** `pipeline.run` escribe `model_outputs`.
- **Perfil:** nivel (Bajo / Moderado / Elevado), horizonte de 7 días, percentil frente a
  las predicciones de validación, última inferencia, versión, factores reales y el aviso
  "Estimación basada en patrones históricos. No constituye un diagnóstico".
- **Dashboard:** "N jugadores con nivel elevado".

**La configuración del staff no toca el modelo:** los perfiles de seguimiento cambian
qué métricas destaca la monitorización, nunca las variables ni los umbrales del modelo
registrado.

**Siguiente paso para que el modelo tenga sentido:**
1. Incorporar las temporadas de 2021 (GPS de 2021).
2. Conseguir lesiones diagnosticadas con fecha de alta.
3. Repetir el experimento de GPS con validación temporal suficiente.
4. Recalibrar las probabilidades si un modelo pasa la puerta de calidad.
