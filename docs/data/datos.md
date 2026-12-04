# Datos: fuente, capas y calidad

Las cifras de este documento salen de ejecutar el pipeline sobre `subjective.zip` y del
notebook [`01_eda`](../../notebooks/01_eda/eda_soccermon.ipynb).

## 1. Fuente

| | |
|---|---|
| Dataset | **SoccerMon** — monitorización de dos equipos femeninos de élite noruegos, temporadas 2020 y 2021 |
| DOI / URL | `10.5281/zenodo.10033832` · <https://zenodo.org/records/10033832> (versión v1) |
| Artículo | Midoglu et al., *Scientific Data* 11, 553 (2024) |
| Licencia | **CC BY 4.0** (uso y redistribución con atribución) |
| Privacidad | Datos anonimizados por los autores (ids aleatorios, sin metadatos personales); consentimiento informado de las jugadoras para la publicación abierta; estudio aprobado por la autoridad noruega de protección de datos |
| Qué usamos | **Los 5 ficheros del registro** (única versión): `subjective.zip` (706 kB, autorreportes en la app PmSys) y los 4 zips GPS STATSports `objective-Team{A,B}-{2020,2021}.zip` (≈ 100 GB). MD5 verificado en los 5 |
| Cómo se usa el GPS | Se agrega en streaming a jugador-día (9.953 jugador-días). El GPS crudo (10 Hz) no entra en Git, Silver, Gold, Supabase ni Vercel |

Cómo se recogen los datos (según el artículo): las jugadoras reportan en una app la carga
**después de cada sesión** (duración y RPE 1–10), el bienestar **una vez al día**, y las
molestias/enfermedades **cuando ocurren** (tocando una silueta: un toque = dolor leve, doble
toque = dolor importante). No hay diagnóstico médico.

## 2. Estructura original (verificada)

| Carpeta | Ficheros | Formato |
|---|---|---|
| `training-load/` | `daily_load`, `weekly_load`, `atl`, `ctl28`, `ctl42`, `acwr`, `monotony`, `strain` (.csv) | Ancho: columna `Date` (`dd.mm.yyyy`) + una columna por jugadora; 731 días (01-01-2020 a 31-12-2021) |
| `training-load/` | `session.json` | Por jugadora, lista de sesiones `{srpe, rpe, duration, date}` (varias por día posibles) |
| `wellness/` | `fatigue`, `mood`, `readiness`, `sleep_duration`, `sleep_quality`, `soreness`, `stress` (.csv) | Ancho, con muchos huecos; primera columna con nombres tipo `Fatigue Data` |
| `injury/` | `injury.csv` (162 filas) | `player_name, type, timestamp`; `type` = JSON `{zona: severidad}` |
| `illness/` | `illness.csv` (15 filas) | `problems` = lista JSON de síntomas |
| `game-performance/` | `game-performance.csv` (248 filas) | Valoración 1–10 de equipo, ataque y defensa |

50 jugadoras: 27 del Equipo A y 23 del Equipo B (ids `TeamA-<uuid>` / `TeamB-<uuid>`).

## 3. Capas

### Bronze — `data/bronze/`
Copia **byte a byte** del original + `manifest.json` (DOI, versión, licencia, fecha de
ingesta, SHA-256 de cada fichero y comprobación del MD5 del zip contra el publicado en
Zenodo). Fuera de Git. En Git solo hay una **muestra real de 6 jugadoras**
(`data/samples/subjective/`, 729 kB) con el mismo formato.

### Silver — `data/silver/`
Tablas limpias, tipadas y en formato largo. Reglas (todas contadas en `quality_report.json`):

