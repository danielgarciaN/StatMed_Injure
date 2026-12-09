# Entrega 03 · Machine Learning

**Proyecto:** StatMed Injury · **Autor:** Daniel García Nilo · TFM Data Science / IA (Evolve)

> **Resumen.** El ML del proyecto se evaluó para **tres decisiones distintas**, siempre
> separadas de la monitorización estadística y siempre con una puerta de calidad
> **prerregistrada antes de ver los resultados** ([quality_gate.md](../models/quality_gate.md)):
>
> 1. **Riesgo de lesión (7 días)**: ordenar a los jugadores según la probabilidad de que
>    empiece un episodio de molestias. A lo largo de cuatro iteraciones se evaluaron
>    baselines, regresión logística (con tres estrategias causales de imputación), Random
>    Forest, XGBoost, Cox, un modelo de riesgo discreto y DeepHit. **Ninguno supera de forma
>    fiable a la regla "molestia reciente"** → REJECTED. En la iteración final se aplicó la
>    decisión prerregistrada: **el modelo se retira de la aplicación** y la investigación se
>    conserva ([injury_final_results.md](../models/injury_final_results.md)).
> 2. **Recuperación prevista (mañana)**: estimar si el jugador estará mañana por debajo de
>    su rango habitual. Con miles de eventos, **XGBoost supera con claridad a la
>    persistencia** → **APPROVED** y en producto (dolor muscular).
> 3. **Disposición prevista + GPS (mañana)**: el GPS 2020–2021 mejora de forma significativa
>    la predicción de disposición baja → **APPROVED**, en producto en los días con GPS. Se
>    reevaluó tras corregir las sumas GPS de 7 días y **sigue APPROVED**.

Detalle: [injury_forecasting.md](../models/injury_forecasting.md) ·
[recovery_forecasting.md](../models/recovery_forecasting.md) ·
[deephit_experiment.md](../models/deephit_experiment.md) ·
[injury_final_results.md](../models/injury_final_results.md). Las secciones 1–4 describen el
experimento de lesión de la iteración 2 (mismo protocolo). La sección 4 añade las iteraciones
siguientes y la **iteración final**, y la sección 5 recoge la decisión final.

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
| Salida | Señales y alertas descriptivas ("hay cambios que revisar") | Nivel estimado para mañana (Normal / Seguimiento / Atención) con factores |
| En la app | Área **"Seguimiento diario"** | Áreas **"Recuperación prevista"** y **"Disposición prevista"** (el modelo de lesión se retiró) |

**Objetivo de investigación:** estudiar si el histórico de monitorización permite estimar
un aumento del riesgo de molestias en un horizonte corto. El modelo **no diagnostica** ni
afirma que un jugador "se va a lesionar": su salida es una **prioridad de revisión**.

**Output más defendible (decidido con los datos):** con 210 positivos y probabilidades mal
calibradas por el desbalance, una probabilidad de lesión no es defendible. Sí lo es una
**ordenación**: puntuación → percentil frente a las predicciones de validación → nivel
(elevado = 10 % con mayor puntuación, que es el volumen de revisión evaluado; moderado = el
15 % siguiente; bajo = resto). Survival / time-to-injury se evaluó en las iteraciones 3 y
final (Cox, riesgo discreto, DeepHit): con ~30 inicios ninguno supera a la regla simple en el
tiempo (sección 4). DeepHit no se adopta solo por aparecer en un artículo.

## 2. Datos de entrada y salida

### Origen: Gold

| Fuente | Contenido | Capa |
|---|---|---|
| SoccerMon subjetivo | sRPE por sesión, bienestar diario (7 ítems), molestias por zona, enfermedad | `data/gold/player_days.parquet` |
| **SoccerMon objetivo** | GPS STATSports 2020–2021, equipos A y B (4 zips, ≈ 100 GB): agregados en streaming a **9.953 jugador-días** (distancia, alta velocidad, sprint, aceleraciones) | columnas GPS de `player_days` |
| Features | Ventanas que solo usan datos ≤ *t* | `data/monitoring/player_features.parquet` |

Gold (iteración final): **78 jugadores reales** y **30.336 jugador-días**; los 4 perfiles
sintéticos de validación nunca entran en un modelo. Son los **5 ficheros** del registro de
Zenodo, con MD5 verificado, y no falta ninguno. Detalle: [gold-schema.md](../data/gold-schema.md).

