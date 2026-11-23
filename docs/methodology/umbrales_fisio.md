# Umbrales de revisión: propuesta de fisioterapia contrastada con los datos

> Documento escrito desde el punto de vista de un fisioterapeuta / preparador físico de
> club. Responde a la pregunta *"¿a partir de qué números empiezo a preocuparme?"* y comprueba
> cada número con SoccerMon. Código: [`src/evaluation/thresholds.py`](../../src/evaluation/thresholds.py)
> · resultados: [`models/results/thresholds.json`](../../models/results/thresholds.json) ·
> notebook: [`03_models`](../../notebooks/03_models/modelos_y_evaluacion.ipynb) §6.
> Reproducir: `python -m src.evaluation.thresholds` (~1 min).

## Resumen en 30 segundos

1. **El número que más importa no es de carga: son los días desde la última molestia.** Si
   una jugadora ha reportado dolor en los **últimos 14 días**, la probabilidad de que empiece
   un nuevo episodio en la semana siguiente es del **17–21 %**. Si no ha reportado nunca,
   del **0,2 %**. Es la única regla que se sostiene con claridad en estos datos.
2. Los umbrales clásicos de carga (**ACWR > 1,5**, **subida semanal > 15 %**, **carga en el
   10 % más alto**) **no marcan más molestias** en esta cohorte (riesgo relativo ≈ 1).
   Los mantengo como **contexto para decidir la carga**, no como alerta de lesión.
3. Hay **indicios, no pruebas**, para tres señales: **disposición ≤ 5/10** (×3),
   **monotonía > 2,0** y **strain alto** (×1,8). Merecen una pregunta, no una decisión.
4. Propuesta: semáforo con **rojo = molestia reciente**, **ámbar = indicios + cambios frente
   a lo habitual**, y la carga como **zonas de referencia** en las gráficas.

**Lo que este documento NO es:** un umbral clínico validado ni una predicción de lesión. Es
la propuesta de criterio de un profesional, puesta a prueba con los datos disponibles
(molestias autorreportadas, 2 equipos, 30 inicios de episodio utilizables, sin GPS).

---

## 1. Cómo se han puesto a prueba los números

| | |
|---|---|
| Unidad | Jugadora-día, con los datos disponibles al cierre del día |
| Desenlace | **Empieza un episodio de molestias en los 7 días siguientes** (el mismo del experimento de ML) |
| Conjunto | 23.572 jugadora-días de 50 jugadoras; 210 positivos (**0,89 %** = tasa base) |
| Exclusiones | Días dentro de una molestia, primeros 28 días de cada jugadora, finales sin 7 días observados |
| Medida | **Riesgo relativo (RR)** = tasa de inicio de molestias los días que la regla se cumple ÷ tasa los días que no |
| Incertidumbre | IC 95 % por **bootstrap de jugadoras** (2.000 remuestreos): los días de una misma jugadora no son independientes |
| Cómo leerlo | RR = 1 → la regla no separa nada. Solo cuenta si **todo el IC queda por encima de 1** |

Los umbrales se fijaron **antes** de mirar el resultado, a partir de la literatura y de la
práctica habitual. No se ha buscado el corte que mejor sale (eso sería sobreajustar).

## 2. Resultado regla por regla

![Riesgo relativo por umbral](img/umbrales_riesgo_relativo.png)

