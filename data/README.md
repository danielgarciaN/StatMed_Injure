# Datos

Los datos **no se versionan en Git** (salvo una muestra pequeña). Se regeneran con el pipeline.

| Carpeta | Contenido | En Git |
|---|---|---|
| `raw/` | `subjective.zip` descargado de Zenodo | No |
| `bronze/` | Copia intacta descomprimida + `manifest.json` (hashes, DOI, licencia, fecha) | No |
| `silver/` | Tablas limpias en formato largo + `quality_report.json` | No |
| `gold/` | `player_days` (jugadora-día), `player_sessions`, `injury_episodes`, `players`, diccionario | No |
| `monitoring/` | `player_features`, `signals`, `alerts` | No |
| `samples/subjective/` | Muestra real de 6 jugadoras con el mismo formato que el original | **Sí** |

## Cómo obtener los datos

1. Descarga `subjective.zip` (706 kB) de <https://zenodo.org/records/10033832>
   (SoccerMon, DOI `10.5281/zenodo.10033832`, licencia CC BY 4.0).
2. Cópialo en `data/raw/subjective.zip`.
3. Ejecuta `python -m pipeline.run`.

Sin descargar nada: `python -m pipeline.run --sample` usa la muestra versionada.

La muestra se regenera con `python scripts/make_sample.py`.

Atribución: Midoglu, C. et al. *SoccerMon: A Large-Scale Multivariate Soccer Athlete Health,
Performance, and Position Monitoring Dataset.* Scientific Data 11, 553 (2024). CC BY 4.0.

## Ficheros de referencia del club (opcionales)

SoccerMon no trae ficha del jugador ni configuración del staff. En un club real se aportarían
en `data/reference/` (fuera de Git). Si no existen, la aplicación muestra "sin dato" y usa el
perfil por defecto; **nunca se inventan valores**. Plantillas en `data/samples/reference/`.

| Fichero | Qué contiene | Lo usa |
|---|---|---|
| `player_attributes.csv` | Nombre, dorsal, posición (POR, DFC, LD, LI, MCD, MC, MP, EXT, DC), fecha de nacimiento, altura, peso, pierna (`right`/`left`/`both`), URL de foto | Pipeline → tabla `players` |
| `monitoring_profiles.json` | Perfil de seguimiento por jugador: métricas destacadas, ventana de referencia, límites, tests, fase de RTP | API en modo ficheros (en Supabase: `player_monitoring_profiles`) |
| `alert_reviews.csv` | Estado de revisión de alertas (`alert_id,status,reviewed_at,reviewed_by,note`) | API en modo ficheros (en Supabase: `alert_reviews`) |


## Datos GPS (opcional, ~100 GB)

Los zips objetivos de SoccerMon (`objective-TeamA-2020.zip`, `objective-TeamB-2020.zip`,
`objective-TeamA-2021.zip`, `objective-TeamB-2021.zip`) se descargan de
<https://zenodo.org/records/10033832>. Puedes dejarlos en `data/raw/` o, mejor, en una
carpeta fuera de OneDrive y de Git, e indicarla así:

```bash
export SOCCERMON_OBJECTIVE_DIR="C:/Users/<usuario>/StatMedData/raw"   # Windows: separa varias con ;
python -m src.ingestion.gps_compat      # comprueba la compatibilidad entre años
python -m pipeline.run                  # agrega en streaming (nunca extrae los zips)
```

El pipeline comprueba el MD5 de cada zip contra Zenodo (`data/bronze/objective_manifest.json`).
