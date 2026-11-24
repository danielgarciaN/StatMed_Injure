# Resumen del seguimiento, gestión de alertas y cronología (iteración 5)

## 1. Resumen del seguimiento (perfil del jugador)

Objetivo: que un fisioterapeuta responda en menos de 30 segundos a cuatro preguntas.

| Pregunta | Origen | Ejemplo real |
|---|---|---|
| ¿Qué le está pasando? | **Seguimiento** (estadística individual) + **contexto del dato** | "Peor calidad del sueño respecto a su referencia habitual (cambio marcado)." · "Carga de la semana incompleta: 4 de 7 días con dato; no se compara con su referencia." |
| ¿Por qué revisarlo? | Alerta activa (motor de reglas) | "Alerta de prioridad: 3 cambios detectados (bienestar) · Pendiente." |
| ¿Qué podría pasar mañana? | **Predicción** de recuperación (solo modelo aprobado) | "El modelo de recuperación estima para mañana un dolor muscular algo superior a lo habitual (percentil 88)." |
| Aspectos a revisar | Derivados de los hallazgos (qué comprobar, nunca qué hacer) | "Calidad y horas de sueño de los últimos días" · "Contexto del incremento de carga (tipo de sesiones, minutos, partido)" |

### Motor

Está en [`backend/app/services/summary.py`](../../backend/app/services/summary.py).

- **Entra:** lecturas de bienestar ya interpretadas, contexto de carga (ratio frente a la
  referencia, días con dato), estado (molestia o enfermedad), alerta activa con sus
  señales y rachas, cobertura del cuestionario y salida del modelo de recuperación.
- **Sale:** 1–4 hallazgos ordenados por prioridad. El orden es: molestia, enfermedad,
  señales directas de la alerta, cambios de bienestar (por desviación y racha), carga y,
  por último, contexto del dato.
- **Determinista y sin LLM:** las frases salen del sistema de lenguaje parametrizado
  ([metric-definitions.md](../data/metric-definitions.md)).
- **Procedencia:** cada frase lleva su etiqueta, para no mezclar seguimiento y modelo.
- **Sin órdenes clínicas:** nunca dice "reducir carga" ni "no debe entrenar". Hay un test
  que lo vigila.

### Ejemplos generados (datos reales)

- **A16 · 31-dic-2021:**
  - "Peor estado de ánimo en comparación con su nivel habitual (cambio marcado)."
  - "Registra menor disposición para entrenar que en sus semanas previas (cambio marcado)."
  - Mañana: "no anticipa más dolor muscular de lo habitual".
- **A17 · 31-dic-2021:**
  - "Carga de los últimos 7 días claramente superior a su referencia individual (1,37 × su
    carga semanal habitual)."
  - "Registra más fatiga que en sus semanas previas."
- **A07 · 20-oct-2020:**
  - "Peor calidad del sueño …"
  - "Última molestia hace 4 días (16 oct 2020)."
  - A revisar: "Evolución desde la última molestia reportada".
- **A01 · 31-dic-2021:**
  - "Sin cambios relevantes respecto a su referencia en los datos disponibles."
  - "Carga de la semana incompleta: 5 de 7 días con dato."

## 2. Gestión de alertas

Lista compacta: jugador, categoría, nivel, número de cambios, fecha y estado. Al pulsar se
abre el detalle, con las señales y la **gestión**.

- **Estados:** Pendiente → En seguimiento → Resuelta / Descartada.
- **Cada actuación registra:** estado, actuación, observación, **autor** (obligatorio) y
  fecha.
- **Separación del contenido automático:** todo es manual y está etiquetado "Staff · manual".
- **Solo inserción:** el historial no se edita ni se borra. El estado actual es el de la
  última actuación.
- **Historial:** alerta generada (sistema) → revisión → actuación → resolución.
- **Almacenamiento:**
  - producción: tabla `alert_actions` (migración `20261125100000`), con RLS (la API lee e
    inserta, sin claves foráneas que una recarga del pipeline pudiera borrar);
  - local: `data/reference/alert_actions.csv`.
- **API:** `POST /alerts/{id}/actions` y el detalle `GET /alerts/{id}` con `actions`.

## 3. Cronología

- **Tipos:** entrenamiento, partido, **descanso del equipo**, **sin dato** (el equipo
  entrenó y él no registró nada), molestia, enfermedad, inicio de episodio, alerta,
  predicción (recuperación en Atención) y actuación del staff.
- **Agrupación:** los días seguidos sin dato o de descanso forman un solo tramo, para no
  saturar.
- **Procedencia:** cada evento lleva la suya (dato, seguimiento, modelo, staff · manual).
- **Filtros:** por tipo. Los entrenamientos están ocultos por defecto.

## 4. Contexto que solo se muestra si existe

Historial de molestias, zona, partido y GPS ya se muestran. Motivo de ausencia, próxima
sesión, próximo partido, tests físicos y asimetrías **no existen en SoccerMon**, así que
no se muestran ni se inventan. La ficha del jugador acepta posición y atributos
(`data/reference/player_attributes.csv`) cuando el club los aporte.