| Regla | Resultado |
|---|---|
| Fechas `dd.mm.yyyy` → fecha ISO; ancho → largo (una fila por jugadora-día) | 7 tablas |
| Sesiones con RPE 0, RPE > 10 o duración 0: no son una sesión realizada → se eliminan | 6 de 16.265 |
| sRPE recalculado como RPE × minutos | 0 discrepancias |
| Sesiones duplicadas exactas el mismo día: se **conservan** (el dataset las suma y no se puede saber si son error) y se marcan | 76 |
| Bienestar fuera de rango → nulo. Único caso: horas de sueño < 3 h o > 14 h | 19 valores |
| Días sin cuestionario: **no generan fila** (nulo, nunca 0) | 53,5 % de la rejilla original |
| Reportes de lesión: se separa cada zona; duplicados del mismo día/zona → se queda la severidad más alta | 162 filas → 299 reportes por zona en 156 jugadora-días |
| Partido duplicado para la misma jugadora y día → se queda uno | 1 |

### Gold — `data/gold/`
**Una fila = una jugadora en un día natural** dentro de su *periodo observado* (del primer
al último registro de cualquier tipo). 25.533 filas (de las 36.550 celdas de la rejilla
original: el resto son días en los que la jugadora aún no usaba la app o ya la había dejado).

| Tabla | Filas | Qué es cada fila |
|---|---|---|
| `player_days` | 25.533 | Jugadora-día: carga, bienestar, molestias, enfermedad, partido |
| `player_sessions` | 16.259 | Una sesión (RPE, minutos, sRPE) |
| `injury_episodes` | 40 | Un episodio de molestias |
| `players` | 50 | Una jugadora con su periodo observado y adherencia |

Gold **no contiene features de experimento**: las métricas derivadas se calculan después
(`src/features/`), para no tener que regenerar Gold en cada prueba.

#### Diccionario de `player_days`

| Columna | Tipo | Unidad / escala | Descripción | Nulos |
|---|---|---|---|---|
| `player_id` | texto | – | Id anonimizado de la jugadora | No |
| `team_id` | texto | A / B | Equipo | No |
| `date` | fecha | ISO | Día natural | No |
| `daily_load` | número | UA (sRPE) | Suma de RPE × minutos de sus sesiones; 0 si no hay sesión | No |
| `n_sessions` | entero | sesiones | Sesiones reportadas | No |
| `session_minutes` | número | min | Minutos totales | No |
| `rpe_mean` | número | 1–10 | RPE medio ponderado por duración | Sí: sin sesión |
| `rpe_max` | número | 1–10 | RPE máximo del día | Sí: sin sesión |
| `has_session` | booleano | – | Hay sesión reportada (falso = descanso **o** sesión no reportada) | No |
| `fatigue` | número | 1–5 (5 = muy fresca) | Fatiga percibida | Sí: no reportó |
| `mood` | número | 1–5 (5 = muy buen ánimo) | Estado de ánimo | Sí |
| `readiness` | número | 1–10 (10 = lista) | Disposición para entrenar | Sí |
| `sleep_duration_h` | número | horas (3–14) | Horas de sueño | Sí |
| `sleep_quality` | número | 1–5 (5 = muy buena) | Calidad del sueño | Sí |
| `soreness` | número | 1–5 (5 = sin dolor) | Dolor muscular | Sí |
| `stress` | número | 1–5 (5 = relajada) | Estrés | Sí |
| `wellness_reported` | booleano | – | Respondió el cuestionario | No |
| `injury_reported` | booleano | – | Reportó dolor/lesión ese día | No |
| `injury_areas` | texto | zonas separadas por `;` | Zonas reportadas | Sí |
| `injury_max_severity` | texto | minor / major | Dolor leve / importante | Sí |
| `injury_episode_id` | texto | – | Episodio al que pertenece el día | Sí |
| `in_injury_episode` | booleano | – | Día dentro de un episodio | No |
| `injury_onset` | booleano | – | Primer día de un episodio | No |
| `illness_reported` | booleano | – | Reportó síntomas de enfermedad | No |
| `illness_symptoms` | texto | síntomas separados por `;` | Síntomas | Sí |
| `match_reported` | booleano | – | La jugadora valoró un partido | No |
| `team_performance`, `offensive_performance`, `defensive_performance` | número | 1–10 | Valoraciones del partido | Sí: sin partido |
| `team_match_day` | booleano | – | Alguna jugadora del equipo reportó partido | No |

