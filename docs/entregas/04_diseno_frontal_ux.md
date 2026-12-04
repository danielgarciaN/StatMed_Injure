# Entrega 04 · Diseño frontal y UX

**Proyecto:** StatMed Injury · **Autor:** Daniel García Nilo · TFM Data Science / IA (Evolve)

> **En una frase:** una aplicación web para fisioterapeutas y preparadores físicos en la que
> **cada pantalla responde una pregunta concreta**, cada número se enseña junto a **lo que es
> habitual en esa jugador**, y lo que los datos no tienen se dice, sin inventarlo.

![Dashboard](img/00_dashboard_pantalla.png)

---

## 1. Usuario y preguntas

| Usuario | Contexto de uso | Necesita |
|---|---|---|
| Fisioterapeuta, preparador físico, readaptador | Antes del entrenamiento, con poco tiempo | Saber en segundos a quién revisar y por qué |
| Staff médico / analista de rendimiento | Seguimiento semanal, readaptaciones | Ver la evolución y el contexto de un jugador |

| Pantalla | Pregunta que responde |
|---|---|
| **Dashboard** | ¿Cómo está mi plantilla hoy? |
| **Plantilla** | ¿Qué jugador necesita revisión? |
| **Alertas** | ¿Qué cambios se han detectado y por qué? |
| **Análisis** | ¿Qué le pasa a este jugador y cómo ha evolucionado? |

La barra lateral tiene solo esas cuatro entradas. El **selector de equipo y de fecha** va en
la cabecera y se mantiene al navegar (cookies). Como los datos son históricos (2020–2021),
la fecha simula el "hoy" de un club con datos en vivo.

## 2. Pantallas

### Dashboard: ¿cómo está mi plantilla?
Recuento por nivel (sin cambios / atención / prioridad / molestia abierta / sin datos),
lista de jugadores a revisar **con el motivo en una línea**, bienestar del equipo hoy frente
a lo habitual, tendencias de 4 semanas y alertas recientes. Pensado para leerse en segundos.

![Dashboard completo](img/01_dashboard.png)

### Plantilla: ¿a quién reviso?
Tabla con prioridad, estado reportado, carga de 7 días, fatiga, disposición, bienestar,
alertas y último cuestionario. Buscar, filtrar por nivel, ordenar y entrar a la ficha.

![Plantilla](img/02_plantilla.png)

### Alertas: ¿qué ha cambiado y por qué?
Cada alerta explica **qué** se detectó, **desde cuándo**, **valor actual**, **valor
habitual**, **cambio** y **contexto** (carga reciente, molestias, partido). Incluye una
sección "Cómo se generan" con las reglas versionadas y su advertencia: son heurísticas de
producto, no umbrales clínicos.

![Alertas](img/03_alertas.png)

### Análisis: una página con scroll continuo
No hay pestañas aisladas: se lee de arriba abajo como un informe, con un índice de anclas.

Cabecera → alerta vigente → **carga y exposición** (volumen, carga semanal frente a su rango,
minutos, RPE) → **bienestar y recuperación** (7 indicadores con actual, habitual, rango y
tendencia) → rendimiento físico (vacío honesto) → estado e incidencias → **cronología** →
histórico de molestias → *model insights*.

![Análisis de un jugador](img/05_analisis_jugador.png)

## 3. Patrón de métrica

Cada indicador se muestra igual en toda la app:

**VALOR ACTUAL + VALOR HABITUAL + CAMBIO + TENDENCIA**

> *Disposición para entrenar* **4,0** · habitual 7,1 · cambio −3,1 · "Peor que su rango
> habitual (6,1–8,1)" · tendencia de los últimos 7 días

En los gráficos, lo habitual es una **banda gris** y el valor del jugador la serie azul:
se ve de un vistazo cuándo se sale de su normalidad. Un solo eje por gráfico, con leyenda y
tooltip.

## 4. Lenguaje para el staff, no para un notebook

| Internamente | En pantalla |
|---|---|
| media móvil previa (baseline) | Valor habitual |
| media ± desviación | Rango habitual |
| z-score ≤ −2 | Peor que su rango habitual |
| racha | "Desde el 6 sep" |
| `alert_level` | Atención / Prioridad |

