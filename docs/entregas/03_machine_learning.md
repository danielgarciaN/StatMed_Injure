# Entrega 03 · Machine Learning

**Proyecto:** StatMed Injury · **Autor:** Daniel García Nilo · TFM Data Science / IA (Evolve)

> **Resumen.** El ML del proyecto se evaluó para **dos decisiones distintas**, siempre
> separadas de la monitorización estadística:
>
> 1. **Riesgo de lesión (7 días)**: ordenar a los jugadores según la probabilidad de que
>    empiece un episodio de molestias. Se probaron baselines, regresión logística, Random
>    Forest, XGBoost y un experimento de supervivencia (DeepHit). **Ningún modelo supera de
>    forma fiable a la regla "molestia reciente"** → REJECTED, no se despliega.
> 2. **Recuperación prevista (mañana)**: estimar si el jugador estará mañana por debajo de
>    su rango habitual (dolor muscular, disposición, fatiga, bienestar). Con miles de
>    eventos, **XGBoost supera con claridad a los baselines de persistencia** en las dos
>    validaciones y en todos los periodos → **APPROVED** y en producto (dolor muscular).
>
> Ambas decisiones las toma una puerta de calidad **prerregistrada antes de ver los
> resultados** ([quality_gate.md](../models/quality_gate.md)).

Detalle: [injury_forecasting.md](../models/injury_forecasting.md) ·
[recovery_forecasting.md](../models/recovery_forecasting.md) ·
[deephit_experiment.md](../models/deephit_experiment.md). Las secciones 1–4 describen el
experimento de lesión de la iteración 2 (mismo protocolo); la sección 4 añade los
resultados de la iteración 3 y la 5 la decisión final de las tres capas.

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

### Iteración 3: lesión ampliada, supervivencia y recuperación

**Protocolo añadido:** hiperparámetros ajustados dentro de cada train con validación
interna cronológica; evaluación por **episodio**, como **ranking** (Recall@5/10 %) y por
**presupuesto de alertas**; puerta de calidad v2 con cuatro criterios (mejora
significativa, estabilidad, carga de falsas alertas y utilidad operativa).

**Lesión (k = 7; datos sin cambios: 210 positivos, 30 inicios, 10 jugadores):**

| Candidato | PR-AUC temp. / jugador | Recall@10 % | Episodios anticipados (temp.) | Revisiones por episodio (2 jug./día) |
|---|---|---|---|---|
| Molestia reciente | 0,062 / 0,104 | 0,53 | 10 de 19 | 212 |
| Regresión logística | 0,059 / 0,110 | 0,54 | 11 de 19 | 177 |
| XGBoost | 0,032 / 0,101 | 0,38 | 10 de 19 | — |

- **Horizontes 1/3/5/7 días:** mismos 30 episodios; ninguno mejora la conclusión.
- **Features personales:** no ayudan en lesión (solo absolutas: 0,069 / 0,133).
- **Imputación:** ninguna variante causal cambia el resultado. La interpolación lineal
  usa el futuro y no es utilizable.
- **Missingness del cuestionario:** quitarla apenas cambia nada; aun así sería un proxy
  de adherencia, no una causa.
- **Puerta v2: REJECTED** (C1 no se cumple en ningún modelo).

**DeepHit** (21 días de histórico, horizonte 7, censura correcta de 300 filas): C-index
temporal de 0,757 con la mejor configuración, frente a **0,853 de la regla simple**. Por
grupos de jugadores, 0,611 frente a 0,702. Además está muy mal calibrado (Brier a 7 días
de 0,56). No aporta.

**Recuperación (mañana, definición personal z ≤ −1; 15.100 filas, 11–16 % positivos, 49
jugadores):**

| Target | Mejor baseline (PR-AUC temp. / jugador) | XGBoost | IC 95 % de la mejora (temp.) | Estado |
|---|---|---|---|---|
| **Dolor muscular** | persistencia 0,273 / 0,278 | **0,386 / 0,399** | [+0,08, +0,15] | APPROVED |
| Disposición | persistencia 0,206 / 0,207 | 0,332 / 0,388 | [+0,07, +0,18] | APPROVED |
| Fatiga | frecuencia personal 0,209 / 0,209 | 0,298 / 0,341 | [+0,07, +0,11] | APPROVED |
| Bienestar | persistencia 0,171 / 0,176 | 0,216 / 0,243 | [+0,03, +0,06] | APPROVED |

Auditoría de fuga superada: el futuro no altera ninguna variable y la etiqueta barajada da
la prevalencia. Aquí las features personales **sí** son decisivas (dolor muscular: 0,264
solo absolutas frente a 0,386). Se elige **XGBoost** por tener SHAP exacto por fila,
decisión tomada tras ver los resultados y por explicabilidad, no por rendimiento.

### Iteración 4: GPS completo e histórico walk-forward

Diseño prerregistrado ([gps_and_history_experiment.md](../models/gps_and_history_experiment.md),
commit `d59e996`). Los dos zips de 2020 ya estaban procesados al completo: 4.151
jugador-días con GPS, de junio a diciembre de 2020.

- **GPS en la recuperación:** se comparó el mismo XGBoost con y sin 15 variables GPS (carga
  del día y de 7 días) en los 2.253 días con GPS, con cortes temporales dentro de 2020 y
  por jugador. **No mejora de forma demostrable:**
  - **dolor muscular:** 0,478 frente a 0,466 en temporal y 0,442 frente a 0,449 por
    jugador → REJECTED;
  - **disposición:** 0,505 frente a 0,453, con un IC temporal que roza el 0 → EXPERIMENTAL;
  - **fatiga y bienestar:** REJECTED.

  Dentro de esa ventana, el modelo sin GPS sigue muy por encima de la persistencia
  (0,466 frente a 0,314): una confirmación independiente del modelo de producto.