El mismo diccionario se guarda en `data/gold/data_dictionary.csv`, en la tabla
`data_dictionary` de Supabase y lo sirve la API (`/api/v1/meta`). Un test comprueba que
coincide con las columnas reales.

## 4. Hallazgos del EDA que fijan el diseño

1. **Cobertura irregular.** Dentro del periodo observado hay cuestionario el 66,6 % de los
   días y sesión el 55,6 %. La adherencia por jugadora va del 12 % al 99 % (mediana 73 %) y
   es menor en el Equipo B. → nulo ≠ 0; sin histórico suficiente no hay alerta.
2. **Granularidad diaria.** El 86 % de los días con carga tiene una sola sesión. → Gold
   jugadora-día + tabla de sesiones.
3. **Sentido de las escalas.** Todas correlacionan positivamente con *readiness* y, tras un
   día de carga alta, fatiga (3,07 → 2,90) y dolor muscular (2,85 → 2,62) bajan. →
   **más alto = mejor**. El artículo no detalla los extremos: es una inferencia empírica.
4. **Las 162 filas de lesión no son 162 lesiones**: son reportes diarios de 15 jugadoras
   (156 jugadora-días). La mayoría de huecos entre reportes son de 1–5 días. Agrupando con
   tolerancia de 7 días salen **40 episodios** (36 del Equipo A, 31 en 2020; 29 leves y 11
   con dolor importante; mediana 1,5 días, máximo 103). 33 tienen inicio observado.

   | Tolerancia (días) | 1 | 3 | **7** | 14 | 28 |
   |---|---|---|---|---|---|
   | Episodios | 104 | 63 | **40** | 29 | 27 |

5. **Sesgo de reporte.** El día del inicio de un episodio hay cuestionario en el 95 % de los
   casos (media global 67 %): lesión y bienestar se reportan en la misma app. Quien no
   responde no puede tener lesión registrada.
6. **Métricas precalculadas del dataset.** Nuestra implementación las reproduce: carga
   diaria 99,6 %, carga semanal 98,5 %, ATL 98,8 %, CTL28/42 98,6 %, ACWR 98,4 %, monotonía y
   strain 95,7 % (coincidencia ±1 %). Confirmado: ATL = media 7 d, CTL = media 28/42 d,
   ACWR = ATL/CTL28, monotonía = media/desviación poblacional 7 d, strain = carga semanal ×
   monotonía; todas con la ventana terminando en el propio día. Diferencia de criterio: el
   dataset rellena con 0 antes del primer registro; nosotros exigimos la ventana completa.

## 5. Lo que este dataset no tiene

Frecuencia cardiaca fiable (solo en el 26 % de los días GPS), CMJ, fuerza, movilidad,
asimetrías, disponibilidad oficial, RTP, diagnósticos, mecanismo de lesión, posición y edad. En la app aparecen como **"No disponible en este
dataset"**, nunca con datos inventados.

### Auditoría final de eventos (iteración final)

Sobre los 78 jugadores reales y 30.336 jugador-días:
- 40 episodios de molestias y **33 inicios observados**, en **12 jugadores**;
- dos jugadores acumulan 14 inicios;
- por equipo, A 30 y B 3; por año, 2020 24 y 2021 9; por gravedad, leve 23 e importante 10;
- 8 inicios con sesión GPS la víspera y 15 con GPS en los 7 días previos.

Los "210 positivos" del modelo de lesión son filas (hasta 7 por inicio), no 210 lesiones.
Detalle: [injury_final_results.md](../models/injury_final_results.md).

## 6. Riesgos y limitaciones

- **Autorreporte**: molestias y bienestar dependen de que la jugadora responda.
- **Sesgo**: 15 de 50 jugadoras concentran todas las molestias; 36 de 40 episodios son del Equipo A.
- **Sin final real de lesión**: el episodio termina en el último reporte.
- **Una cohorte** (dos equipos femeninos noruegos, 2020–2021, con COVID-19 de por medio).
- **Plan B si la fuente falla**: el zip está en Zenodo con DOI permanente y licencia abierta;
  la muestra versionada permite ejecutar todo el flujo sin descarga.