**Eventos (recuento por episodio, no por día):**
- 33 inicios observados en 12 jugadores; dos jugadores acumulan 14;
- por equipo, A 30 y B 3; por año, 2020 24 y 2021 9; por gravedad, leve 23 e importante 10;
- 8 inicios con GPS la víspera y 15 con GPS en los 7 días previos.

El evento es una molestia **autorreportada**: no es un diagnóstico y no tiene mecanismo.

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
  - En la iteración final, **un día sin registro GPS deja de contar como 0**: es desconocido
    si el equipo registró GPS ese día y 0 si no lo hizo.
  - Las sumas exigen ≥ 6 días conocidos. Con esta regla quedan con suma el 80,6 % de los días
    GPS (antes, el 100 % con ceros falsos).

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
dashboard. **Solo se escribe si el modelo registrado está aprobado.** Para lesión nunca se
escribió y, tras la iteración final, la inferencia ya no lo contempla. Hoy contiene
recuperación y disposición (`model_type`).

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

**Iteración final:** lista cerrada en el prerregistro (`974cbf5`):
- **LR-abs:** logística con variables absolutas;
- **LR-full:** + variables personales;
- **LR-abs-locf:** último valor ≤ 7 días, después mediana personal pasada, con indicadores de
  ausencia;
- **LR-abs-team:** mediana de los compañeros ese día, con indicadores de ausencia;
- **RF-full** y **XGB-full**.

La selección se hace **solo con los dos primeros cortes temporales**: gana LR-abs-locf (PR-AUC
media 0,124). El tercer corte queda como reserva descriptiva.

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
  mejora [+0,02, +0,09] / [+0,01, +0,06]; mejor en 3 de 3 periodos. En producto desde la
  iteración 6. En la iteración final, con las sumas GPS corregidas, obtiene 0,474 / 0,503 y
  **sigue APPROVED**.
- **Dolor muscular y fatiga:** REJECTED.
- **Bienestar:** EXPERIMENTAL.
- **Lesión:** por debajo del mínimo prerregistrado de 20 inicios con GPS, así que solo se
  describe (sprint de 7 días en el percentil personal mediano 84).
  - La adenda contaba 18. La auditoría final, por episodio, da **8 con GPS la víspera** y
    **15 con GPS en los 7 días previos**.
  - La conclusión no cambia.

### Iteración final (prerregistrada, decisión definitiva)

Prerregistro: [injury_final_preregistration.md](../models/injury_final_preregistration.md)
(commit `974cbf5`). Resultados: [injury_final_results.md](../models/injury_final_results.md).
Puerta v2 sin cambios.

| Candidato | PR-AUC temporal / LOPO | Episodios (temporal, top 10 %) | Puerta v2 |
|---|---|---|---|
| Molestia reciente (mejor baseline) | 0,062 / 0,104 | 10 de 19 | — |
| **LR-abs-locf (elegido)** | 0,052 / 0,134 | 12 de 19 | **REJECTED** (IC de la mejora [−0,053, +0,014] / [−0,027, +0,096]) |
| LR-abs-team | 0,064 / 0,134 | 14 de 19 | EXPERIMENTAL |
| LR-abs / LR-full | 0,051 / 0,125 · 0,041 / 0,142 | 12 · 10 de 19 | REJECTED |
| RF-full / XGB-full | 0,037 / 0,060 · 0,054 / 0,113 | 9 · 9 de 19 | REJECTED |

- **Tercer corte** (jul–dic 2021, 5 inicios): el elegido obtiene 0,008 frente a 0,020 de la
  regla. No se sostiene fuera de los periodos en los que se eligió.
- **Horizontes 1, 3, 5 y 7 días:** anticipa algún episodio más a 3–7 días, pero ordena peor
  día a día en todos los horizontes.
- **Producto:**
  - con 1 jugador al día anticipa 8 de 19 episodios (135 revisiones por episodio) frente a
    7 de 19 de la regla (154);
  - con 2 jugadores al día, 9 frente a 10;
  - la antelación mediana es de 7 días en ambos: prioriza historial, no cambios recientes.
- **Supervivencia (C-index cronológico / por grupos de jugadores):**
  - Cox 0,765 / 0,808;
  - riesgo discreto 0,738 / 0,767;
  - DeepHit 0,682 / 0,597;
  - regla simple **0,853** / 0,702.

  Cox gana solo entre grupos de jugadores y su Brier a 7 días es peor que la prevalencia en
  el tiempo. **Ninguno cumple la regla prerregistrada.** Random Survival Forest no se pudo
  evaluar (scikit-survival no se instala en Python 3.14).