| Grupo | Regla (umbral) | Origen | % días marcados | Inicio con / sin regla | RR [IC 95 %] | Veredicto |
|---|---|---|---|---|---|---|
| Historial | **Molestia en las últimas 4 semanas** | Lesión previa: factor de riesgo más consistente | 3,2 % | 12,0 % / 0,52 % | **23,0 [10,1–62,5]** | **Sólida** |
| Historial | Algún episodio previo | Historial de lesión | 34,6 % | 2,2 % / 0,23 % | **9,4 [2,8–44,2]** | Sólida (señala personas, no momentos) |
| Bienestar | Disposición ≤ 5 de 10 | Escala 1–10 | 9,4 % | 2,3 % / 0,75 % | 3,0 [0,9–7,3] | Indicio, al límite |
| Carga | Strain 7 d en el 10 % más alto del equipo | Foster 1998 | 8,2 % | 1,6 % / 0,83 % | 1,9 [0,5–4,4] | Indicio débil |
| Carga | Monotonía > 2,0 | Foster 1998 | 6,6 % | 1,5 % / 0,85 % | 1,8 [0,5–3,6] | Indicio débil |
| Bienestar | Estrés alto (≤ 2 de 5) | Escala 1–5 | 5,5 % | 1,4 % / 0,86 % | 1,6 [0,5–3,7] | Sin evidencia |
| Bienestar | Por debajo de su habitual (regla de la app) | Comparación individual | 3,9 % | 1,3 % / 0,87 % | 1,5 [0,2–6,0] | Sin evidencia |
| Exposición | Vuelta tras ≥ 10 días sin entrenar (1ª semana) | Reincorporación | 4,2 % | 1,2 % / 0,88 % | 1,4 [0–3,8] | Sin evidencia (1 jugadora) |
| Descanso | 7 días seguidos con sesión | ≥ 1 día libre por microciclo | 9,9 % | 1,0 % / 0,88 % | 1,2 [0,3–2,6] | Sin evidencia |
| Carga | Infracarga: ACWR < 0,8 | Gabbett 2016 | 25,0 % | 1,0 % / 0,86 % | 1,1 [0,7–2,0] | Sin evidencia |
| Bienestar | Fatiga alta (≤ 2 de 5) | Escala 1–5 | 10,4 % | 1,0 % / 0,88 % | 1,1 [0,4–2,3] | Sin evidencia |
| Adherencia | ≥ 4 cuestionarios sin responder en 7 d | Sin información no hay vigilancia | 28,9 % | 0,95 % / 0,86 % | 1,1 [0,2–2,5] | Sin evidencia |
| Carga | **Pico de carga: ACWR > 1,5** | Gabbett 2016 ("zona de peligro") | 9,1 % | 0,93 % / 0,89 % | **1,0 [0–2,2]** | **No se sostiene** |
| Bienestar | Dolor muscular alto (≤ 2 de 5) | Escala 1–5 | 23,0 % | 0,87 % / 0,90 % | 1,0 [0,3–2,1] | Sin evidencia |
| Carga | Carga semanal en el 10 % más alto del equipo | Percentil de grupo | 9,9 % | 0,85 % / 0,90 % | 1,0 [0,1–2,2] | No se sostiene |
| Carga | **Subida semanal > 15 %** | Regla del 10–15 % | 27,6 % | 0,83 % / 0,91 % | **0,9 [0,6–1,5]** | **No se sostiene** |
| Exposición | ≥ 6 sesiones en 7 días | Densidad alta | 42,2 % | 0,78 % / 0,97 % | 0,8 [0,3–2,0] | No se sostiene |
| Carga | Carga semanal > habitual + 2 variaciones (regla de la app) | Comparación individual | 4,7 % | 0,71 % / 0,90 % | 0,8 [0–1,7] | No se sostiene |
| Intensidad | ≥ 3 sesiones con RPE ≥ 8 en 7 días | Alta intensidad acumulada | 5,0 % | 0,51 % / 0,91 % | 0,6 [0–1,8] | No se sostiene |
| Bienestar | Sueño < 7 h (media 7 d) | Milewski 2014 | 1,7 % | 0,74 % / 0,89 % | 0,8 [0–3,3] | Casi nunca ocurre |
| Exposición | Sesión > 120 min en la semana | > partido + calentamiento | 1,8 % | 0 % | — | Casi nunca ocurre; 0 casos |