Un test impide que en los textos aparezcan "z-score", "desviación estándar", "baseline" o
"anomalía". La interfaz usa masculino genérico ("jugador"): el producto es para cualquier club; la documentación de datos indica que SoccerMon son futbolistas femeninas (decisión A6).

## 5. Honestidad en la interfaz

- **Las alertas las genera la app**, no vienen del dataset, y se explica cómo.
- **Lo que SoccerMon no tiene** (GPS, CMJ, fuerza, asimetrías, disponibilidad oficial, RTP)
  aparece como **"No disponible en este dataset"**. Los componentes están preparados para cuando
  haya datos, pero no se rellenan con valores inventados.
- **Sin probabilidades de lesión.** Ningún modelo de lesión superó a la regla simple. Tras la
  iteración final se retiró de la aplicación: no hay tarjeta, ranking ni sección (entrega 03).
- **Modo demostración** (`NEXT_PUBLIC_USE_MOCKS=true`) aislado en `frontend/src/mocks/`, con
  el banner visible "Datos de demostración".

## 6. Identidad visual

| Elemento | Decisión |
|---|---|
| Color de marca | **`#017CBF`**: navegación, selección, enlaces y serie principal de los gráficos |
| Apoyo | Navy `#0B2A45` en la barra lateral y los títulos; mucho blanco |
| Semántica | Verde = sin cambios · ámbar = atención · rojo = prioridad · gris = sin datos. **Reservados para estados**, no se usan como decoración |
| Tipografía | **Inter** para la interfaz y las cifras (fina, muy legible, números tabulares) y **Source Serif 4** para los títulos. Es el mismo contraste serif + sans de la interfaz de Claude, con fuentes libres (OFL). Sustituye a Barlow, más condensada y pesada |
| Pesos | 400 para el texto y las cifras grandes, 500 para los énfasis. Sin negritas pesadas |
| Evitado | Degradados, *glassmorphism*, emojis, 20 tarjetas iguales, bordes en todo, animaciones |

Desktop-first, con gráficos grandes y jerarquía clara.

## 7. Arquitectura del frontend

```mermaid
flowchart LR
    U((Staff)) --> N[Next.js<br/>componentes de servidor]
    N -->|token en servidor| A[FastAPI /api/v1]
    A --> R[Repositorio] --> DB[(Supabase)]
```

- **Next.js 16 + TypeScript strict + Tailwind + Recharts.**
- Las páginas son **componentes de servidor**: el navegador no conoce ni la URL de la API ni
  el token.
- **Tipos generados del OpenAPI** del backend (`npm run types:api`): frontend y backend no se
  desincronizan.
- El frontend **no sabe de dónde vienen los datos** (SoccerMon, un club, CSV): consume un
  contrato estable.
- Estados de carga, vacío y error en todas las vistas; enlace "Saltar al contenido" y foco
  visible.
- Comprobaciones: `npm run lint`, `typecheck`, `test` y `build` en la CI.

## 8. Validación con usuario (pendiente)

Se enseñará el MVP a un fisioterapeuta con experiencia en clubes **sin explicarle el diseño**,
observando qué mira primero, qué entiende, qué ignora y qué palabras no usaría. Después se
preguntará por disponibilidad, molestias, RPE, bienestar, GPS, RTP y alertas. El vocabulario
de estados (*Disponible, Modificada, Parcial, No disponible, Lesionada, RTP*) está
centralizado para poder cambiarlo en un solo sitio tras esa sesión.

## 9. Semáforo de fisio en la interfaz (reglas v2)

Derivado del análisis de umbrales ([umbrales_fisio.md](../methodology/umbrales_fisio.md)):

1. **"Molestia reciente"**: una molestia en los últimos 14 días genera una alerta de
   **prioridad** con su explicación ("las 2 semanas posteriores a una molestia son las de más
   riesgo de que aparezca otra"). De 15 a 60 días, la alerta lo indica como "En seguimiento".
2. **Zonas del equipo en la carga semanal**: líneas discontinuas "Zona alta" (P75) y "Muy
   alta" (P90), rotuladas como referencia para planificar, no como riesgo.
3. **Disposición ≤ 5/10**: aparece en la explicación cuando acompaña a otra señal, pero no
   crea una alerta por sí sola.

**Ejecutar:** `cd frontend && npm run dev` con la API en marcha (ver [README](../../README.md)).
Detalle de producto: [producto.md](../product/producto.md).
