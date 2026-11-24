# GPS en la recuperación e histórico honesto (iteración 4)

**Prerregistro.** Este documento se escribió y se guardó en un commit **antes** de ejecutar
los experimentos. Las secciones "Resultados" se añaden después, sin cambiar el diseño.

## Contexto

Los dos zips de carga externa (`objective-TeamA-2020.zip`, `objective-TeamB-2020.zip`)
ya están procesados al completo: según el manifiesto, 2.325 + 1.837 ficheros, que dan
4.151 jugador-días con GPS entre el 1-jun y el 13-dic-2020. No hay GPS de 2021 en local.

En la iteración 2 se probó el GPS **para lesión** y no se pudo sacar ninguna conclusión:
84 días positivos y 6 jugadores. **Para recuperación no se ha probado nunca**, y ahí hay
miles de eventos. Además, el histórico de predicción que ve el staff lo calcula hoy el
modelo final, entrenado con todo el periodo, así que **no es honesto**: "predice" días
que ya había visto.

## Experimento 1 · ¿Aporta el GPS a la recuperación prevista?

- **Filas:** filas de recuperación (las mismas reglas de la iteración 3) con sesión GPS
  ese mismo día (`has_gps(t)`). Para dolor muscular son 2.253 filas, 356 positivas y 33
  jugadores.
- **Targets:** los cuatro de recuperación (definición personal z ≤ −1, mañana).
- **Comparación:** XGBoost ajustado dentro de train (`fit_tuned`):
  - **sin GPS:** las 49 variables del modelo de producto (`RECOVERY_FEATURES`);
  - **con GPS:** esas 49, más la carga GPS del día (distancia, distancia por minuto,
    alta velocidad, sprint, número de sprints, aceleraciones, velocidad máxima y minutos
    activos) y las 7 variables GPS de contexto (`GPS_FEATURES`).
  - Mismas filas y mismas particiones. También se informa de la persistencia como
    referencia.
- **Validación temporal:** origen móvil dentro de la ventana GPS, con purga de 1 día.
  Los cortes se fijan por fechas, sin mirar resultados:
  - train ≤ 15-ago → test 16-ago a 20-sep;
  - train ≤ 20-sep → test 21-sep a 25-oct;
  - train ≤ 25-oct → test 26-oct a 31-dic.

  Además, validación por jugador (LOPO).
- **Decisión:** la puerta v2 **sin ningún cambio** (`src/models/quality_gate.py`), con el
  modelo **sin GPS** como referencia:
  - **APPROVED:** el GPS aporta y se propone como variante para los días con GPS.
  - **EXPERIMENTAL o REJECTED:** el producto no cambia.

  Como hoy no hay GPS de 2021, el modelo de producto sigue siendo el de la iteración 3 en
  cualquier caso. El resultado decide si merece la pena integrar el GPS cuando lleguen
  más datos.

## Experimento 2 · Lesión y carga GPS (solo descriptivo)

Dentro de la ventana GPS empiezan 14 de los 40 episodios. Con menos de 20 inicios, **no se
entrena ningún modelo** (regla fijada aquí). Solo se describe la carga GPS de los 7 días
previos a cada inicio observado, comparada con la distribución habitual del propio jugador
(percentil personal), sin contraste de hipótesis.

## Experimento 3 · Histórico honesto (walk-forward)

- **Problema:** las salidas históricas de `model_outputs` las calcula hoy el modelo final,
  que ha visto esos días.
- **Diseño:** reentrenamiento mensual. Para cada mes M, un XGBoost (`fit_tuned`, mismas
  variables y mismo target que el producto) entrenado solo con filas de fecha ≤ inicio(M)
  − 2 días; así la etiqueta de t+1 ya era conocida al empezar el mes. Ese modelo predice
  todos los días de M.
- **Arranque:** un mes solo recibe predicciones si su train tiene ≥ 2.000 filas. Los meses
  anteriores no tienen histórico, y la app lo indica así.
- **Producto:** las filas de recuperación de `model_outputs` pasan a ser las del
  walk-forward. `model_version` identifica el modelo mensual que hizo cada predicción.
  - **Factores:** son los SHAP de ese modelo mensual.
  - **Umbrales de nivel:** siguen siendo los del modelo registrado. Es el único elemento
    calculado con todo el periodo, y queda documentado.
- **Evaluación:** PR-AUC, Recall@10 % y revisiones por acierto del histórico walk-forward
  frente a la persistencia, en las mismas filas, con IC bootstrap por jugador. **No
  modifica el estado de la puerta**, que ya decidió la iteración 3. Solo mide cómo se
  habría comportado el sistema mes a mes y da al staff un histórico creíble.