**Comprobación de confusión.** ¿La disposición baja o la monotonía "funcionan" solo porque
coinciden con jugadoras que ya tenían molestias? Repitiendo el análisis **solo en días sin
molestia en las 4 semanas previas**: disposición baja RR 2,2 [0,3–7,3], monotonía 2,2
[0,2–6,9], subida semanal 1,4 [0,8–2,8], ACWR > 1,5 0,8 [0–1,6]. Ninguna se vuelve
concluyente. Lo mismo dice el experimento de ML: sin el historial de molestias, carga y
bienestar no ordenan mejor que el azar ([modelado.md](../models/modelado.md)).

## 3. El hallazgo principal: la ventana tras una molestia

| Días desde la última molestia | Jugadora-días | Inicios en 7 días | **Tasa** | × tasa base (0,89 %) |
|---|---|---|---|---|
| Nunca ha reportado | 15.414 | 35 | **0,2 %** | × 0,3 |
| **1–7 días** | 231 | 48 | **20,8 %** | **× 23** |
| **8–14 días** | 191 | 33 | **17,3 %** | **× 19** |
| 15–28 días | 335 | 10 | 3,0 % | × 3 |
| 29–60 días | 735 | 35 | 4,8 % | × 5 |
| Más de 60 días | 6.666 | 49 | 0,7 % | × 0,8 |

Lectura de fisio: **las dos primeras semanas después de una molestia son la zona roja**. Es
lo que se ve en clínica: recaídas, compensaciones y molestias en la zona vecina mientras el
tejido aún no tolera la carga completa. A partir de la 3.ª semana baja mucho, pero se
mantiene **3–5 veces por encima de lo normal hasta los 2 meses**.

Cautela honesta: parte del efecto es de definición. Dos reportes separados por más de 7 días
cuentan como episodios distintos, así que una molestia que "reaparece" a los 10 días puede
ser el mismo problema. Para el staff da igual: en ambos casos hay que revisarla.

## 4. Propuesta de semáforo (lo que yo pondría en el club)

### Rojo · revisar antes de entrenar

| Criterio | Número | Por qué |
|---|---|---|
| Molestia reportada recientemente | **≤ 14 días** desde la última | 17–21 % de inicio en 7 días (× 19–23) |
| Molestia importante hoy | severidad "importante" | Dato directo de la jugadora |
| Vuelta a carga tras molestia | ≤ 14 días desde la molestia **y** carga semanal por encima de su habitual | Combinación con 8,6 % de inicios; es el momento de progresar con control |

Acción: valoración del fisio (exploración, test funcional de la zona), sesión adaptada o
progresión controlada de la carga, nuevo control a las 48 h.

### Ámbar · preguntar y ajustar

| Criterio | Número | Por qué |
|---|---|---|
| Molestia en las últimas 2–8 semanas | **15–60 días** desde la última | × 3–5 la tasa base |
| Disposición para entrenar baja | **≤ 5 de 10** | Indicio (RR 3,0, al límite de la significación) |
| Bienestar por debajo de lo habitual en ella | ≤ habitual − 2 variaciones (o 3 respuestas seguidas fuera de rango) | Regla individual actual de la app: detecta cambios, no predice |
| Carga monótona | **Monotonía 7 d > 2,0** | Foster; indicio débil aquí |
| Strain alto | **> P90 de su equipo** (≈ 6.700 UA Equipo A; 5.600 UA Equipo B) | Foster; indicio débil aquí |
| Sin día libre | **7 días seguidos** con sesión | Criterio de recuperación; sin efecto medible aquí |

Acción: conversación breve con la jugadora y, si se confirma, ajustar volumen o intensidad
de la sesión. No es una decisión de disponibilidad.

### Contexto · zonas de referencia en las gráficas (no alertan)

Para planificar la carga uso referencias **de la propia cohorte** (percentiles del Equipo A;
el B entre paréntesis), no números universales:

