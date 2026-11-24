# Revisión de las reglas de seguimiento con un fisioterapeuta

**Estado:** las reglas actuales son **criterios estadísticos y heurísticos de producto**
(`src/monitoring/config.py`, versión `2026.11-v3`). **No son umbrales clínicos validados.**
En la app se llaman "regla de seguimiento", "criterio estadístico" o "señal".

**Objetivo de la reunión:** decidir, regla a regla, si pasa de **heurística** a **regla
informada por la práctica profesional**, si se modifica o si se descarta. Hasta entonces no
se cambia ninguna regla.

## Reglas actuales

| Señal | Regla actual | Origen | Pregunta para el fisio |
|---|---|---|---|
| Bienestar peor que su rango | Valor de hoy ≥ 2 desviaciones personales peor que su media de 28 días (sin días de molestia) → Revisar; ≥ 3 → Prioridad | Estadística individual | ¿Qué cambio en cada ítem (fatiga, dolor, sueño, estrés, ánimo, disposición) te parece relevante en la escala 1–5 / 1–10? ¿Lo piensas en puntos o respecto a lo habitual del jugador? |
| Racha | 3 registros seguidos fuera de su rango → Prioridad | Heurística | ¿Qué duración te preocupa? ¿1 día aislado, 2, 3 o más? |
| Carga por encima de lo habitual | Carga de 7 días ≥ 2 desviaciones sobre sus semanas previas completas → Revisar; ≥ 3 → Prioridad (solo con ≥ 6 de 7 días con dato) | Estadística individual | ¿Qué incremento semanal revisarías: un %, × referencia, ratio 7:28? ¿Depende de la fase de la temporada? |
| Disposición baja | Disposición ≤ 5 / 10 (solo acompañada de otra señal) | Heurística | ¿Usarías un valor absoluto o lo relativo al jugador? ¿Nunca aislada? |
| Molestia reportada | Cualquier molestia → señal | Dato directo | ¿Importa la zona? ¿Y la intensidad (leve / importante)? |
| Molestia reciente | Última molestia hace 1–14 días → Prioridad | Análisis de los datos (`umbrales_fisio.md`) | ¿Qué ventana tras una molestia vigilas? ¿Cambia según la zona o la gravedad? |
| Varias señales a la vez | ≥ 3 cambios el mismo día → Prioridad | Heurística | ¿Qué combinaciones revisarías siempre? (p. ej. carga ↑ + dolor ↑, sueño ↓ + disposición ↓) |
| Días sin dato | 7 días sin cuestionario ni sesión → "Sin datos" | Producto | ¿Cuánto tiempo sin información te preocupa por sí mismo? |

## Preguntas generales

1. ¿Qué cambios consideras relevantes en tu práctica diaria? ¿Con qué datos los detectas?
2. ¿Qué métricas **nunca** usarías aisladas? (p. ej. disposición, ACWR)
3. ¿Qué rangos utilizas realmente? ¿Absolutos, relativos al jugador o ambos?
4. ¿La **posición** cambia la interpretación (carga GPS de un central frente a un extremo)?
5. ¿Qué **contexto** necesitas para decidir? (próximo partido, minutos jugados, viaje,
   historial de lesiones, tests físicos, asimetrías…) ¿Cuál falta en la app?
6. ¿Te sirve el **resumen** de arriba del perfil? ¿Qué frase cambiarías?
7. ¿Qué harías con cada alerta (estado y actuación)? ¿Te faltan estados?
8. ¿La pantalla **Predicciones** te ayuda o te distrae? ¿Confiarías en "Atención" sin mirar
   los datos?

## Plantilla de decisión (rellenar tras la reunión)

| Regla | Decisión (mantener / modificar / descartar) | Nuevo criterio | Justificación del fisio | Estado |
|---|---|---|---|---|
| Bienestar peor que su rango | | | | heurística |
| Racha | | | | heurística |
| Carga por encima de lo habitual | | | | heurística |
| Disposición baja | | | | heurística |
| Molestia reciente | | | | análisis de datos |
| Varias señales | | | | heurística |

Una regla solo pasa a "informada por la práctica profesional" con una justificación
documentada aquí. Seguirá sin ser "clínicamente validada" sin un estudio específico.
