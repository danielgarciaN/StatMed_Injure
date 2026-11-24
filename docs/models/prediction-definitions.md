# Predicciones: definiciones para el producto

## Tres conceptos separados

| | Pregunta | Qué es | Estado |
|---|---|---|---|
| A · Seguimiento estadístico | ¿Qué está ocurriendo ahora? | Compara al jugador consigo mismo. **No es ML** | Siempre activo |
| B · Recuperación prevista | ¿Cómo podría responder mañana? | ML: más dolor muscular de lo habitual mañana | Aprobado (puerta v2) |
| C · Modelo de lesión | ¿El patrón reciente se parece a los que precedieron molestias? | ML experimental. **No diagnostica** | No aprobado: sin salidas en la app |

La página **Predicciones** (`/predictions`) explica cada modelo en lenguaje sencillo: qué
predice, el horizonte, qué datos usa, qué devuelve, el resultado de la validación, sus
limitaciones y si está disponible. Las métricas técnicas (PR-AUC, IC bootstrap, LOPO,
C-index) quedan detrás de "Ver metodología". Las cifras llegan del catálogo del pipeline
(`model_overview`), que solo copia resultados ya calculados.

## Salida de recuperación para un jugador

- **Nivel:**
  - **Atención:** la estimación está en el 10 % más alto de las de validación;
  - **Seguimiento:** en el 25 % más alto;
  - **Normal:** el resto;
  - **Datos insuficientes:** con cobertura baja.
- **Percentil:** se muestra como "Percentil 94", con esta explicación debajo: *"Esta
  estimación está entre el 6 % de puntuaciones más altas generadas durante la validación.
  No significa un 94 % de probabilidad."*
- **Factores:**
  - las contribuciones exactas del modelo (TreeSHAP; en la interfaz no se usa la palabra
    "SHAP");
  - **con el valor real** de la variable, por ejemplo "Dolor muscular hoy frente a lo
    habitual · Más dolor muscular que lo habitual · 1,5 desv." o "RPE de hoy · 8 / 10";
  - y su efecto: ↑ "Aumenta la estimación" / ↓ "Reduce la estimación". El efecto no
    implica causa.

## Histórico honesto y alineación temporal

- **Out-of-sample:** cada salida histórica la genera un modelo reentrenado cada mes solo
  con el pasado (walk-forward). Nunca se usa el modelo final para el histórico.
- **Alineación t → t+1:**
  - la predicción hecha en t estima el estado de t+1;
  - cada fila de `model_outputs` guarda `observed_outcome`, el resultado real de t+1
    según el mismo target del modelo;
  - el gráfico marca el evento **en el día de la predicción**.
- **Corrección de esta iteración:** antes se marcaba el dolor alto del mismo día t, y además
  con otra definición distinta del target, así que había un desfase de un día. Hay tests
  que lo comprueban.
- **Explicación del gráfico (en la app):** qué se predice, qué es el eje Y (percentil
  0–100; 100 = entre las más altas), qué es el percentil, con qué evento real se compara y
  el horizonte (1 día).
