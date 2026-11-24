# Metodología: métricas derivadas, señales y alertas

Código: [`src/features/monitoring_features.py`](../../src/features/monitoring_features.py),
[`src/monitoring/`](../../src/monitoring/), [`src/alerts/build.py`](../../src/alerts/build.py).
Validación: notebook [`02_features`](../../notebooks/02_features/senales_validacion.ipynb).

## Principio

**Cada jugadora se compara con su propio histórico**, no con el equipo ni con un umbral
universal. Nada de "RPE > 7 = peligro para todas".

```
datos limpios → métricas derivadas → referencia individual → SEÑALES → alerta (nivel de atención) → staff
```

## 1. Métricas derivadas (features)

Regla de oro: **la fila del día *t* solo usa datos de días ≤ *t***.

| Grupo | Métrica | Definición |
|---|---|---|
| Carga | `load_7d_sum`, `load_28d_sum` | Suma de carga de los últimos 7 / 28 días (incluye hoy) |
| | `atl_7d`, `ctl_28d`, `ctl_42d` | Media diaria de 7 / 28 / 42 días |
| | `acwr` | `atl_7d / ctl_28d` (nulo si la carga de 28 días es 0) |
| | `monotony_7d`, `strain_7d` | Media 7 d ÷ desviación 7 d; carga semanal × monotonía |
| | `sessions_7d`, `minutes_7d`, `rpe_mean_7d` | Exposición e intensidad de la semana |
| | `days_since_last_session` | Días desde la última sesión |
| | `load_7d_usual`, `load_7d_usual_std`, `load_7d_z` | Su carga semanal habitual: media y variación de sus semanas previas (12 semanas, desplazadas 7 días para no solaparse con la actual; mínimo 28 días) |
| Bienestar (×7 indicadores) | `<x>_usual`, `<x>_usual_std` | **Valor habitual**: media y variación de sus respuestas en los **28 días anteriores, sin contar hoy**; mínimo 10 respuestas |
| | `<x>_z` | Distancia de hoy a lo habitual, en variaciones personales |
| | `<x>_7d_mean` | Media de los últimos 7 días (mínimo 3 respuestas) |
| Adherencia | `wellness_missing_7d`, `wellness_reports_28d` | Cuestionarios sin responder |
| Historial | `past_injury_count`, `days_since_last_injury`, `injury_days_28d` | Solo episodios y días **anteriores** a hoy |

Decisiones:

- **Ventana completa obligatoria.** Sin 7 (o 28, 42) días observados la métrica es nula; no
  se rellena con ceros.
- **Suelo de variación.** Si una jugadora marca siempre lo mismo, su desviación sería ~0 y
  cualquier cambio parecería enorme. Suelo: 0,5 puntos en escalas 1–5, 1 punto en
  *readiness*, 0,75 h en sueño y el 15 % de su carga semanal habitual.
- **Sin referencia suficiente → no se alerta.** Con menos de 10 respuestas en 28 días la
  jugadora aparece como "sin referencia suficiente". El 92 % de los cuestionarios tiene referencia.
- **ACWR, ATL, CTL, monotonía y strain** se calculan y se enseñan como contexto, pero **no hay
  ninguna regla "ACWR alto = lesión"**.

## 2. Señales

Una **señal** = "hoy este dato se sale de lo que es normal para ella". No es una lesión ni
una predicción.

| Señal | Cuándo se genera | Nivel |
|---|---|---|
| `wellness_below_usual` | Un indicador de bienestar cae más de **2** variaciones personales por debajo de su valor habitual | Atención. **Prioridad** si supera 3 variaciones o lleva 3 respuestas seguidas fuera de rango |
| `load_above_usual` | Su carga semanal supera en más de **2** variaciones su carga semanal habitual | Atención. Prioridad si supera 3 |
| `complaint_reported` | La jugadora reportó dolor ese día (dato directo) | Atención si leve; prioridad si importante |
| `illness_reported` | Reportó síntomas de enfermedad (dato directo) | Atención |
| `recent_complaint` | Reportó una molestia hace **1–14 días** (fuera del episodio abierto). Ver [umbrales_fisio.md](umbrales_fisio.md) | **Prioridad** |
| `readiness_low` | Disposición para entrenar **≤ 5 de 10** (valor absoluto) | Atención, **solo acompañando a otra señal**: no genera alerta por sí sola |

