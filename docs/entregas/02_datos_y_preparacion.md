# Entrega 02 · Datos y preparación

**Proyecto:** StatMed Injury, monitorización preventiva y apoyo a la decisión para el staff
de un equipo de fútbol · **Autor:** Daniel García Nilo · TFM Data Science / IA (Evolve)

> **En una frase:** a partir de un dataset científico abierto (SoccerMon) se construye un
> pipeline reproducible Bronze → Silver → Gold → features → señales que convierte autorreportes
> dispersos en una tabla **jugadora-día** limpia, documentada y probada, sobre la que trabaja
> la aplicación.

---

## 1. Del problema a los datos

| Problema (staff del club) | Qué datos hacen falta | Qué aporta SoccerMon |
|---|---|---|
| ¿Qué es habitual en cada jugadora? | Series diarias largas por persona | 2 temporadas (2020–2021), 50 jugadoras |
| ¿Ha cambiado su carga? | Carga interna por sesión | RPE × minutos (sRPE) por sesión |
| ¿Cómo responde a esa carga? | Bienestar diario | Fatiga, ánimo, disposición, sueño (h y calidad), dolor muscular, estrés |
| ¿Han aparecido molestias? | Reportes de dolor con fecha y zona | 162 reportes con zona y severidad |

**Fuente:** SoccerMon, Midoglu et al., *Scientific Data* 11, 553 (2024). DOI
`10.5281/zenodo.10033832`, licencia **CC BY 4.0**, anonimizado por los autores. Se usa solo
`subjective.zip` (706 kB); los ~99 GB de GPS quedan fuera de esta fase.

**Por qué este dataset y no los del club:** la conversación con un club profesional sirvió
para validar el problema, pero el acceso a sus datos dependía de trámites incompatibles con
los plazos. SoccerMon es real, público y citable, y es la base de trabajos de investigación
recientes (p. ej., el estudio DeepHit de *time-to-injury*, usado como referencia metodológica).

## 2. Arquitectura de datos

```mermaid
flowchart LR
    Z[(Zenodo<br/>subjective.zip)] -->|copia + MD5| B[Bronze<br/>original, sin tocar]
    B -->|tipado, ancho→largo,<br/>reglas de calidad| S[Silver<br/>7 tablas limpias]
    S -->|integración<br/>jugadora-día| G[Gold<br/>4 tablas]
    G -->|ventanas solo ≤ t| F[Features<br/>52 columnas]
    F --> M[Señales y alertas]
    M --> DB[(Supabase)]
```

Un comando ejecuta todo: `python -m pipeline.run` (o `--sample` con la muestra versionada,
sin descargar nada). Código en [`src/`](../../src/), orquestación en [`pipeline/run.py`](../../pipeline/run.py).

| Capa | Dónde | Qué garantiza |
|---|---|---|
| **Bronze** | `data/bronze/` | Copia byte a byte + `manifest.json` (DOI, versión, licencia, SHA-256 por fichero, MD5 del zip comprobado contra Zenodo). Fuera de Git |
| **Silver** | `data/silver/` | Tipos correctos, formato largo, IDs unificados, reglas de calidad contadas en `quality_report.json` |
| **Gold** | `data/gold/` | Una fila por jugadora y día natural dentro de su periodo observado, con diccionario de datos |
| **Features** | `data/monitoring/` | Métricas derivadas que solo usan datos ≤ t |

## 3. Estructura original (verificada en el EDA)

| Bloque | Formato original | Observación clave |
|---|---|---|
| `training-load/` | CSV anchos (fecha × jugadora) con carga diaria, semanal, ATL, CTL, ACWR, monotonía, strain + `session.json` | 731 días; varias sesiones por día posibles |
| `wellness/` | 7 CSV anchos, uno por indicador | Muchos huecos: el cuestionario no se responde todos los días |
| `injury/` | 162 filas con un JSON `{zona: severidad}` | Son **reportes diarios**, no lesiones |
| `illness/` | 15 filas con lista de síntomas | Muy escaso |
| `game-performance/` | 248 valoraciones de partido | Contexto: día de partido |

## 4. Limpieza (Silver): reglas y cuántas filas afectan

| Regla | Afecta a |
|---|---|
| Fechas `dd.mm.yyyy` → ISO; ancho → largo | 7 tablas |
| Sesión con RPE 0, RPE > 10 o duración 0 → no es sesión realizada, se elimina | 6 de 16.265 |
| sRPE recalculado como RPE × minutos | 0 discrepancias |
| Sesiones duplicadas exactas: se conservan y se marcan (no se puede saber si son error) | 76 |
| Sueño < 3 h o > 14 h → nulo | 19 valores |
| Día sin cuestionario → **sin fila** (nulo, nunca 0) | 53,5 % de la rejilla original |
| Lesión: una fila por zona; mismo día y zona → severidad más alta | 162 → 299 reportes en 156 jugadora-días |
| Partido duplicado → se queda uno | 1 |

