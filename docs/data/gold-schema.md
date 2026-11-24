# Esquema de datos: Bronze → Silver → Gold (con GPS)

Este documento describe el diseño de capas tras incorporar los **datos objetivos (GPS)**
de SoccerMon. Para el detalle de la parte subjetiva ver [datos.md](datos.md); para el
linaje de cada métrica, [metric-lineage.md](metric-lineage.md).

## 1. Inventario de fuentes (verificado)

| Fichero (data/raw) | Comprimido | Descomprimido | Contenido | Granularidad | Jugadores | Fechas | MD5 vs Zenodo |
|---|---|---|---|---|---|---|---|
| `subjective.zip` | 0,7 MB | — | Carga sRPE, bienestar, molestias, enfermedad, partidos | jugador-día / sesión | 50 | ene-2020 → dic-2021 | coincide |
| `objective-TeamA-2020.zip` | 23,3 GB | 40,8 GB | 2.325 parquet, **un fichero por jugador-día** | 10 Hz GPS + ~100 Hz IMU | 28 | 1-jun → 6-dic-2020 (133 días) | coincide (`e70a71d0…`) |
| `objective-TeamB-2020.zip` | 16,4 GB | 28,4 GB | 1.837 parquet | idem | 20 | 1-jun → 13-dic-2020 (138 días) | coincide (`c68f9d77…`) |

| `objective-TeamA-2021.zip` | 31,0 GB | — | 3.113 parquet | idem | 33 (12 nuevos) | 1-feb → 16-nov-2021 (184 días) | coincide (`1c0de36a…`) |
| `objective-TeamB-2021.zip` | 28,4 GB | — | 2.800 parquet | idem | 33 (17 nuevos) | 1-feb → 24-nov-2021 (190 días) | coincide (`4676436c…`) |

**GPS 2021 (iteración 5).**
- **Ubicación:** los zips de 2021 se guardan **fuera de OneDrive y de Git**
  (`C:/Users/<usuario>/StatMedData/raw`) y el pipeline los encuentra con la variable
  `SOCCERMON_OBJECTIVE_DIR`.
- **Compatibilidad comprobada antes de unir** (`python -m src.ingestion.gps_compat` →
  `data/bronze/objective_compatibility.json`), con estos resultados:
  - mismas 17 columnas y tipos;
  - misma estructura `<año>/<año-mes>/<fecha>/…parquet`;
  - GPS a 10 Hz exactos;
  - velocidades en m/s (mediana 0,2–0,7, máximo 7–8,4);
  - mismo formato de ID `TeamX-<uuid>`;
  - **ninguna diferencia**.
- **Distribuciones de A:** 2021 coincide con 2020 (distancia mediana 4,7 frente a 4,9 km,
  velocidad máxima mediana de 24 km/h).
- **Hueco sin GPS:** no hay datos en enero ni en diciembre de 2021. Esos meses no tienen
  GPS, y no se infiere nada.

**Columnas de cada parquet objetivo:** `player_name, time (hh:mm:ss.f), lat, lon,
speed (m/s), heart_rate (lpm; 0 = sin banda), hacc, hdop, signal_quality, num_satellites,
inst_acc_impulse, accl_x/y/z, gyro_x/y/z`. El GPS va a 10 Hz exactos (desfases > 0,5 s:
0 %) y el IMU a ~100 Hz (10 filas por marca de tiempo). Un día típico son ~700.000 filas.

**Relación con los datos subjetivos:** la clave es `player_id` (`TeamX-<uuid>`) + fecha.
- 22 de 28 jugadores de A y 12 de 20 de B tienen también datos subjetivos.
- **14 jugadores solo tienen GPS** (6 A, 8 B): se añaden a la plantilla con códigos nuevos
  (A28–A33, B24–B31) sin renumerar a los existentes.
- El 60 % de los días con GPS tiene cuestionario y el 61 % tiene sRPE.

**Calidad del GPS:** 0 % de huecos de señal y 0 % de velocidades imposibles en los días
procesados; 11 jugador-días con menos de 10 minutos de registro se descartan. **Frecuencia
cardiaca** solo en 1.079 de 4.151 días (26 %, casi todo el equipo A) y a veces con un
valor constante de relleno (se trata como nulo): **no se usa como feature**.

## 2. Bronze