En bienestar solo se señala el cambio **a peor** (todas las escalas: más alto = mejor).

## 3. Alertas (motor de alertas)

Las alertas **no existen en el dataset**: son una salida del sistema
(`src/alerts/build.py`). Cada señal lleva **categoría** (carga, bienestar, molestias,
enfermedad) y **sentido** (sube / baja); si dos señales describen el mismo hecho (disposición
baja y disposición peor que su rango), se conserva una. Una **alerta por jugador y día**
agrupa sus señales, se titula por categorías ("Carga + Bienestar") y nace **pendiente** (su
estado de revisión se guarda en `alert_reviews`). Nivel: el más alto de sus señales, o
**prioridad** si coinciden 3 o más. Cada alerta explica, con plantillas en español:

- **qué** se detectó y **valor actual**;
- **valor habitual** y **rango habitual** (habitual ± 1 variación personal);
- **desde cuándo** (racha de respuestas fuera de rango);
- **contexto**: carga de los últimos 7 días frente a la habitual, molestias recientes,
  cuestionarios respondidos, día de partido.

En la aplicación, una alerta está **vigente 2 días** (hoy y ayer) y una jugadora sin sesión
ni cuestionario en 7 días aparece como "sin datos recientes" (gris).

## 4. Ejemplo numérico real

Jugadora del Equipo A, 16-jun-2020, indicador *estado de ánimo* (1–5, 5 = muy buen ánimo):

1. En sus 28 días anteriores respondió 28 veces: media **4,32**, desviación **0,61** (por
   encima del suelo de 0,5).
2. Rango habitual = 4,32 ± 0,61 → **3,71 – 4,93**.
3. Hoy marca **3,0**. Distancia: (3,0 − 4,32) / 0,61 = **−2,16** variaciones → supera el
   umbral de 2 → **señal de atención**.
4. Es su tercera respuesta seguida fuera de rango (desde el 14 de junio) → **prioridad**.
5. Texto que ve el staff: *"Estado de ánimo peor que su rango habitual: 3,0 frente a 4,3
   habituales (rango 3,7–4,9; escala 1-5 (5 = muy buen ánimo)). Fuera de su rango en sus
   últimos 3 reportes, desde el 14 jun 2020."*

## 5. Reglas configurables y versionadas

Todos los umbrales están en [`src/monitoring/config.py`](../../src/monitoring/config.py) con
`RULES_VERSION = "2026.11-v2"`, que se guarda en cada señal y alerta y la API publica en
`/api/v1/meta`. **Son heurísticas de producto, no umbrales clínicos validados.**

Calibración (decisión A4): con umbral de 1,5 variaciones había alerta en el 25 % de los
jugadora-días; con 2,0 queda en el **12,8 %** (reglas v1): de media 3,2 alertas al día en el Equipo A
(plantilla media de 21) y 1,5 en el Equipo B. Se eligió 2,0 porque es una carga de revisión
asumible. Es el parámetro que más conviene validar con el fisioterapeuta.

Reglas v2 (decisión A5): se añade el semáforo de fisio. Con la molestia reciente las alertas
pasan al **14,5 %** (3,7 al día en el Equipo A). Si la disposición ≤ 5 alertara sola subirían
al 20,3 %; como su evidencia es solo un indicio, acompaña a otras señales sin crear alertas.

## 6. Lenguaje para el staff

| En el código | En la interfaz |
|---|---|
| media móvil previa (baseline) | Valor habitual |
| media ± k·desviación | Rango habitual |
| z-score ≤ −2 | Peor que su rango habitual / Cambio que conviene revisar |
| media 7 días | Media últimos 7 días |
| racha | "desde el…" |

Un test comprueba que los textos no contienen "z-score", "desviación estándar", "baseline"
ni "anomalía".

## 7. Validación cualitativa (qué señalaba el sistema antes de molestias pasadas)

Sin presentarlo como predicción: de los 33 episodios con inicio observado, **13 (39 %)**
tuvieron alguna señal de bienestar o carga en los 7 días previos. La proporción base de una
semana cualquiera sin episodio es del **46 %**. Es decir, **las señales no anticipan las
molestias en estos datos**. Su valor es otro: avisar de que algo ha cambiado para esa
jugadora y explicarlo, para que el staff pregunte. Es coherente con el experimento de ML
([modelado.md](../models/modelado.md)).