| Variable | Habitual (P25–P75) | Alta (P75–P90) | Muy alta (> P90) |
|---|---|---|---|
| Carga semanal (sRPE, UA) | 1.430–2.990 (0–2.650) | 2.990–3.550 (2.650–3.320) | **> 3.550** (> 3.320) |
| ACWR 7:28 | 0,80–1,18 (0,69–1,22) | 1,18–1,44 (1,22–1,65) | **> 1,44** (> 1,65); pico > 1,5 |
| Monotonía 7 d | 0,96–1,60 (0,81–1,42) | 1,60–1,99 (1,42–1,74) | **> 2,0** |
| Minutos en 7 días | 270–520 (0–420) | 520–600 (420–510) | **> 600** (> 510) |
| Sesiones en 7 días | 4–7 (0–6) | 7–8 | **≥ 8** |
| RPE medio 7 días | 5,0–6,3 (5,8–7,0) | 6,3–6,9 (7,0–7,6) | **> 6,9** (> 7,6) |
| Horas de sueño (media 7 d) | 7,9–8,6 (7,6–8,3) | — | **< 7,5** = P10 (< 7,25) |
| Subida semanal | — | > 15 % | > 30 % |

Por qué la carga va como contexto y no como alerta: en estos datos **ninguno de esos
umbrales se asocia a más molestias**. Sigue siendo útil para el preparador físico (planificar,
evitar picos, repartir la carga), pero mostrar "riesgo alto" por un ACWR de 1,6 sería
afirmar algo que los datos no respaldan.

## 5. Qué cambia en la aplicación (implementado en las reglas v2)

1. **Nueva señal "molestia reciente" (rojo ≤ 14 días, ámbar 15–60 días)** en la ficha, la
   plantilla y el dashboard. Es el único cambio con evidencia clara y coincide con el
   baseline ganador del experimento de ML.
2. **Bandas de referencia** (P75/P90 del equipo) en las gráficas de carga semanal, ACWR y
   monotonía, rotuladas como "zona alta / muy alta para este equipo".
3. **Disposición ≤ 5/10** como aviso ámbar explícito, además de la comparación con su habitual.
4. Mantener el texto: *"son referencias para revisar, no umbrales clínicos validados"*.

**Estado:** implementado en `RULES_VERSION = "2026.11-v2"`. Los puntos 1 y 2 tal cual. El 3
con un ajuste: la disposición ≤ 5 **acompaña** a otras señales pero no genera alerta sola,
porque si alertara sola las alertas subirían del 14,5 % al 20,3 % de los jugadora-días con
una evidencia que es solo un indicio. Los días 15–60 tras una molestia aparecen como
"En seguimiento" en el contexto de la alerta. Todo debe validarse con el fisioterapeuta del
club antes de fijarlo (ver [producto.md](../product/producto.md)).

## 6. Lo que falta para medir mejor

| Dato | Para qué umbral | Estado |
|---|---|---|
| GPS (HSR, sprint, aceleraciones) | Picos de alta velocidad, que la literatura asocia a lesión muscular | En SoccerMon (99 GB), no incorporado |
| Diagnóstico y fecha de alta | Separar recaída de lesión nueva; tiempo de baja real | No público |
| Tests (CMJ, Nordic, asimetrías) | Fatiga neuromuscular, déficit de fuerza | No disponible |
| Disponibilidad oficial / RTP | Saber cuándo vuelve a carga completa | No disponible |

## Referencias

- Foster C. *Monitoring training in athletes with reference to overtraining syndrome*. Med Sci Sports Exerc, 1998.
- Gabbett TJ. *The training–injury prevention paradox*. Br J Sports Med, 2016.
- Impellizzeri FM et al. *Acute:chronic workload ratio: conceptual issues and fundamental pitfalls*. Int J Sports Physiol Perform, 2020.
- Milewski MD et al. *Chronic lack of sleep is associated with increased sports injuries in adolescent athletes*. J Pediatr Orthop, 2014.
- Piggott B et al. *The relationship between training load and incidence of injury and illness over a pre-season at an Australian Football League club*. J Aust Strength Cond, 2009.
- Midoglu C et al. *SoccerMon*. Scientific Data, 2024.
