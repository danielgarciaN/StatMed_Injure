# Producto: StatMed Injury

## Problema

Un club genera datos longitudinales de cada jugadora (carga, RPE, bienestar, sueño,
molestias…). El problema no es tenerlos, sino **interpretarlos juntos**: qué es habitual
para cada jugadora, qué ha cambiado, a quién conviene revisar y por qué.

## Usuarios

Fisioterapeutas, preparadores físicos, readaptadores, analistas de rendimiento y staff médico.

## Qué es y qué no es

**Es** un sistema de monitorización preventiva y apoyo a la decisión.
**No** afirma que una jugadora se vaya a lesionar, no diagnostica, no sustituye al
fisioterapeuta ni al médico, no usa reglas universales del tipo "carga +30 % = riesgo alto"
y no muestra probabilidades de lesión.

## Pantallas (cada una responde una pregunta)

| Pantalla | Pregunta | Contenido |
|---|---|---|
| **Dashboard** | ¿Cómo está mi plantilla? | Recuento por nivel de atención, jugadoras a revisar con su motivo, bienestar del equipo (hoy frente a lo habitual), tendencias de 4 semanas, alertas recientes |
| **Plantilla** | ¿Qué jugadora necesita revisión? | Tabla con prioridad, estado reportado, carga 7 días, fatiga, disposición, bienestar, alertas y último cuestionario; buscar, filtrar, ordenar y entrar a la jugadora |
| **Alertas** | ¿Qué cambios se han detectado y por qué? | Alertas de 14 días con qué, desde cuándo, valor actual, habitual, cambio y contexto; explicación de las reglas |
| **Análisis** | ¿Qué le pasa a esta jugadora y cómo ha evolucionado? | Una página con scroll: cabecera → alerta vigente → carga y exposición → bienestar → rendimiento físico (vacío) → estado → cronología → histórico de molestias → model insights |

Selector global en la **cabecera**: equipo (Equipo A / Equipo B) y **fecha de consulta**.
Los datos son históricos (2020–2021): la app se sitúa por defecto en el último día con
suficientes cuestionarios y permite moverse a cualquier fecha, que es lo que haría un club
con datos en vivo "hoy".

## Patrón de métrica

**Valor actual + valor habitual + cambio + tendencia.** Ejemplo real: *Disposición para
entrenar 4,0 · habitual 7,1 · −3,1 · peor que su rango habitual (6,1–8,1)*.

## Niveles de atención (los genera la app)

| Nivel | Color | Significado |
|---|---|---|
| Prioridad | Rojo | Revisar primero: cambio grande, repetido, varias señales o molestia importante |
| Atención | Ámbar | Conviene revisar: un cambio fuera de lo habitual |
| Normal | Verde | Sin cambios relevantes |
| Sin datos recientes | Gris | 7 días sin sesión ni cuestionario |

## Vocabulario de estados (pendiente de validar con el fisioterapeuta)

El vocabulario previsto era *Disponible · Modificado · Parcial · No disponible · Lesionada ·
RTP*, pero **SoccerMon no registra disponibilidad**. Para no inventarla, la app muestra solo
lo que la jugadora reportó: *Sin incidencias reportadas · Molestia leve reportada · Molestia
importante reportada · Síntomas de enfermedad*. Todo el vocabulario está centralizado en
[`backend/app/services/vocabulary.py`](../../backend/app/services/vocabulary.py) y
[`frontend/src/lib/format.ts`](../../frontend/src/lib/format.ts) para poder cambiarlo en un sitio.

## Estados vacíos honestos

"No disponible en este dataset" para: rendimiento físico (GPS, FC, CMJ, fuerza, movilidad,
asimetrías), disponibilidad oficial y RTP. Los componentes están preparados; no hay valores inventados.

## Identidad visual

Azul de marca `#017CBF` (navegación, selección, enlaces, serie principal de los gráficos),
mucho blanco y navy de apoyo. Verde/ámbar/rojo/gris **reservados para estados**. En los
gráficos: un solo eje por gráfico, lo habitual como banda gris, leyenda y tooltip.

## Modo demostración

`NEXT_PUBLIC_USE_MOCKS=true` sirve capturas de la API (generadas desde la muestra) sin
backend y muestra el banner **"Datos de demostración"**. Vive aislado en
`frontend/src/mocks/`. Por defecto la app consume la API con datos SoccerMon.

## Origen del proyecto

La idea nació en conversaciones con el área de I+D+i y Big Data de un club profesional, que
sirvieron para **validar que el problema es real**. Por plazos administrativos el proyecto
**no usa datos de ningún club ni mantiene una colaboración activa**: todos los datos son del
dataset abierto SoccerMon.
