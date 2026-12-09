# Modelo de lesión · iteración final (resultados y decisión)

**Decisión: B · retirar el modelo de lesión de la aplicación y conservar la investigación.**
Se aplicó la regla del prerregistro ([injury_final_preregistration.md](injury_final_preregistration.md),
commit `974cbf5`, anterior a cualquier resultado) sin modificar criterios.

- Código: [`src/models/injury_final.py`](../../src/models/injury_final.py) (`python -m src.models.injury_final`, ~40 min).
- Resultados: `models/results/injury_final_summary.json`, registro `models/results/injury_final_log.txt`.
- Predicciones fuera de muestra: `models/results/injury_final_predictions_*.parquet` (no versionadas).
- Puerta de calidad: v2 sin cambios ([quality_gate.md](quality_gate.md)).

## 1. Datos

**SoccerMon completo.** El registro de Zenodo 10033832 tiene una única versión y 5 ficheros:
el subjetivo y 4 zips GPS (A/B × 2020/2021). Los 5 están descargados, con MD5 verificado y
procesados. No falta ningún dataset.

| | Valor |
|---|---|
| Jugadores reales | 78 (los 4 perfiles sintéticos de validación nunca entran) |
| Jugador-días reales | 30.336 (9-ene-2020 → 31-dic-2021) |
| Episodios de molestias | 40 |
| **Inicios observados** (evento) | **33**, en **12 jugadores** |
| Inicios por jugador | 1 ×4, 2 ×3, 3 ×3, 6 ×1, 8 ×1 (dos jugadores acumulan 14) |
| Por equipo / año / gravedad | A 30 · B 3 / 2020 24 · 2021 9 / leve 23 · importante 10 |
| Duración mediana del episodio | 1 día |
| Filas en riesgo (h = 7) | 23.665 jugador-días, **210 filas positivas = 30 inicios** con filas evaluables |

**Unidad de recuento.** 210 "positivos" no son 210 lesiones: cada inicio marca hasta 7 filas.
Las métricas de producto se dan **por episodio**.

**Qué es el evento.** Una molestia **autorreportada**, con zona y gravedad (leve o
importante). No es un diagnóstico y no hay mecanismo (agudo, sobrecarga o contacto). Con 10
inicios "importantes" no se modelan subtipos.

## 2. Corrección GPS de 7 días (antes de entrenar)

Las sumas GPS de 7 días contaban como **0** un día sin registro. Ahora siguen la misma
regla que la carga interna (`src/features/monitoring_features.py`, commit `649997a`):

- **Día conocido:** el jugador tiene registro GPS, o su equipo no registró GPS ese día
  (menos de 3 jugadores reales). En el segundo caso cuenta como 0 real.
- **Día desconocido:** el equipo sí registró y él no.
- **Suma:** exige ≥ 6 días conocidos. Nueva variable `gps_known_days_7d`.

| Comparación reproducible (en `injury_final_summary.json → gps_fix`) | Antes | Después |
|---|---|---|
| Días con GPS que tienen suma de 7 días | 100 % | 80,6 % |
| Diferencia donde existen ambas | — | 0 m (idénticas en el 100 %) |
| Mediana de la suma en los días retirados / conservados | 13,4 km / 23,7 km | — |

La corrección solo retira los valores falsamente bajos: los días retirados tenían una mediana
de 13,4 km frente a 23,7 km en los conservados. Los valores que se mantienen no cambian.

**Disposición + GPS (modelo de producto).** Se repitió su evaluación con el protocolo de la
adenda y la puerta v2 sin cambios. **Sigue APPROVED**, así que se mantiene:

| | Antes | Después |
|---|---|---|
| PR-AUC temporal / LOPO | 0,478 / 0,496 | 0,474 / 0,503 |
| IC inferior de la mejora (temporal / LOPO) | +0,021 / +0,011 | +0,020 / +0,017 |
| Walk-forward mensual | 0,464 frente a 0,142 (11/11 meses) | 0,462 frente a 0,142 (11/11 meses) |

Comparación completa: `models/results/gps_fix_gate_comparison.json`.

## 3. Clasificación (h = 7)

Candidatos de la lista cerrada, con las mismas filas y particiones. Los hiperparámetros y la
imputación se ajustan dentro de cada train.

