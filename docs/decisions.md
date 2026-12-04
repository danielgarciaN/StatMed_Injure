# Registro de decisiones

Una entrada corta por decisión: contexto, decisión, alternativa descartada y por qué.
Las D1–D10 vienen del encargo del proyecto; las siguientes (A…) se toman durante el trabajo.

## Decisiones de producto (del encargo)

**D1 · Desvinculación del Espanyol.** Contexto: el proyecto nació pensando en datos del club; ya no dependemos de ellos. Decisión: se elimina toda referencia al club; se mantiene el color `#017CBF`. Equipos reales del dataset: Equipo A / Equipo B. Descartado: mantener equipos ficticios (Primer Equipo, Juvenil A…) → serían datos inventados.

**D2 · Género.** SoccerMon son equipos femeninos. La UI dice "jugadoras"; el modelo de datos usa `player`. Descartado: masculino genérico → no describe los datos.

**D3 · Feature engineering fuera de Gold.** Gold = player-day limpio e integrado. Las features de monitorización estables viven en `src/features/` como paso posterior. Lo específico de un experimento (target, escalado, selección) se queda en modelado. Descartado: meter features en Gold → obligaría a regenerar Gold en cada experimento.

**D4 · Granularidad player-day**, con tabla secundaria player-session para la carga. Verificado en el EDA.

**D5 · Modelo como experimento evaluado.** Baseline + alternativas con el mismo rigor; salida al producto cautelosa.

**D6 · Producto = monitorización.** La capa estadística explicable es el núcleo; el ML es un módulo complementario ("Model insights").

**D7 · ACWR/ATL/CTL** se calculan y estudian, sin regla automática "ACWR alto = lesión". Se contrastan los precalculados del dataset con implementación propia.

**D8 · Mocks** solo en `frontend/src/mocks/`, activables con `NEXT_PUBLIC_USE_MOCKS=true` y con banner "Datos de demostración".

**D9 · Alertas.** `alert_level` no existe en el dataset: lo genera la app. Separación nombrada: `raw data → derived metrics → signals → alerts → model outputs`.

**D10 · Lo que SoccerMon no tiene** (GPS inicial, CMJ, fuerza, RTP…) se muestra como estado vacío explícito, nunca con datos inventados.

## Decisiones tomadas durante el trabajo

**A1 · Rama principal `master`.** Contexto: el encargo habla de `main`, pero el repo usa `master` y la CI y el despliegue cuelgan de ella. Decisión: se mantiene `master` como rama principal. Descartado: renombrar a `main` → cambio remoto sin valor para el proyecto y con riesgo de romper integraciones.

**A2 · No tocar el repo exterior.** Contexto: la carpeta contenedora tiene un `.git` de otro proyecto (`tofu-awards`). Decisión: se trabaja solo en el repo anidado y se documenta. Descartado: borrar el `.git` exterior → no es de este proyecto y es irreversible.

**A3 · Sustituir (no adaptar) el ETL sintético.** Contexto: el pipeline existente convertía un JSON sintético en 10 tablas genéricas pensadas para GPS por sesión. Decisión: pipeline nuevo específico de SoccerMon en `src/`; se retiran el generador sintético, la semilla y el esquema antiguo. Descartado: mapear SoccerMon al esquema antiguo → tablas vacías (GPS, tests) y un Gold que no es player-day.

**A5 · Semáforo de fisio en las reglas (v2).** Contexto: el análisis de umbrales ([umbrales_fisio.md](methodology/umbrales_fisio.md)) muestra que solo el tiempo desde la última molestia separa con claridad. Decisión: señal `recent_complaint` (1–14 días, prioridad); 15–60 días como contexto "en seguimiento"; `readiness_low` (≤ 5/10) solo acompaña a otras señales; bandas P75/P90 del equipo en la carga semanal como referencia. Descartado: alertar por ACWR > 1,5 o subida > 15 % (sin asociación en los datos) y que la disposición baja alerte sola (alertas del 14,5 % al 20,3 % con evidencia débil).

**A6 · Copy del producto en masculino (sustituye a D2).** Contexto: el producto es una herramienta genérica para clubes de fútbol, mayoritariamente masculinos. Decisión: la interfaz dice "jugador/jugadores". La documentación de datos sigue indicando que SoccerMon son futbolistas femeninas. Descartado: femenino en la UI → describe el dataset, no el producto.

**A7 · Motor de alertas estructurado (reglas v3).** Contexto: las alertas eran bloques de texto y una misma realidad podía generar dos señales (disposición baja y disposición peor que su rango). Decisión: cada señal lleva categoría (carga, bienestar, molestias, enfermedad) y sentido; una alerta por jugador y día agrupa N señales y se titula por categorías; las señales duplicadas se fusionan; el estado de revisión (pendiente / revisada / descartada) se guarda aparte en `alert_reviews` para que la recarga del pipeline no lo borre. Descartado: una alerta visual por señal → ruido.