- **Errores:**
  - el 60 % de las falsas alarmas cae en 5 jugadores con historial;
  - 6 de los 7 episodios no anticipados son repetidos y leves;
  - el séptimo es un primer episodio sin ningún cuestionario la semana previa.
- **Explicación:** pesan la calidad del sueño (con signo contraintuitivo), la exposición
  reciente y los indicadores de dato ausente. El modelo aprende adherencia e historial, no un
  mecanismo.

**Decisión: B.** El modelo de lesión se retira de la aplicación y la investigación se conserva.

## 5. Decisión y uso en el producto

**Puerta de calidad v2**, prerregistrada (commit `d70ba73`, anterior a los resultados):
**APPROVED** = mejora significativa en las dos validaciones + estabilidad (≥ 2 de 3
periodos) + no más revisiones por acierto que el baseline + recall al 10 % ≥ baseline;
**EXPERIMENTAL** = mejor en estimación puntual sin significación; **REJECTED** = el resto.

| Capa | Qué responde | Origen | Estado | En la app |
|---|---|---|---|---|
| 1 · Seguimiento actual | ¿Qué está pasando? | Estadística individual (señales y alertas) | — | Siempre |
| 2 · Recuperación prevista | ¿Cómo puede responder mañana? | XGBoost, dolor muscular de mañana | **APPROVED** | Nivel Normal / Seguimiento / Atención, percentil, cobertura, factores SHAP, histórico de predicción; dashboard: N jugadores en atención mañana |
| 3 · Disposición prevista | ¿Cómo de preparado puede sentirse mañana? | XGBoost con GPS, solo días con sesión GPS | **APPROVED** (se mantiene tras la corrección GPS) | Igual que recuperación, en su propia sección y ranking |
| — · Modelo de lesión | ¿Hay un patrón asociado a lesión próxima? | Iteración final: regresión logística con imputación causal | **REJECTED → retirado** | **No aparece en la aplicación** (ni tarjeta, ni ranking, ni endpoint) |

**Qué ve el usuario:**
1. **Perfil del jugador:** tres tarjetas arriba (Seguimiento actual · Recuperación prevista ·
   Disposición prevista), cada una con su origen y su estado. Debajo, una sección por capa.
2. **Backtesting:** en el histórico de molestias, "¿Qué veía el sistema?" muestra los 7
   días previos a cada molestia (carga, bienestar, señales y alertas). Es seguimiento, no un
   modelo.
3. **Dashboard:** "Recuperación prevista · mañana" con el recuento por nivel.
4. **Predicciones:** rankings de recuperación y disposición para mañana, con filtros, y la
   página "Cómo funcionan los modelos".
5. **Cobertura de datos:** cada predicción lleva cobertura alta, media o baja. Con
   cobertura baja se muestra "Datos insuficientes" y no un nivel.

![Recuperación prevista en el perfil (nivel, percentil, cobertura y factores SHAP)](img/09_recuperacion_prevista.png)
![Histórico de predicción: percentil del modelo y días reales por debajo de lo habitual](img/10_historico_prediccion.png)
![Backtesting: qué veía el sistema en los 7 días previos a una molestia](img/11_backtesting.png)

**Contrato con el frontend:** `model_outputs` (`model_type` recovery/readiness, `score`,
`percentile`, `level`, `data_coverage`, `factors` con contribuciones SHAP reales, versión
y fecha) → `GET /players/{id}/prediction?type=recovery|readiness`, `/prediction-history`,
`/teams/{id}/predictions` y el bloque del dashboard. Solo los modelos aprobados escriben
filas; `type=injury` devuelve 422.

**La configuración del staff no toca los modelos:** los perfiles de seguimiento cambian lo
que destaca la monitorización, nunca las variables ni los umbrales de un modelo registrado.

**Recomendación:** el ML útil hoy es la **recuperación prevista** y la **disposición
prevista con GPS**, ambas confirmadas mes a mes en el histórico walk-forward.
- Tienen datos suficientes, mejoran con claridad a reglas razonables y responden una pregunta
  diaria del staff.
- La predicción de lesión **se cierra en este TFM**. Con todo SoccerMon (33 inicios en 12
  jugadores) no supera a "quien tuvo una molestia hace poco".
- Reabrirla exige otra fuente de datos (lesiones diagnosticadas, más clubes o temporadas) y
  un prerregistro nuevo.