## Resultados

Ejecución del 24-nov-2026 · código: [`src/models/gps_history_experiment.py`](../../src/models/gps_history_experiment.py)
· resultados: `models/results/gps_history_summary.json`.

### 1 · GPS en la recuperación → **no aporta de forma demostrable**

PR-AUC en validación temporal dentro de la ventana GPS / por jugador. Son las mismas
2.253 filas en los cuatro targets, con 33 jugadores.

| Target | Persistencia | XGBoost sin GPS | XGBoost con GPS | IC 95 % de la mejora del GPS (temp. / jugador) | Puerta v2 |
|---|---|---|---|---|---|
| Dolor muscular | 0,314 / 0,321 | 0,466 / 0,449 | 0,478 / 0,442 | [−0,02, +0,05] / [−0,03, +0,02] | REJECTED |
| Disposición | 0,140 / 0,145 | 0,453 / 0,442 | **0,505 / 0,497** | [−0,003, +0,10] / [+0,01, +0,09] | **EXPERIMENTAL** |
| Fatiga | 0,170 / 0,176 | 0,333 / 0,312 | 0,359 / 0,312 | [−0,02, +0,06] / [−0,04, +0,05] | REJECTED |
| Bienestar | 0,164 / 0,185 | 0,231 / 0,209 | 0,225 / 0,213 | [−0,03, +0,02] / [−0,02, +0,03] | REJECTED |

- **Disposición** es el único caso prometedor:
  - el GPS mejora en los 3 periodos y en la validación por jugador;
  - el IC temporal roza el 0 (−0,003), así que no cumple C1.
  - Queda EXPERIMENTAL y se revisará cuando haya GPS de 2021.
- **Peso del GPS en el modelo de dolor muscular:** el 21 % de la importancia SHAP total.
  Las variables GPS que más pesan son los minutos activos, la distancia y la distancia
  por minuto del día. Eso coincide en buena parte con lo que ya recoge la carga
  subjetiva (RPE × minutos).
- **Lectura importante:** dentro de la ventana GPS, el modelo de recuperación **sin GPS**
  sigue muy por encima de la persistencia (dolor muscular 0,466 frente a 0,314). Con esto,
  el modelo de producto queda confirmado en otro periodo y otra partición.
- **Decisión:** el producto no cambia (regla prerregistrada).

### 2 · Carga GPS antes de una lesión (descriptivo)

En la ventana GPS hay 14 inicios observados, 13 de ellos con GPS la víspera. Para cada
uno se calculó el percentil de su carga de los 7 días previos frente a todos sus días con
GPS:

| Carga de 7 días | Mediana del percentil personal |
|---|---|
| Alta velocidad | 62,5 |
| Distancia | 66,7 |
| Aceleraciones y deceleraciones | 67,2 |
| Sprint | 85,2 |

Si la carga no tuviera ninguna relación con el inicio, cabría esperar alrededor de 50. La
carga previa tiende a estar algo por encima de lo habitual del jugador, sobre todo en
sprint. Son 13 casos, sin contraste estadístico (regla prerregistrada): es una pista para
la monitorización, **no una evidencia**. No se ha entrenado ningún modelo.

### 3 · Histórico walk-forward → **el modelo aguanta mes a mes**

- **Modelos:** 17 modelos mensuales, de agosto de 2020 a diciembre de 2021. Agosto de 2020
  es el primer mes con ≥ 2.000 filas de entrenamiento.
- **Evaluación:** 10.897 jugador-días con etiqueta, 1.646 positivos, 49 jugadores.

| | Persistencia | Walk-forward (XGBoost) |
|---|---|---|
| PR-AUC | 0,287 | **0,419** (IC 95 % de la mejora [+0,10, +0,16]) |
| ROC-AUC | 0,617 | 0,805 |
| Recall al 10 % | 0,29 | 0,32 |
| Revisiones por acierto (top 10 %) | 2,32 | 2,05 |
| Meses en los que gana | — | **17 de 17** |

- **Coherencia:** estas cifras coinciden con la validación de la iteración 3 (0,386 /
  0,399). El modelo no se degrada al usarlo como en la realidad, reentrenando con lo que
  se conoce en cada momento.