**A8 · Ficha del jugador desde un fichero del club.** Contexto: SoccerMon no tiene foto, posición, edad ni dorsal. Decisión: columnas preparadas y rellenadas solo desde `data/reference/player_attributes.csv` (validando posición y pierna); sin fichero, la interfaz oculta esos datos y muestra una silueta neutra. Descartado: fotos de internet o posiciones inventadas.

**A9 · Perfil de seguimiento configurable.** Decisión: `player_monitoring_profiles` (métricas destacadas, ventana de referencia, límites, tests, fase de RTP) con un perfil por defecto en `src/monitoring/config.py`. Hoy solo cambia qué métricas se destacan; el motor no aplica todavía límites por jugador. Sin clave foránea a `players` para que la recarga (TRUNCATE … CASCADE) no borre la configuración del staff.

**A10 · ML separado y conectado de extremo a extremo.** Decisión: `model_outputs` + `/players/{id}/prediction` + área "Modelo" en el perfil. Mientras ningún modelo pase la puerta de calidad, la tabla está vacía y la interfaz dice "No disponible todavía" con el motivo real. Descartado: mostrar puntuaciones de un modelo que no supera al baseline.

**A11 · GPS en streaming y agregado por jugador-día.** Contexto: dos zips objetivos de 23 y 16 GB (69 GB descomprimidos, ~700.000 filas por jugador-día) en una carpeta de OneDrive con 76 GB libres. Decisión: no extraer; leer cada parquet desde el zip en paralelo, agregarlo (distancia, alta velocidad, sprint, aceleraciones, FC) y guardar solo una fila por jugador-día con caché reanudable. Bronze objetivo = manifiesto con MD5 (verificado contra Zenodo). Descartado: extraer o cargar el GPS crudo en Supabase.

**A12 · Etiqueta solo donde es observable.** Contexto: al ampliar el periodo observado con el GPS entraban en el modelado jugadores sin cuestionario y días fuera de su uso de la app, que nunca pueden tener una molestia registrada (1.888 falsos negativos). Decisión: el conjunto en riesgo exige estar dentro del periodo de actividad subjetiva; el inicio de episodio observado usa solo la ventana subjetiva. Descartado: tratar esos días como negativos.

**A13 · Modelo registrado pero no desplegado.** Contexto: la regresión logística mejora ligeramente al baseline (PR-AUC 0,065/0,128 frente a 0,062/0,104; 14 frente a 10 de 18 inicios anticipados) sin significación. Decisión: mantener la puerta de calidad de v1 sin cambios, registrar el modelo como no aprobado y mostrar en la app el área de modelo con su estado real. Descartado: relajar la puerta tras ver los resultados.

**A14 · Puerta de calidad v2 prerregistrada.** Antes de los experimentos de la iteración 3 se fijó (commit `d70ba73`) una puerta con cuatro criterios (mejora significativa, estabilidad, carga de falsas alertas, utilidad operativa) y tres estados (approved / experimental / rejected). No se modificó tras ver resultados.

**A15 · Segunda línea de ML: recuperación.** Contexto: la lesión tiene ~30 inicios. Decisión: predecir si mañana el jugador estará por debajo de su rango habitual (definición personal elegida en el perfilado, antes de entrenar; el percentil se descartó por los empates de las escalas 1–5). Resultado: los cuatro targets aprobados; en producto, dolor muscular con XGBoost (elegido entre aprobados por tener SHAP exacto; decisión posterior a los resultados, por explicabilidad).

**A16 · DeepHit como comparación, no como modelo.** Implementado en PyTorch con censura correcta; la regla simple lo supera en C-index y está mal calibrado. No se usa en producto.

**A17 · Histórico de predicción walk-forward.** Las salidas históricas las generaba el modelo final, que había visto esos días, así que el histórico era optimista. Ahora las genera un modelo reentrenado cada mes solo con datos anteriores (prerregistrado en `d59e996`). Los meses de arranque se quedan sin histórico. Los umbrales de nivel siguen siendo los del modelo registrado, y queda documentado.

**A18 · GPS no se integra en la recuperación.** Con los dos zips de 2020 procesados al completo, el GPS no supera la puerta v2 frente al mismo modelo sin GPS (disposición: EXPERIMENTAL). Se reevaluará cuando haya GPS de 2021. En lesión solo se describe (13 inicios con GPS).

