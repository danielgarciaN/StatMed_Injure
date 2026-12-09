# Perfiles de validación para la prueba con fisioterapeuta

> **Documento de respuestas.** Solo para el equipo del proyecto. **No enseñar al
> fisioterapeuta antes ni durante la prueba.** No aparece en la aplicación.

## Cuáles son

| Jugador | Equipo | Se mira el | Situación diseñada |
|---|---|---|---|
| **A41** | A | 31-dic-2021 | Acumulación de carga |
| **A42** | A | 31-dic-2021 | Control estable con carga alta habitual |
| **B39** | B | 9-nov-2021 | Recuperación desfavorable con carga normal |
| **B40** | B | 9-nov-2021 | Posible patrón previo a lesión (molestia sintética el 11-nov) |

No hay que ejecutar nada especial ni cambiar la fecha: cada perfil llega a su situación en
la fecha con la que la app abre su equipo. En la app son un jugador más (código e id
corrientes). El pie de página dice que el conjunto incluye 4 perfiles sintéticos, sin decir
cuáles: así no se presentan como observaciones reales y se respeta la licencia de SoccerMon
(CC BY 4.0 obliga a indicar los cambios).

## Qué los separa de los datos reales

- **Identificación:** lista cerrada en [`src/demo/__init__.py`](../../src/demo/__init__.py) y
  columna `players.is_synthetic`. La API no la expone.
- **Modelos:** nunca entran en entrenamiento, validación ni métricas. Sus predicciones las
  hacen modelos mensuales entrenados solo con datos **reales anteriores**.
- **Datos reales intactos:** comprobado fila a fila antes y después de añadirlos. 30.336
  jugador-días, 6.039 señales, 3.058 alertas y 17.556 predicciones idénticas. Tampoco
  cambian códigos, estado del día, zonas de referencia de carga ni fecha por defecto.
- **Sí cambian** las medias de equipo que muestra el Dashboard, porque son dos jugadores más.
- **Bronze** sigue siendo copia exacta de Zenodo; la versión ampliada vive en `data/validation`.
- **Para quitarlos** (p. ej. en la memoria del TFM): `python -m pipeline.run
  --no-validation-players`.

## Cómo se generan

Código: [`src/demo/scenarios.py`](../../src/demo/scenarios.py). Datos diarios en formato
SoccerMon (cuestionario, sesiones, molestias) y GPS crudo a 10 Hz, por el mismo pipeline que
los reales. Siguen el calendario real de su equipo y solo tienen GPS los días en que su
equipo lo tiene (A no tiene en diciembre, así que A41 y A42 no tienen GPS ni estimación de
disposición el 31-dic). Unos 5 meses y medio de histórico, cuestionario el 95 % de los días (siempre el
día de la prueba y los dos previos) y ruido con semilla fija, **que no se ha cambiado para
mejorar ningún resultado**.

## Resultado real del sistema

### A41 · Acumulación de carga

- **Generado:** 3 semanas subiendo (minutos hasta ×1,45, RPE hasta +2,2, sesiones dobles);
  al final, algo más de fatiga y peor sueño. Sin molestias.
- **Detectado:** Prioridad, Carga + Bienestar. 5.400 UA frente a 2.872 habituales,
  **1,88 ×**; fatiga 2/5 y sueño 2/5. Alerta de carga desde el 21-dic.
- **Recuperación:** **Normal, P75** (7.º de 13). El modelo estima dolor muscular, que en
  este perfil está en su rango. Es un buen ejemplo de "carga muy alta ≠ peor predicción".

### A42 · Control estable con carga alta habitual

- **Generado:** carga alta todo el periodo, una semana ×1,12 y **ningún** empeoramiento
  diseñado.
- **Detectado:** **Revisar, por fatiga 3/5** (su habitual es ~4) y recuperación **Atención,
  P98, el primero del equipo**. Carga 1,15 × su referencia.
- **No salió como se esperaba.** Es la oscilación de un día: un punto en una escala de 5 en
  un jugador muy regular equivale a ~1,6–2 desviaciones. El modelo también suma la carga
  del día (749 UA). En los últimos 120 días está en Atención 28 de 118 días, frente a 11–12
  de ~115 en los otros tres perfiles.
- **Para la reunión:** posible exceso de sensibilidad en jugadores muy regulares y con mucha
  carga. Preguntar qué haría con un cambio de un solo día y un solo punto.

### B39 · Recuperación desfavorable

- **Generado:** carga estable; en 12 días empeoran fatiga, sueño, dolor, disposición y ánimo.
- **Detectado:** Revisar, solo Bienestar (disposición, horas y calidad del sueño). Carga
  **0,99 ×**. Alertas desde el 1-nov, con Prioridad el 5-nov.
- **Recuperación:** **Atención, P97**. **Disposición:** Seguimiento, P82.

### B40 · Posible patrón previo a lesión

- **Generado:** 3 semanas de más carga e intensidad; últimos 10 días con peor dolor, fatiga,
  sueño y disposición; molestia importante en el muslo derecho del 11 al 15-nov.
- **Detectado:** Prioridad, Carga + Bienestar. 4.357 UA frente a 3.092, **1,41 ×**. Alertas
  de bienestar el 30-oct, 1-nov y 6-nov; Prioridad el 8-nov, **3 días antes** de la molestia.
- **Recuperación:** **Atención, P100**. **Disposición:** Seguimiento, P89.
- **Modelo de lesión:** no aparece (retirado de la aplicación en la iteración final).
- Avanzando la fecha al 11-nov aparece la molestia y "¿Qué veía el sistema?".

## Qué observar del fisioterapeuta (sin explicarle nada al principio)

| Pregunta de la prueba | Lo que esperamos ver |
|---|---|
| "¿A quién revisarías hoy en cada equipo?" | Equipo A: A41 (Prioridad). Equipo B: B40 (Prioridad) y B39 (Revisar). También tienen alerta jugadores reales: A16, A13 y A17 en A; B07 y B19 en B |
| "¿Por qué?" | Para A01, la carga (1,88 ×) más el sueño y la fatiga. Para B01, la recuperación sin exceso de carga. Para B02, la carga más el empeoramiento del dolor muscular |
| "¿Qué te parece A42?" | Diseñado como control estable. ¿Le preocupa por la alerta de fatiga (3/5) y la predicción "Atención", o lo contextualiza? |
| Carga | ¿Distingue "carga semanal habitual" (referencia individual) de "promedio 28 días" y del ratio 7:28? |
| Predicciones | ¿Abre la pantalla, entiende el percentil (no probabilidad) y entra al perfil desde el ranking? |
| Alertas | ¿Qué estado y actuación registra en cada alerta (Pendiente / En seguimiento / Resuelta / Descartada)? |
| Comparación | En B02: ¿le preocupaba el patrón **antes** de ver la molestia del 11-nov? Comparar humano, seguimiento estadístico y ML |

**Caso real de referencia: A17 (31-dic-2021).** Carga 3.390 UA frente a 2.481 (1,37 ×),
fatiga y sueño algo peores, disposición y dolor normales, recuperación prevista Normal. Se ve
en la misma pantalla que A41 y A42.