- **Lesión + GPS:** 13 inicios con GPS la víspera, así que solo se describen. Su carga de
  7 días estaba por encima de su mediana personal (percentil mediano 62–85, con sprint
  como el más alto). Es una pista, no una evidencia.
- **Histórico honesto:** hay 17 modelos mensuales entrenados solo con el pasado. La PR-AUC
  es de **0,419 frente a 0,287** de la persistencia (IC de la mejora [+0,10, +0,16]), y
  gana en **17 de 17 meses**. Este histórico sustituye al calculado con el modelo final,
  que era optimista.

### Iteración 5: carga corregida y presentación

- **Variables:** se corrigió el cálculo de la carga (un día sin dato ya no es 0; la
  referencia usa solo semanas completas y sin molestias) y se repitieron todos los
  experimentos con el mismo protocolo.
- **Recuperación:** 0,380 / 0,391, APPROVED. Walk-forward **0,416 frente a 0,287, 17 de
  17 meses**.
- **Lesión:** REJECTED.
- **GPS 2020:** dolor muscular y disposición quedan EXPERIMENTAL; fatiga y bienestar,
  REJECTED. Ver [gps_and_history_experiment.md](../models/gps_and_history_experiment.md).
- **Producto:**
  - nueva página **Predicciones**;
  - el percentil se explica sin presentarlo como probabilidad;
  - los factores llevan su valor real;
  - el histórico compara la predicción de t con el resultado real de t+1
    ([prediction-definitions.md](../models/prediction-definitions.md)).

### GPS 2021 (adenda prerregistrada)

Con el GPS de 2021 (5.802 jugador-días más, compatibles con 2020) se repitió el experimento
con los cortes fijados antes de tener los datos:
- **Disposición + GPS: APPROVED.** 0,478 / 0,496 frente a 0,425 / 0,462 sin GPS; IC de la
  mejora [+0,02, +0,09] / [+0,01, +0,06]; mejor en 3 de 3 periodos. Se propone como
  variante; aún no está en la app.
- **Dolor muscular y fatiga:** REJECTED.
- **Bienestar:** EXPERIMENTAL.
- **Lesión:** 18 inicios con GPS, menos de 20, así que solo descripción (sprint de 7 días en
  el percentil personal mediano 84).

## 5. Decisión y uso en el producto

**Puerta de calidad v2**, prerregistrada (commit `d70ba73`, anterior a los resultados):
**APPROVED** = mejora significativa en las dos validaciones + estabilidad (≥ 2 de 3
periodos) + no más revisiones por acierto que el baseline + recall al 10 % ≥ baseline;
**EXPERIMENTAL** = mejor en estimación puntual sin significación; **REJECTED** = el resto.

| Capa | Qué responde | Origen | Estado | En la app |
|---|---|---|---|---|
| 1 · Seguimiento actual | ¿Qué está pasando? | Estadística individual (señales y alertas) | — | Siempre |
| 2 · Recuperación prevista | ¿Cómo puede responder mañana? | XGBoost, dolor muscular de mañana | **APPROVED** | Nivel Normal / Seguimiento / Atención, percentil, cobertura, factores SHAP, histórico de predicción; dashboard: N jugadores en atención mañana |
| 3 · Modelo de lesión | ¿Hay un patrón asociado a lesión próxima? | Regresión logística (mejor candidato) | **REJECTED** | "Modelo de lesión · No disponible", con el motivo y el experimento; sin puntuaciones ni SHAP |

**Qué ve el usuario:**
1. **Perfil del jugador:** tres tarjetas arriba (Seguimiento actual · Recuperación prevista ·
   Modelo de lesión), cada una con su origen y su estado. Debajo, una sección por capa.
2. **Backtesting:** en el histórico de molestias, "¿Qué veía el sistema?" muestra los 7
   días previos a cada molestia (carga, bienestar, señales y alertas; el percentil del
   modelo de lesión solo si estuviera aprobado).
3. **Dashboard:** "Recuperación prevista · mañana" con el recuento por nivel. El bloque de
   lesión no aparece.
4. **Cobertura de datos:** cada predicción lleva cobertura alta, media o baja. Con
   cobertura baja se muestra "Datos insuficientes" y no un nivel.

![Recuperación prevista en el perfil (nivel, percentil, cobertura y factores SHAP)](img/09_recuperacion_prevista.png)
![Histórico de predicción: percentil del modelo y días reales por debajo de lo habitual](img/10_historico_prediccion.png)
![Backtesting: qué veía el sistema en los 7 días previos a una molestia](img/11_backtesting.png)

**Contrato con el frontend:** `model_outputs` (`model_type` injury/recovery, `score`,
`percentile`, `level`, `data_coverage`, `factors` con contribuciones SHAP reales, versión
y fecha) → `GET /players/{id}/prediction?type=…`, `/prediction-history`,
`/injuries/{episodio}/backtest` y el bloque del dashboard. Solo los modelos aprobados
escriben filas.

**La configuración del staff no toca los modelos:** los perfiles de seguimiento cambian lo
que destaca la monitorización, nunca las variables ni los umbrales de un modelo registrado.

**Recomendación:** la mejor funcionalidad de ML real hoy es la **recuperación prevista** (confirmada mes a mes en el histórico walk-forward).
Tiene datos suficientes, mejora con claridad a reglas razonables y responde una pregunta
diaria del staff. La predicción de lesión necesita más eventos (lesiones diagnosticadas,
más temporadas, GPS de 2021) antes de volver a evaluarse.