| Candidato | Datos ausentes |
|---|---|
| LR-abs (logística, 20 absolutas) | Mediana de train + indicador |
| LR-full (+ 15 personales) | Igual |
| LR-abs-locf | Último valor ≤ 7 días, después mediana personal pasada, con indicadores |
| LR-abs-team | Mediana de los compañeros ese mismo día, con indicadores |
| RF-full | Mediana de train |
| XGB-full | Nativa |

**Selección (cortes 1–2, sin mirar el 3):**
- PR-AUC media: LR-abs 0,060 · LR-full 0,056 · **LR-abs-locf 0,124** · LR-abs-team 0,089 ·
  RF-full 0,072 · XGB-full 0,112.
- Elegido: **LR-abs-locf**.

**Resultados completos (3 cortes temporales y LOPO):**

| Candidato | PR-AUC temporal [IC 95 %] | PR-AUC LOPO | Recall@10 % | Episodios (temp. / LOPO) | Puerta v2 |
|---|---|---|---|---|---|
| **Molestia reciente** (mejor baseline) | **0,062** [0,009–0,156] | **0,104** | 0,53 | 10/19 · 18/30 | — |
| Prevalencia | 0,009 | 0,005 | 0,47 | 9/19 · 0/30 | — |
| Regla de monitorización | 0,007 | 0,010 | 0,14 | 5/19 · 7/30 | — |
| ACWR | 0,007 | 0,012 | 0,06 | 3/19 · 5/30 | — |
| LR-abs | 0,051 | 0,125 | 0,53 | 12/19 · 21/30 | REJECTED |
| LR-full | 0,041 | 0,142 | 0,50 | 10/19 · 18/30 | REJECTED |
| **LR-abs-locf (elegido)** | 0,052 [0,005–0,125] | 0,134 | 0,52 | 12/19 · 17/30 | **REJECTED** |
| LR-abs-team | 0,064 [0,006–0,174] | 0,134 | 0,59 | 14/19 · 21/30 | EXPERIMENTAL |
| RF-full | 0,037 | 0,060 | 0,41 | 9/19 · 17/30 | REJECTED |
| XGB-full | 0,054 | 0,113 | 0,26 | 9/19 · 20/30 | REJECTED |

**Diferencia del elegido frente a "molestia reciente"** (IC 95 %, bootstrap por jugador):
- temporal: [−0,053, +0,014];
- LOPO: [−0,027, +0,096].

Ambos intervalos incluyen el 0, así que **C1 no se cumple**. Cumple C2, C3 y C4, pero la
PR-AUC temporal global es inferior a la del baseline. Resultado: **REJECTED**.

**Ningún candidato cumple C1.** LR-abs-team es el único EXPERIMENTAL: mejor en estimación
puntual, sin significación. Según el prerregistro, EXPERIMENTAL también conduce a B.

**Tercer corte (jul–dic 2021, descriptivo, no seleccionado):**
- 6.671 filas, 35 positivas y 5 inicios.
- LR-abs-locf 0,008 frente a 0,020 de "molestia reciente".
- El candidato elegido con los cortes 1–2 no se sostiene en el periodo siguiente.

**Horizontes (cortes temporales, elegido frente a "molestia reciente"):**

| h | Filas positivas | PR-AUC elegido / baseline | Episodios anticipados (de 19) |
|---|---|---|---|
| 1 | 19 | 0,006 / 0,008 | 9 / 10 |
| 3 | 57 | 0,019 / 0,024 | 11 / 10 |
| 5 | 95 | 0,031 / 0,042 | 14 / 10 |
| 7 | 133 | 0,052 / 0,062 | 12 / 10 |

El modelo anticipa algún episodio más a 3–7 días, pero ordena peor día a día. En ningún
horizonte cambia la conclusión.

## 4. Métricas de producto (cortes temporales, 19 episodios evaluables)

| Presupuesto | Molestia reciente: episodios · revisiones/episodio | LR-abs-locf: episodios · revisiones/episodio |
|---|---|---|
| 1 jugador/día | 7 · 154 | 8 · 135 |
| 2 jugadores/día | 10 · 212 | 9 · 236 |
| top 5 % | 10 · 104 | 8 · 130 |
| top 10 % | 10 · 207 | 12 · 173 |

- **Antelación mediana:** 7 días en ambos. El primer aviso llega al inicio de la ventana, es
  decir, lo que se prioriza es al jugador con historial, no un cambio de los días previos.
