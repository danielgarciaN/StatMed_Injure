# Escenarios de validación con fisioterapeuta (DEMO)

> **Documento de respuestas.** Solo para el equipo del proyecto. **No enseñar al
> fisioterapeuta antes ni durante la prueba.** No aparece en la aplicación.

## Cómo preparar la prueba

```bash
python -m pipeline.run                 # SoccerMon real (necesario antes)
python -m pipeline.run --demo          # genera data/demo: SoccerMon real + 4 jugadores DEMO
# API de validación (otra carpeta de datos; nunca toca data/):
cd backend && DATA_SOURCE=files DATA_DIR=../data/demo uvicorn app.main:app --port 8000
cd frontend && npm run dev
```

- **Aviso fijo:** la app muestra en todas las pantallas *"MODO VALIDACIÓN · Datos SoccerMon
  reales junto con jugadores sintéticos de prueba (DEMO)"*.
- **Fecha:** se abre directamente en el día preparado, el **viernes 12-nov-2021** (con GPS
  en los dos equipos).
- **Nombres:** los jugadores sintéticos se llaman `Jugador DEMO-A01`, `DEMO-A02`,
  `DEMO-B01` y `DEMO-B02`. Ningún texto de la app revela el escenario.
- **Para volver a los datos reales:** arrancar la API con `DATA_DIR=../data` o sin
  `DATA_DIR`.

## Cómo se generan (sin tocar datos reales)

Código: [`src/demo/scenarios.py`](../../src/demo/scenarios.py).

1. Se copia la fuente subjetiva **real** ya ingerida y se le **añaden** cuatro jugadores en
   el formato de SoccerMon: columnas en los CSV de bienestar y carga, sesiones en
   `session.json` y molestias en `injury.csv`.
2. **GPS:** se genera crudo a 10 Hz (series de velocidad con transiciones de 0,5–1,5 s), un
   parquet por jugador y día, en zips `objective-Team{A,B}-DEMO.zip` con la estructura de
   SoccerMon. Se agrega con el **mismo** código que el GPS real. Una sesión típica da
   ~55 m/min y 40–50 aceleraciones; los datos reales, 52 m/min y 52.
3. **Calendario:** los DEMO siguen el calendario **real** de su equipo (entrenamiento si al
   menos 3 compañeros registraron sesión, partido en los días de partido del equipo,
   descanso en el resto).
4. **Periodo:** 1-jun → 18-nov-2021. Cuestionario respondido el 95 % de los días; base de
   bienestar similar a la del dataset; ruido diario aleatorio con semilla fija
   (reproducible).
5. **Proceso:** todo pasa por el pipeline completo (Bronze → Silver → Gold → features →
   señales → alertas → modelos aprobados → API → app). **Nada está marcado a mano.**
6. **Identificación:** los IDs tienen el formato de SoccerMon con un prefijo de uuid
   reservado (`00000000-0000-4000-8000-…`) que no existe en los datos reales. Los
   modelos aprobados nunca vieron a estos jugadores, así que sus predicciones son fuera
   de muestra.

## Escenarios y resultado REAL del pipeline (12-nov-2021)

### DEMO-A01 · Equipo A · Acumulación de carga

- **Datos generados:**
  - **Carga:** histórico estable; en las 3 semanas previas, minutos ×1,45, RPE +2,2,
    intensidad GPS ×1,8 y sesiones dobles uno de cada tres días.
  - **Bienestar:** fatiga −0,9 en los últimos 10 días; sueño −0,7 y disposición −0,6 en los
    últimos 7.
  - Sin molestias.
- **Esperado:** alerta de carga; quizá algo de bienestar. "Merece revisión", no "se va a
  lesionar".
- **Resultado real:**

  | | Resultado |
  |---|---|
  | Alerta | **Prioridad · Carga + Bienestar** (3 cambios: carga, calidad del sueño, dolor muscular) |
  | Carga 7 días | 5.824 UA · habitual 3.276 · **1,78 ×** · ratio 7:28 1,39 · GPS 7 días: alta velocidad 5,4 km, sprint 934 m |
  | Bienestar | Peor calidad del sueño (3 registros seguidos); **más dolor muscular (2/5)** |
  | Recuperación | **Atención, P95** (2.º del equipo) |
  | Disposición + GPS | Seguimiento, P89 (1.º del equipo) |

- **Matiz:** el dolor muscular de 2/5 ese día **no estaba diseñado**: es ruido del escenario.
  Hace que el caso parezca también de recuperación.

### DEMO-A02 · Equipo A · Estable con carga alta habitual ("falso positivo")

- **Datos generados:**
  - **Carga:** siempre alta (95 min, RPE 6,4, intensidad GPS ×1,35) y una semana algo más
    fuerte (×1,12).
  - **Bienestar:** mejor que la media (fatiga, dolor y sueño +0,5; disposición +1,4).
- **Esperado:** **sin alerta**; carga alta ≠ problema.
- **Resultado real:**

  | | Resultado |
  |---|---|
  | Alerta | **Ninguna**: seguimiento Normal ✔ |
  | Carga | 4.721 UA · habitual 4.443 · **1,06 ×** · "En su rango habitual" ✔ |
  | Bienestar | Menos fatiga de lo habitual; dolor muscular 3/5, "más dolor muscular de lo habitual" (su habitual es ~3,9) |
  | Recuperación | **Atención, P96: n.º 1 del ranking del equipo** ✘ |
  | Disposición + GPS | Seguimiento, P86 |