**A19 · Escalas verificadas con los datos.** El artículo de SoccerMon no era accesible (Nature con login; sin copia en PMC). La orientación se verificó con correlaciones entre ítems y con la respuesta a partidos y carga: en los siete ítems, más alto = mejor estado. La definición vive en un único módulo (`metric_definitions.py`) y la API, no el frontend, decide mejora o empeoramiento.

**A20 · Sin dato ≠ descanso ≠ carga 0.** Contexto: el Gold rellenaba con 0 los días sin sesión, y 11.024 de 13.720 eran días en los que el equipo entrenó. Decisión: `day_state` en el Gold. La carga es desconocida (nula) salvo en el descanso del equipo; las ventanas exigen cobertura mínima (≥ 4 días para publicar, ≥ 6 para comparar); la referencia usa solo semanas completas y sin molestias. Coste: menos días comparables (53 %). Se acepta porque es el dato real.

**A21 · Resumen del seguimiento determinista.** Frases construidas por atributos (métrica, dirección, magnitud, duración, cobertura), con variantes elegidas por hash estable, sin LLM. Cada frase lleva su procedencia (seguimiento / predicción / contexto) y nunca da órdenes clínicas.

**A22 · Gestión de alertas manual y de solo inserción.** El historial del staff no se edita ni se borra; el estado es el de la última actuación. Está separado del contenido automático y no tiene clave foránea a `alerts`, para sobrevivir a la recarga del pipeline.

**A23 · Histórico alineado t → t+1.** Cada salida guarda `observed_outcome` (el resultado real del día al que se refiere, con el mismo target). El evento se dibuja en el día de la predicción. Antes se comparaba con el dolor del mismo día y con otra definición.

**A24 · GPS 2021 fuera de OneDrive y de Git.** Los zips de 2021 (59 GB) se descargaron de Zenodo a una carpeta externa (`SOCCERMON_OBJECTIVE_DIR`), con el MD5 comprobado y la compatibilidad con 2020 verificada antes de unir. Se agregan en streaming igual que 2020; el GPS crudo no entra en Silver, Gold ni Supabase.

**A25 · Disposición + GPS aprobado, pero no desplegado.** Con 2020–2021 y la puerta sin cambios, el GPS mejora de forma significativa la predicción de disposición baja de mañana. Por la regla prerregistrada, se propone como variante para días con GPS. No se despliega en esta iteración porque añadiría un segundo target que solo existe en días con GPS; es una decisión de producto pendiente.

**A26 · Disposición prevista + GPS en producto.** Lo aprobó la adenda prerregistrada (puerta sin cambios). Se despliega como tercer tipo de modelo (`readiness`), solo en días con cuestionario y sesión GPS, con umbrales de su propia validación temporal y un histórico walk-forward (0,464 frente a 0,142, 11 de 11 meses). Nunca se presenta como lesión.

**A27 · Modelo de lesión congelado.** No se entrenan ni ajustan modelos de lesión hasta tener más episodios. La app usa un único texto de estado ("Experimental · no validado para uso operativo") y la página Predicciones no muestra ranking de lesión.

**A28 · Escenarios de validación en un conjunto de datos separado.** Los jugadores DEMO se generan en formato SoccerMon (incluido GPS crudo a 10 Hz) y pasan por el mismo pipeline, pero solo existen en `data/demo`: IDs con un prefijo reservado, códigos `DEMO-*` sin renumerar a los reales, aviso "MODO VALIDACIÓN" en la app y bloqueo de carga en Supabase. Nada se marca a mano: se documenta lo que el sistema detecta realmente, incluido un resultado no esperado (DEMO-A02).

**A29 · Los perfiles de validación pasan al conjunto normal (sustituye a A28).** A petición del autor, para la prueba a ciegas con el fisioterapeuta: cuatro perfiles sintéticos (A41, A42, B39, B40) con código e id corrientes, sin modo aparte. Se mantienen identificados (`is_synthetic`, lista cerrada), fuera de todo entrenamiento y métrica, sin alterar ninguna fila real (comprobado), y el pie de la app indica que existen sin decir cuáles. Se quitan con `--no-validation-players`.

**A30 · Modelo de lesión retirado de la aplicación (iteración final, decisión B).** Se aplicó el prerregistro `974cbf5` sin cambiar criterios:
- 6 candidatos de clasificación; el elegido con los cortes 1–2 (LR-abs-locf) es REJECTED y ningún candidato cumple C1;
- Cox, riesgo discreto y DeepHit no superan a la regla "molestia reciente" en el tiempo.

Se elimina de la aplicación (inferencia, API, perfil, Predicciones, modelos, dashboard y backtesting); la investigación se conserva en el repositorio. Antes se corrigieron las sumas GPS de 7 días (día sin registro ≠ 0); Disposición + GPS se reevaluó y sigue APPROVED. Sustituye a A27.