## 5. Gold: decisiones de diseño

| Decisión | Por qué (evidencia del EDA) |
|---|---|
| **Granularidad jugadora-día** + tabla de sesiones | El 86 % de los días con carga tiene una sola sesión; el bienestar es diario |
| **Periodo observado por jugadora** (del primer al último registro) | Fuera de ese periodo no "descansa": simplemente no usa la app. Se pasa de 36.550 celdas a 25.533 filas reales |
| **Episodios de molestias** agrupando reportes con tolerancia de 7 días | 162 filas ≠ 162 lesiones: son reportes repetidos del mismo problema. Con 7 días → **40 episodios** en 15 jugadoras (tabla de sensibilidad 1/3/7/14/28 días en [datos.md](../data/datos.md)) |
| **Escalas: más alto = mejor** | El artículo no lo detalla. Comprobado empíricamente: todas correlacionan positivamente con *readiness* y bajan tras días de carga alta |
| **Features fuera de Gold** | Gold es estable; las features pueden cambiar sin regenerar la capa |

| Tabla Gold | Filas | Cada fila es |
|---|---|---|
| `player_days` | 25.533 | Una jugadora en un día: carga, bienestar, molestias, enfermedad, partido |
| `player_sessions` | 16.259 | Una sesión (RPE, minutos, sRPE) |
| `injury_episodes` | 40 | Un episodio de molestias |
| `players` | 50 | Jugadora con su periodo observado y adherencia |

Diccionario completo (31 columnas, tipo, unidad, escala y nulos): [datos.md §3](../data/datos.md).
Se publica también en `data/gold/data_dictionary.csv`, en Supabase y en la API.

## 6. Hallazgos del EDA que condicionan todo lo demás

Notebook: [`01_eda/eda_soccermon.ipynb`](../../notebooks/01_eda/eda_soccermon.ipynb).

1. **Cobertura irregular**: cuestionario el 66,6 % de los días y sesión el 55,6 %. Adherencia
   por jugadora del 12 % al 99 % (mediana 73 %). → *nulo ≠ 0*, y sin histórico suficiente no
   se alerta.
2. **Las molestias son raras y están concentradas**: 15 de 50 jugadoras, 36 de 40 episodios en
   el Equipo A. → condiciona la viabilidad del ML (entrega 03).
3. **Sesgo de reporte**: el día que empieza una molestia hay cuestionario el 95 % de las
   veces (media 67 %). Quien no responde no puede tener molestia registrada.
4. **Nuestras métricas reproducen las del dataset** (carga 99,6 %, ACWR 98,4 %, monotonía
   95,7 % de coincidencia). Diferencia de criterio: exigimos ventana completa en lugar de
   rellenar con 0.

## 7. Features de monitorización

Regla de oro: **la fila del día *t* solo usa datos de días ≤ *t*** (comprobado con tests).

| Grupo | Ejemplos | Uso |
|---|---|---|
| Carga | carga 7/28 d, ATL, CTL28/42, ACWR, monotonía, strain, sesiones, minutos | Contexto y señales |
| Referencia individual | valor habitual = media de **sus** 28 días previos (sin hoy, mínimo 10 respuestas) y su variación | Núcleo del producto: compararla consigo misma |
| Cambio | distancia de hoy a su habitual, medias de 7 días | Señales de bienestar |
| Adherencia | cuestionarios sin responder | Calidad del dato |
| Historial | episodios previos, días desde la última molestia | Contexto y ML |

Detalle con ejemplo numérico real: [features_y_senales.md](../methodology/features_y_senales.md).

## 8. Calidad y reproducibilidad

- **Tests** (`pytest`, 51 en verde): transformaciones del pipeline, cálculos de features,
  anti-leakage, señales, umbrales y contrato de la API.
- **Muestra real de 6 jugadoras** en `data/samples/` (729 kB) para ejecutar todo el flujo sin
  descargar el dataset; la CI la usa.
- **Datos grandes fuera de Git**; `.env` y secretos nunca versionados.
- Carga en Supabase idempotente: `python -m pipeline.run --load`.

## 9. Limitaciones de los datos

Molestias **autorreportadas** (no diagnósticos, sin fecha de alta) · una sola cohorte
(2 equipos femeninos noruegos, 2020–2021, con COVID-19 de por medio) · sin GPS, tests
físicos, disponibilidad oficial, posición ni edad en esta fase. La aplicación muestra esos
huecos como **"No disponible en este dataset"**, nunca con valores inventados.

**Siguiente paso de datos:** agregar el GPS por sesión (distancia, alta velocidad, sprint,
aceleraciones) sin cargar las filas crudas en la base de datos.
