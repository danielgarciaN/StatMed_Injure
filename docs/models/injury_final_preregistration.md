# Modelo de lesión · iteración final (prerregistro)

**Escrito y guardado en un commit ANTES de ejecutar los experimentos de esta iteración.**
Es la última iteración del modelo de lesión antes de la entrega. Termina en una decisión
definitiva: integrarlo (A) o retirarlo de la aplicación y conservar la investigación (B).

## 1. Datos (auditados antes de entrenar)

- **SoccerMon completo:** el registro de Zenodo 10033832 tiene una sola versión y 5 ficheros
  (subjetivo + 4 zips GPS). Están todos descargados, con el MD5 verificado y procesados.
  No falta ninguno.
- **Perfiles sintéticos de validación:** excluidos de todo entrenamiento, selección y
  evaluación (`real_only`).
- **Eventos:** 33 inicios de episodio observados, en 12 jugadores (dos acumulan 14). 30 son
  del Equipo A y 3 del B; 24 de 2020 y 9 de 2021. La duración mediana es de 1 día.
- **Cobertura GPS:** 8 inicios con sesión GPS la víspera y 15 con alguna sesión GPS en los
  7 días previos.
- **Qué es el evento:** molestias **autorreportadas** con zona y gravedad (leve /
  importante). No son diagnósticos y no hay mecanismo (agudo / sobrecarga / contacto). No se
  modelan subtipos: la gravedad "importante" tiene 10 inicios.

## 2. Corrección de datos previa (se aplica a todos los modelos)

Las variables GPS de 7 días contaban como 0 un día sin registro GPS. Pasan a la misma regla
que la carga interna:

- **Día conocido:** día con GPS, o día de descanso del equipo (0 real).
- **Desconocido en el resto:** sesión sin GPS, sin dato, molestia o enfermedad.
- **Mínimos:** las sumas de 7 días exigen ≥ 6 días conocidos. La referencia de alta velocidad
  usa solo semanas con ≥ 6 días conocidos.

Como cambia las variables del modelo **Disposición + GPS**, se repite su evaluación con el
protocolo de la adenda (`4371b85`) y la puerta v2 sin cambios:

- **Sigue APPROVED:** se actualiza.
- **No sigue APPROVED:** se retira de la aplicación.

Se guarda la comparación con la versión anterior.

## 3. Targets

- **Principal (sin cambios):** inicio de un episodio en los próximos **7 días**.
- **Secundarios (descriptivos):** 1, 3 y 5 días.
- **Supervivencia:** tiempo hasta el siguiente inicio, con horizonte de 7 días y censura.
- **Unidad de recuento:** los positivos se cuentan por episodio, no por día. Las métricas de
  producto se dan por episodio.

## 4. Candidatos (lista cerrada, sin búsqueda abierta)

- **Baselines:** prevalencia, molestia reciente, regla de seguimiento y heurística de carga.
- **Clasificación:**

| Id | Modelo | Variables | Datos ausentes |
|---|---|---|---|
| LR-abs | Regresión logística (L2, class_weight balanced, C con validación interna) | Absolutas | Mediana de train (como hasta ahora) |
| LR-full | Igual | Absolutas + personales | Igual |
| LR-abs-locf | Igual | Absolutas + indicadores de ausencia | Último valor observado (≤ 7 días) y después mediana personal pasada |
| LR-abs-team | Igual | Absolutas + indicadores de ausencia | Mediana de los compañeros ese mismo día (solo información del día t) |
| RF-full | Random Forest (balanced_subsample, ajuste interno) | Absolutas + personales | Mediana de train |
| XGB-full | XGBoost (ajuste interno) | Absolutas + personales | Nativa |

- **Supervivencia:**
  - riesgo discreto diario (logística sobre jugador-día con el evento del día siguiente);
  - Cox de riesgos proporcionales penalizado (lifelines), con variables absolutas de t;
  - DeepHit con la mejor configuración de la iteración 3 (64-32, α 0,5; ventana de 21 días).
  - Random Survival Forest, solo si la librería está disponible en el entorno. Si no, se
    documenta.
- **GPS en lesión:** la adenda fijó un mínimo de 20 inicios con GPS. Hay 8 con GPS la
  víspera (15 en 7 días), así que **no se entrena** un modelo de lesión con GPS. Solo se
  describe.

## 5. Selección y evaluación

- **Selección (desarrollo):** el candidato de clasificación se elige por la **PR-AUC media
  de los dos primeros cortes temporales** (test hasta dic-2020 y jun-2021), sin mirar el
  tercero.
- **Evaluación del elegido:** la **puerta v2 sin cambios** (`src/models/quality_gate.py`): 3
  cortes temporales, LOPO, IC bootstrap por jugador, C2–C4 y el mejor baseline como
  referencia.
- **Tercer corte (jul–dic 2021):** no interviene en la selección y se informa aparte. Tiene
  muy pocos inicios, así que es solo descriptivo.
- **Sin fugas:**
  - hiperparámetros e imputación se ajustan dentro de cada train;
  - se purga el horizonte entre train y test.
- **Supervivencia:** C-index de Harrell y Brier a 7 días, en los mismos cortes cronológicos y
  en 5 grupos de jugadores. No se compara el C-index con la PR-AUC.
- **Producto:**
  - episodios anticipados y no detectados, y días de antelación;
  - falsas alarmas y avisos por episodio detectado;
  - Recall@K y Precision@K;
  - presupuesto de 1–2 jugadores al día y top 5 / 10 %.
- **Explicabilidad:** del mejor candidato, SHAP o coeficientes. Análisis de errores: qué
  falsos positivos aparecen y qué episodios no se anticipan.

## 6. Decisión (fijada aquí)

- **A · Integrar:** solo si un candidato de clasificación sale **APPROVED** en la puerta v2.
  Un modelo de supervivencia necesitaría superar a la regla simple en C-index en los cortes
  cronológicos **y** por grupos de jugadores, y tener un Brier a 7 días no peor que la
  prevalencia.
- **B · Retirar:** en cualquier otro caso (EXPERIMENTAL incluido). Se elimina el modelo de
  lesión de la aplicación (perfil, Predicciones, páginas de modelos) y se conserva toda la
  investigación en el repositorio y en la documentación académica.
