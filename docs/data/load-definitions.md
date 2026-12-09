# Carga: auditoría, estado del día y referencias

## 1. Problema encontrado (iteración 5)

El caso de A15 (31-dic-2021):

| Lo que se mostraba | Valor | Qué era en realidad |
|---|---|---|
| Carga semanal | 3.690 UA | Suma de 7 días, **con 2 días sin dato contados como 0** |
| Carga habitual | 1.043 UA | Media de sus semanas previas (84 días), **incluidas 4 semanas a 0** en las que el equipo entrenaba 5–7 días y él no registró sesiones |
| Cambio | +254 % | 3.690 / 1.043 − 1 |
| Ratio reciente/habitual | 2,50 | Media de 7 días ÷ media de 28 días (**otra referencia**: el último mes, que incluye la semana actual) |

**Tres errores conceptuales:**
1. **Sin dato = carga 0:** el Gold rellenaba con 0 todos los días sin sesión.
2. **Referencia hundida:** las semanas vacías por falta de registro, molestia o baja
   entraban en "lo habitual".
3. **Dos referencias con el mismo nombre:** "carga habitual" (referencia individual) y
   "reciente/habitual" (7:28).

**Magnitud:**
- de 13.720 jugador-días sin sesión, **11.024 eran días en los que el equipo sí entrenó**
  (≥ 3 compañeros con sesión);
- la mediana de jugadores registra sesión solo en el 55 % de esos días.

## 2. Estado del día (`day_state`, Gold)

| Estado | Regla | Carga del día | Días |
|---|---|---|---|
| `match` | sesión registrada en un día de partido (del equipo o reportado por él) | conocida | 989 |
| `training` | sesión registrada | conocida | 13.202 |
| `team_rest` | sin sesión y el equipo tampoco registró (< 3 jugadores) | **0 (dato)** | 2.695 |
| `injured` | sin sesión y episodio de molestias abierto | **desconocida** | 72 |
| `ill` | sin sesión y enfermedad reportada | **desconocida** | 9 |
| `no_data` | sin sesión mientras el equipo entrenaba | **desconocida** | 10.944 |

**Regla:** SIN DATO ≠ DESCANSO ≠ CARGA 0 ≠ LESIÓN.
- No se inventa ningún estado: SoccerMon no registra descanso confirmado, disponibilidad
  ni rehabilitación.
- La "lesión" son molestias autorreportadas, no diagnósticos.

## 3. Métricas de carga (nombres explícitos)

| Métrica | Fuente | Cálculo | Ventana | Interpretación |
|---|---|---|---|---|
| **Carga últimos 7 días** | sRPE (RPE × min) | Suma de los días con carga conocida | 7 días | Se publica con ≥ 4 días con dato, siempre con "x de 7 días con dato" |
| **Carga semanal habitual** | sRPE | Media de sus semanas previas con ≥ 6 días con dato y **ningún día de molestia** (desplazadas 7 días) | 12 semanas (mín. 4 semanas válidas) | Referencia individual. No se hunde por bajas ni por periodos sin registro |
| **× referencia** | — | Carga 7 días ÷ carga semanal habitual | — | Solo con ≥ 6 de 7 días con dato |
| **Promedio semanal últimos 28 días** | sRPE | Media diaria de 28 días × 7 | 28 días (≥ 21 con dato) | Contexto del último mes; incluye la semana actual. **No es la referencia individual** |
| **Ratio 7:28** | sRPE | Media diaria de 7 días ÷ media diaria de 28 días | 7 y 28 días | Ratio agudo:crónico acoplado; no es "× referencia" |
| Sesiones / minutos 7 días | sesiones registradas | Recuento | 7 días | Registradas (no se infieren las que faltan) |

**Señales de carga:** solo con ≥ 6 de 7 días con dato y una referencia válida.

## 4. Referencias de bienestar

- **Reportes que cuentan:** solo los reales; un día sin cuestionario no cuenta como valor.
- **Ventana:** sus 28 días previos, excluido el día de hoy, con un mínimo de 10 reportes.
- **Novedad:** se **excluyen los días dentro de un episodio de molestias**, para que "lo
  habitual" sea su estado normal.
- **Tras una ausencia larga:** no hay referencia ("Sin referencia suficiente"), en lugar de
  una referencia hecha con datos escasos.

## 5. Impacto de la corrección

| | Antes | Después |
|---|---|---|
| Días con "carga por encima de lo habitual" (≥ 2 desviaciones) | 1.170 | 446 |
| De los 1.170 anteriores, ya no marcados | — | 842 (739 porque la semana no tiene datos comparables) |
| Carga semanal habitual (mediana, días con ambas) | 2.533 UA | 2.799 UA (más alta en el 92 % de los días) |
| A15, 31-dic-2021 | 3.690 frente a 1.043 (+254 %) | 3.690 UA, **5 de 7 días con dato**, sin referencia válida → no se compara |
| Días activos con carga de 7 días publicable / comparable | 100 % / 100 % (con ceros falsos) | 87 % / 53 % |

**Coste:** con datos honestos hay menos días comparables. Es el dato real: muchos jugadores
no registran todas sus sesiones.

**GPS (corregido en la iteración final, commit `649997a`):** las variables GPS de 7 días
siguen ahora la misma regla que la carga interna:

- **Día conocido:** el jugador tiene registro GPS, o su equipo no registró GPS ese día
  (menos de 3 jugadores reales). En el segundo caso cuenta como 0 real.
- **Día desconocido:** el equipo sí registró y él no.
- **Suma:** exige ≥ 6 días conocidos (`gps_known_days_7d`); la referencia de alta velocidad
  usa solo semanas completas.

| | Antes | Después |
|---|---|---|
| Días con GPS que tienen suma de 7 días | 100 % | 80,6 % |
| Mediana de las sumas retiradas / conservadas | 13,4 km / 23,7 km | — |

Las sumas conservadas no cambian: la corrección solo retira los valores falsamente bajos. El
modelo Disposición + GPS se reevaluó con la puerta sin cambios y **sigue APPROVED**
([injury_final_results.md](../models/injury_final_results.md#2-corrección-gps-de-7-días-antes-de-entrenar)).