- **No salió como se esperaba.** El factor principal de la predicción es "dolor muscular hoy
  frente a lo habitual" (−1,76 desviaciones): ese día marcó 3 frente a su ~3,9, por el ruido
  del escenario.
- **Patrón de fondo:** entre septiembre y noviembre, el modelo lo pone en Atención el 16 % de
  los días y en Seguimiento el 32 %, más que a los otros DEMO (11–17 % y 14–16 %) y que a
  los jugadores reales (12 % en Atención). Su **carga absoluta alta** suma ("Carga del día",
  "Carga media 4 semanas").
- **Hallazgo para la reunión:** el modelo de recuperación tiende a puntuar más alto a
  quien carga mucho aunque sea su carga habitual, y reacciona fuerte a un solo día de dolor
  algo peor. **No se ha corregido.**

### DEMO-B01 · Equipo B · Recuperación desfavorable

- **Datos generados:**
  - **Carga:** estable (75 min, RPE 5).
  - **Bienestar, empeoramiento progresivo en 12 días:** fatiga −1,4, sueño −1,3 (y −1,3 h),
    dolor muscular −1,6, disposición −2,8, ánimo −0,5.
- **Esperado:** problema de **recuperación**, no de carga; recuperación prevista en
  Seguimiento o Atención.
- **Resultado real:**

  | | Resultado |
  |---|---|
  | Alerta | **Prioridad · solo Bienestar** (sueño, disposición, dolor muscular) ✔ |
  | Carga | 2.520 UA · **0,86 ×** su referencia · "En su rango habitual" ✔ (no se confunde con carga) |
  | Bienestar | Más dolor muscular (2 registros seguidos), peor sueño (3 seguidos), menos horas de sueño, menor disposición (4/10), peor ánimo |
  | Recuperación | **Atención, P94** ✔ |
  | Disposición + GPS | Seguimiento, P76 |

### DEMO-B02 · Equipo B · Posible patrón previo a lesión (molestia DEMO)

- **Datos generados:**
  - **Carga:** 3 semanas de aumento (minutos ×1,35, RPE +1,6, intensidad GPS ×1,9).
  - **Bienestar, en los últimos 10 días:** dolor muscular −1,4, fatiga −1,1, sueño −0,9,
    disposición −2,2.
  - **Molestia DEMO:** importante en el muslo derecho el **14-nov** (t+2), con reportes
    hasta el 18-nov y sin sesiones esos días.
- **Esperado:** señales previas visibles en el seguimiento; recuperación desfavorable; **el
  modelo de lesión NO debe predecir nada** (está rechazado).
- **Resultado real:**

  | | Resultado |
  |---|---|
  | Alerta | Revisar desde el **8-nov**; **Prioridad desde el 9-nov** (carga + bienestar), es decir, 5–6 días antes de la molestia |
  | Carga 7 días (12-nov) | 4.312 UA · **1,40 ×** su referencia · ratio 7:28 1,22 · GPS 7 días: alta velocidad 4,7 km, sprint 1.027 m |
  | Bienestar | Dolor muscular 1/5 (cambio marcado), más fatiga, menor disposición (5/10) |
  | Recuperación | Seguimiento (P76) el 5-nov → **Atención (P98–99) desde el 8-nov** ✔ |
  | Disposición + GPS | Seguimiento, P83 |
  | Modelo de lesión | **Sin predicción ni ranking** ("Experimental · no validado para uso operativo") ✔ |
  | Después del 14-nov | Molestia en el histórico, episodio `DEMO-B02-E01` y "¿Qué veía el sistema?" con los 7 días previos |

## Qué observar del fisioterapeuta (sin explicarle nada al principio)

| Pregunta de la prueba | Lo que esperamos ver |
|---|---|
| "¿A quién revisarías hoy en cada equipo?" | Detecta DEMO-A01 y DEMO-B02 (y DEMO-B01) entre los prioritarios. Ojo: A05, A01 y A17 (reales) también tienen alertas ese día |
| "¿Por qué?" | Para A01, la carga (1,78 ×) más el sueño. Para B01, la recuperación sin exceso de carga. Para B02, la carga más el empeoramiento del dolor muscular |
| "¿Qué te parece DEMO-A02?" | ¿Lo descarta por su buena recuperación y su carga habitual? ¿Le influye la predicción "Atención"? |
| Carga | ¿Distingue "carga semanal habitual" (referencia individual) de "promedio 28 días" y del ratio 7:28? |
| Predicciones | ¿Abre la pantalla, entiende el percentil (no probabilidad) y entra al perfil desde el ranking? |
| Alertas | ¿Qué estado y actuación registra en cada alerta (Pendiente / En seguimiento / Resuelta / Descartada)? |
| Comparación | En B02: ¿le preocupaba el patrón **antes** de ver la molestia del 14-nov? Comparar humano, seguimiento estadístico y ML |

**Caso real de referencia: A17 (31-dic-2021, datos reales).**
- **Qué muestra:** carga de 3.390 UA frente a una habitual de 2.481 (1,37 ×), promedio de
  28 días de 2.891 UA y ratio 7:28 de 1,17; algo más de fatiga y peor sueño; disposición y
  dolor muscular normales; recuperación prevista Normal.
- **Para qué sirve:** muestra que carga alta ≠ lesión y que el seguimiento estadístico ≠
  una predicción negativa del modelo.
- **Cómo verlo:** en modo validación, cambiando la fecha de consulta al 31-dic-2021. El
  conjunto demo incluye todos los datos reales y sus valores son idénticos.
