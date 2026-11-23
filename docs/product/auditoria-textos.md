# Auditoría de textos: qué viene de datos y qué no

Regla: **los títulos y etiquetas pueden ser fijos; todo lo que dice algo de un jugador, una
fecha o un equipo debe calcularse** (dataset → pipeline → API → interfaz). Si el dato no
existe, la frase no aparece.

Clasificación: **Etiqueta** (correcto, fijo) · **Mock** (solo modo demo) · **Dinámico fijo**
(afirmación escrita a mano que dependía de datos o reglas → eliminado o calculado).

## Hallazgos y acción

| Dónde | Texto encontrado | Tipo | Acción |
|---|---|---|---|
| Dashboard | "Cambios detectados hoy o ayer respecto a lo habitual de cada una." | Dinámico fijo (dependía de `alert_active_days`) | Eliminado; la ventana llega de la API (`window`) y va en el tooltip |
| Dashboard | "7 días sin registros" | Dinámico fijo (regla `no_data_days`) | Calculado desde `window.no_data_days` |
| Dashboard | "con datos en esta fecha", "conviene revisar", "revisar primero", "reportada por la jugadora" | Decorativo | Eliminado |
| Dashboard | "Media diaria de las jugadoras… Cada gráfico tiene su propia escala." | Metodología repetida | Movido a tooltip |
| Dashboard | "Qué se detectó, desde cuándo y con qué valor habitual se compara." | Decorativo | Eliminado |
| Plantilla | "Cada valor se compara con lo habitual de esa jugadora (sus 4 semanas anteriores)…" | Metodología fija en pantalla | Movido a tooltip de la columna Bienestar |
| Plantilla | "N de 7 días" calculado en la API sin feature | Dinámico | Ahora sale de la feature `questionnaire_completed_7d / expected_7d` |
| Análisis | "responde el cuestionario el 75 % de los días" (todo el periodo) | Dinámico poco útil | Sustituido por "6 de 7 días" (feature) |
| Análisis | "Carga = esfuerzo percibido × minutos…", "media 7 días ÷ media 28 días" | Metodología fija | Tooltip |
| Análisis | Párrafos largos de "No disponible en este dataset" (GPS, RTP) | Explicación repetida | Una línea: "Sin datos … en esta fuente" |
| Análisis | "Cuestionario diario de la jugadora. En todas las escalas…" | Metodología fija | Tooltip |
| Alertas | Bloque desplegable "Cómo se generan" con texto largo | Metodología (con cifras de reglas reales) | Tooltip compacto con los umbrales leídos de `/meta` |
| Alertas (pipeline) | "En estos datos, las 2 semanas posteriores a una molestia son las de más riesgo…" dentro de cada alerta | Conclusión fija repetida | Eliminado de la alerta (está en la documentación) |
| Alertas (pipeline) | Títulos tipo "Disposición para entrenar y dolor muscular peor de lo habitual · disposición baja" | Generado, pero duplicaba señales | Título por categorías ("Bienestar", "Carga + Bienestar") y señales fusionadas |
| API `meta` | "Solo 15 de las 50 jugadoras reportaron…", "Uno de cada tres jugadora-días…" | Cifras escritas a mano | Calculadas desde los datos cargados |
| API `model-insights` | "Muestra pequeña: 30 inicios de episodio en 10 jugadoras" | Cifra escrita a mano | Calculada desde `summary.json` |
| API cronología | "Primer reporte tras al menos 7 días sin molestias" | Regla fija | Lee `episode_gap_days` del catálogo |
| Toda la interfaz | "jugadora/jugadoras", "cada una", "ella" | Copy | Masculino genérico (decisión A6) |

## Lo que sigue siendo fijo (y es correcto)

Títulos de secciones y columnas, nombres de métricas y escalas, etiquetas de niveles
(Prioridad, Revisar, Normal), estados vacíos ("Sin datos…") y el pie de página con la
fuente. Las etiquetas del producto están centralizadas en
[`backend/app/services/vocabulary.py`](../../backend/app/services/vocabulary.py),
[`src/monitoring/config.py`](../../src/monitoring/config.py) y
[`frontend/src/lib/format.ts`](../../frontend/src/lib/format.ts).

## Mocks

Solo en `frontend/src/mocks/` y solo con `NEXT_PUBLIC_USE_MOCKS=true`, con banner
**DEMO ONLY**. No son textos escritos a mano: son **respuestas de la API** ejecutada sobre
la muestra real de 6 jugadores procesada por el mismo pipeline
(`scripts/make_frontend_fixtures.py`). Con datos reales nunca se rellenan huecos con mocks.