- **Producto:**
  - `model_outputs` de recuperación = 13.556 salidas walk-forward, en lugar de las 17.008
    "in-sample" de antes. Cada una lleva el modelo mensual que la generó en
    `model_version` (`…-wf-AAAA-MM`).
  - De enero a julio de 2020 no hay histórico.
  - El gráfico del perfil explica el método y la cifra real de acierto. El texto de la
    API cambia solo si un día el modelo dejara de ganar.

## Adenda prerregistrada · GPS 2021 (antes de descargar los datos)

Escrita el 24-nov-2026 **antes** de disponer de `objective-TeamA-2021.zip` y
`objective-TeamB-2021.zip`, y guardada en un commit propio. Se mantiene el diseño del
experimento 1 (mismos targets, variables, modelo, `fit_tuned`, métricas y puerta v2 sin
cambios, con el modelo SIN GPS como referencia). Solo se amplía el periodo, porque los
cortes originales eran todos de 2020.

- **Filas:** filas de recuperación con `has_gps(t)`, en 2020 y 2021.
- **Validación temporal:** 3 cortes, para que C2 ("mejor en ≥ 2 de 3 periodos") conserve su
  significado. Purga de 1 día:
  - train ≤ 30-sep-2020 → test 1-oct a 31-dic-2020;
  - train ≤ 31-dic-2020 → test 1-ene a 30-jun-2021;
  - train ≤ 30-jun-2021 → test 1-jul a 31-dic-2021.

  Además, validación por jugador (LOPO) con todas las filas GPS.
- **Pregunta principal: disposición + GPS.** Se informa de la diferencia de PR-AUC y de su
  IC 95 % en cada validación y en cada corte. El estado lo decide la misma puerta: no
  hay umbral especial para este target.
- **Compatibilidad 2020/2021:** antes de unir los datos se comprueban columnas, unidades,
  frecuencia de muestreo, IDs de jugador y fechas. Si algo no coincide, se documenta y no
  se une hasta resolverlo.
- **Lesión + GPS:** se vuelven a contar los inicios observados con GPS la víspera.
  - **Menos de 20:** solo descripción (igual que en 2020).
  - **20 o más:** se repite el experimento de lesión de la iteración 3 (regresión logística
    con variables absolutas, mismas particiones y misma puerta). Se compara el modelo con
    las variables GPS de 7 días frente al mismo modelo sin ellas, en las filas con GPS.

## Reejecución en la iteración 5 (variables de carga corregidas)

En la iteración 5 se corrigió el cálculo de la carga: un día sin dato ya no cuenta como 0, y
la referencia usa solo semanas completas y sin molestias
([load-definitions.md](../data/load-definitions.md)). Eso cambia algunas variables de
entrada (carga del día, sumas de 7 y 28 días, ratio 7:28, z de carga). **No cambia** ni los
targets ni los cortes ni la puerta. Se repitieron todos los experimentos con el mismo
código.

| | Iteración 4 | Iteración 5 (carga corregida) |
|---|---|---|
| Recuperación · dolor muscular, XGBoost (temp. / jugador) | 0,386 / 0,399 | 0,380 / 0,391 · APPROVED |
| Histórico walk-forward | 0,419 frente a 0,287 · 17 de 17 meses | **0,416 frente a 0,287** · IC de la mejora [+0,10, +0,16] · **17 de 17 meses** |
| Lesión (mejor modelo) | 0,059 / 0,110 · REJECTED | 0,054 / 0,126 · REJECTED |

**GPS 2020 frente al modelo sin GPS** (mismas 2.253 filas y cortes de 2020):

| Target | Sin GPS | Con GPS | IC de la mejora (temp. / jugador) | Iteración 4 | Iteración 5 |
|---|---|---|---|---|---|
| Dolor muscular | 0,458 / 0,442 | 0,486 / 0,443 | [−0,01, +0,07] / [−0,02, +0,03] | REJECTED | **EXPERIMENTAL** |
| Disposición | 0,475 / 0,444 | 0,488 / 0,485 | [−0,03, +0,04] / [+0,01, +0,07] | EXPERIMENTAL | EXPERIMENTAL |
| Fatiga | 0,310 / 0,323 | 0,345 / 0,310 | [−0,01, +0,07] / [−0,04, +0,03] | REJECTED | REJECTED |
| Bienestar | 0,233 / 0,222 | 0,208 / 0,226 | [−0,06, +0,01] / [−0,03, +0,03] | REJECTED | REJECTED |

**Lectura honesta:**
- **Dolor muscular:** pasa de REJECTED a EXPERIMENTAL. Con la carga corregida, el modelo
  con GPS queda por encima en estimación puntual en las dos validaciones, aunque por
  poco en la validación por jugador (0,443 frente a 0,442).