- **Falsas alarmas al 10 %:** unas 2.000 en ambos (≈ 170–210 revisiones por cada episodio
  anticipado).
- Con 1–2 jugadores al día ninguno de los dos es una herramienta útil por sí sola.

## 5. Supervivencia

Mismas filas en riesgo (23.888, 210 eventos, 223 censuradas antes de 7 días). Se evaluó en
los cortes cronológicos y en 5 grupos de jugadores. Las métricas son C-index de Harrell y
Brier a 7 días; no se comparan con la PR-AUC.

| Modelo | C-index cronológico | C-index por grupos | Brier 7 d cronológico | Brier 7 d por grupos |
|---|---|---|---|---|
| **Regla simple (molestia reciente)** | **0,853** | 0,702 | — | — |
| Prevalencia | — | — | **0,0066** | 0,0098 |
| Cox penalizado (lifelines, absolutas de t) | 0,765 | **0,808** | 0,0069 | 0,0094 |
| Riesgo discreto diario (logística) | 0,738 | 0,767 | 0,0075 | 0,0091 |
| DeepHit (64-32, α 0,5, 21 días) | 0,682 | 0,597 | 0,462 | 0,677 |
| Random Survival Forest | no evaluado: scikit-survival no se instala en el entorno (Python 3.14) | | | |

**Regla prerregistrada:** superar a la regla simple en C-index en los cortes cronológicos
**y** por grupos de jugadores, y tener un Brier a 7 días no peor que la prevalencia. Ningún
modelo la cumple.
- **Cox** mejora por grupos de jugadores (0,808 frente a 0,702), pero pierde con claridad en el
  tiempo (0,765 frente a 0,853) y su Brier cronológico es peor que la prevalencia.
- **DeepHit** queda por debajo en todo y está mal calibrado (Brier 0,46–0,68).

DeepHit (Lee et al., 2018) se usó como referencia metodológica: ventana de 21 días, horizonte
de 7 días y censura. Sus resultados no se comparan con los del artículo de SoccerMon, que
usó información de lesiones no pública.

## 6. Explicabilidad y errores (elegido, top 10 %, cortes temporales)

**Coeficientes estandarizados (los de mayor peso):**
- calidad del sueño 7 días (+0,89, signo contraintuitivo);
- días desde la última sesión (−0,76);
- carga media de 4 semanas (−0,72);
- disposición 7 días (−0,72);
- indicador de monotonía ausente (+0,71);
- carga semanal (+0,51);
- días con molestia en 4 semanas (+0,39).

Varios signos son difíciles de defender clínicamente y los indicadores de ausencia pesan
mucho. El modelo aprende **adherencia e historial**, no un mecanismo.

**Falsos positivos (2.003):**
- el 60 % cae en 5 jugadores (A07, A06, A05, A22, A13), los mismos que acumulan episodios;
- el 13,6 % de los falsos positivos tenía una molestia en los 28 días previos, frente al 1,2 %
  de los negativos no avisados.

**Episodios no anticipados (7 de 19):**
- 6 son episodios **repetidos y leves**;
- el que falta es un primer episodio del equipo B (B13), con 7 de 7 cuestionarios sin
  responder la semana previa y una puntuación en el percentil 7.

Sin dato reciente no hay señal que ordenar. Las primeras molestias anticipadas (3 de 4) son
de jugadores del equipo A con el cuestionario completo.

## 7. Decisión y consecuencias

- **B · retirar.** La aplicación ya no muestra el modelo de lesión en ningún sitio:
  - tarjeta del perfil, sección "Lesión (ML)", concepto y sección en Predicciones;
  - tarjeta y "experimento avanzado" en Cómo funcionan los modelos;
  - columna del backtesting y bloque del dashboard;
  - endpoint `/model-insights`; `type=injury` y `model=injury` devuelven 422.
- **Se mantiene:** seguimiento estadístico, alertas y su gestión, recuperación prevista,
  disposición + GPS, histórico de molestias y backtesting (sin modelo), y perfiles de
  validación.
- **Se conserva toda la investigación** en el repositorio (código, resultados, registros y
  prerregistros) y en la documentación académica.

**Qué haría falta para reabrirlo:**
- lesiones diagnosticadas, con mecanismo y tiempo perdido;
- más clubes o temporadas, de modo que haya ≥ 100 inicios en más de 30 jugadores;
- GPS con cobertura completa;
- un nuevo prerregistro.