| Fuente | Qué se guarda | Por qué |
|---|---|---|
| Subjetiva | Copia byte a byte en `data/bronze/subjective/` + `manifest.json` (SHA-256 por fichero, MD5 del zip) | Pequeña: se puede copiar |
| Objetiva | Los zips **se quedan en `data/raw/` sin copiar ni extraer**; `data/bronze/objective_manifest.json` registra tamaño, nº de ficheros, tamaño descomprimido y MD5 | 70 GB descomprimidos no caben (76 GB libres) y la carpeta está en OneDrive |

## 3. Silver

| Tabla | Filas | Grano | Notas |
|---|---|---|---|
| `players` | 50 | jugador (subjetivo) | |
| `sessions` | 16.259 | sesión sRPE | |
| `wellness` | 17.008 | jugador-día | |
| `injury_reports` | 299 | jugador-día-zona | |
| **`gps`** | **4.151** | **jugador-día** | Agregado en streaming desde el zip (`src/ingestion/gps.py`) |

Cómo se agrega el GPS (`src/ingestion/gps.py`, umbrales en `src/utils/config.py`):

| Métrica | Definición |
|---|---|
| `total_distance_m` | Σ velocidad × 0,1 s (una muestra por marca de tiempo; huecos > 0,5 s no suman) |
| `gps_active_min` | Minutos entre el primer y el último movimiento > 1 m/s |
| `distance_per_min` | Distancia / minutos activos |
| `avg_speed_kmh`, `max_speed_kmh` | Media en movimiento y máximo; > 36 km/h = error de señal (descartado y contado) |
| `hsr_distance_m` | Distancia ≥ 18 km/h (umbral de fútbol femenino) |
| `sprint_distance_m`, `sprint_count` | Distancia ≥ 22,5 km/h; nº de sprints de ≥ 0,5 s |
| `accelerations`, `decelerations` | Esfuerzos > 2 m/s² (y < −2) de ≥ 0,5 s sobre la velocidad suavizada |
| `hr_mean`, `hr_max` | Solo con banda; constante = relleno → nulo |
| `gps_samples`, `gps_gap_share`, `gps_invalid_speed_share` | Control de calidad |

El procesado es **paralelo y reanudable** (`data/silver/gps_cache/`): la primera vez tarda
unos 4 minutos por equipo; después se reutiliza. **El GPS crudo nunca entra en Silver,
Gold ni Supabase**: solo estas métricas por jugador-día.

## 4. Gold

| Tabla | Filas | Grano | Cambio en esta iteración |
|---|---|---|---|
| `players` | **64** (era 50) | jugador | + 14 jugadores solo GPS; `gps_days`; equipos "Equipo A · extendido (GPS 2020)" |
| `player_days` | **27.911** (era 25.533) | jugador-día | Periodo observado incluye días GPS; + `has_gps` y 12 métricas GPS (nulas sin registro) |
| `player_sessions` | 16.259 | sesión sRPE | — |
| `injury_episodes` | 40 | episodio | — (las molestias solo vienen de la parte subjetiva) |

Decisiones:
- **Granularidad jugador-día** para todo: el GPS ya viene así y es el grano de las señales
  y del modelo. No se crea una tabla de sesiones GPS (un fichero = un día, sin separar
  sesiones).
- **Nulo ≠ 0**: un día sin GPS tiene métricas nulas en Gold. Las features rodantes
  (`src/features/`) sí suman 0 dentro del periodo con cobertura y son nulas fuera de él.
- El nombre del equipo indica que tiene datos objetivos, para distinguirlo en la app.

## 5. Features nuevas (carga externa)

| Feature | Definición | Cobertura |
|---|---|---|
| `distance_7d_sum`, `hsr_7d_sum`, `sprint_7d_sum`, `accdec_7d_sum` | Suma de 7 días (0 en días sin GPS dentro de la cobertura) | Nula si no hay GPS en 28 días |
| `max_speed_28d` | Máximo de 28 días | idem |
| `gps_days_7d` | Días con GPS en 7 | idem |
| `hsr_acwr` | Alta velocidad 7 d / (alta velocidad 28 d / 4) | idem |

## 6. Volumen final

| Capa | Tamaño en disco |
|---|---|
| `data/raw` | 39,8 GB (zips originales) |
| `data/bronze` | 3,6 MB |
| `data/silver` | 1,5 MB (+ 0,4 MB caché GPS) |
| `data/gold` | 0,6 MB |
| `data/monitoring` | 3,1 MB |

De 70 GB de GPS crudo a 0,4 MB de métricas: es la razón de agregar en el pipeline y no
cargar el crudo en ninguna base de datos.