- **Significación:** ningún target la alcanza (C1).
- **Conclusión, igual que antes:** con el subconjunto GPS 2020 **no se demuestra** una
  mejora consistente. No se puede decir que el GPS "no sirve".
- **Producto:** sin cambios.

## Resultados con GPS 2021 (adenda prerregistrada, commit `4371b85`)

- **Datos:**
  - `objective-TeamA-2021.zip` y `objective-TeamB-2021.zip`, con el MD5 de Zenodo
    comprobado;
  - compatibilidad con 2020 verificada sin diferencias (columnas, unidades, 10 Hz, IDs,
    estructura);
  - GPS en el Gold: **9.953 jugador-días** (4.151 de 2020 y 5.802 de 2021), 75 jugadores.
- **Filas del experimento:** 5.620 de recuperación con GPS el mismo día, en 46 jugadores
  (de junio de 2020 a noviembre de 2021).
- **Cortes de la adenda:** ≤ 30-sep-2020 → oct–dic 2020; ≤ 31-dic-2020 → ene–jun 2021;
  ≤ 30-jun-2021 → jul–dic 2021.
- **Sin cambios:** puerta v2, targets, variables, modelo y métricas.

| Target | Persistencia | Sin GPS (temp. / jugador) | Con GPS (temp. / jugador) | IC 95 % de la mejora (temp. / jugador) | Periodos mejores | Puerta |
|---|---|---|---|---|---|---|
| **Disposición** | 0,149 | 0,425 / 0,462 | **0,478 / 0,496** | **[+0,02, +0,09] / [+0,01, +0,06]** | 3 de 3 | **APPROVED** |
| Dolor muscular | 0,279 | 0,422 / 0,415 | 0,430 / 0,412 | [−0,02, +0,03] / [−0,02, +0,02] | 2 de 3 | REJECTED |
| Fatiga | 0,164 | 0,349 / 0,361 | 0,363 / 0,367 | [−0,01, +0,04] / [−0,01, +0,03] | 3 de 3 | REJECTED (más revisiones por acierto; recall igual) |
| Bienestar | 0,175 | 0,231 / 0,262 | 0,253 / 0,262 | [+0,00, +0,05] / [−0,02, +0,02] | 3 de 3 | EXPERIMENTAL |

**Respuestas a las preguntas de la adenda (disposición + GPS):**

| Pregunta | Respuesta |
|---|---|
| ¿Se mantiene la mejora? | Sí. Mejor en los 3 periodos, incluidos los dos de 2021 (0,445 frente a 0,387 y 0,526 frente a 0,495) |
| ¿Aumenta el efecto? | En validación temporal, +0,053 (antes +0,05 sin significación). Por jugador, +0,034 |
| ¿Es significativa? | **Sí**: los dos IC 95 % quedan por encima de 0 |
| ¿Generaliza en el tiempo? | Sí, en los tres periodos posteriores a cada entrenamiento |
| Carga y utilidad operativa | 1,74 frente a 2,08 revisiones por acierto; recall al 10 % de 0,445 frente a 0,373 |

**Decisión** (regla del prerregistro):
- **Disposición + GPS:** se propone como **variante para los días con GPS**.
- **Producto:** **no cambia en esta iteración**. El modelo de producto es el de dolor muscular
  (sin GPS) y la disposición no se muestra hoy. Integrarla supone una decisión de producto:
  un segundo target y un modelo que solo existe en días con GPS. Queda pendiente.
- **Dolor muscular + GPS:** con 2021 vuelve a REJECTED. El "experimental" de 2020 no se
  sostuvo con más datos.

**Lesión + GPS:** en la ventana GPS hay 23 inicios observados, **18 con GPS la víspera,
menos de 20**. Por la regla prerregistrada no se entrena ningún modelo; solo se describen.

| Carga de 7 días antes del inicio | Mediana del percentil personal (2020: 13 casos) | (2020–2021: 18 casos) |
|---|---|---|
| Alta velocidad | 62,5 | 73,1 |
| Distancia | 66,7 | 69,3 |
| Aceleraciones y deceleraciones | 67,2 | 62,8 |
| Sprint | 85,2 | 84,4 |

El indicio se mantiene: la carga de los 7 días previos tiende a estar por encima de la
mediana del propio jugador, sobre todo en sprint. Son 18 casos y no hay contraste
estadístico, así que **no es evidencia predictiva**.

