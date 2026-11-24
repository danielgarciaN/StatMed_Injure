# Definiciones de métricas, escalas y lenguaje

**Fuente única:** [`src/monitoring/metric_definitions.py`](../../src/monitoring/metric_definitions.py).
El pipeline la publica en el catálogo y la API interpreta cada cambio con ella. **El
frontend nunca decide la orientación de una métrica.**

## 1. Escalas de SoccerMon verificadas

No se pudo leer el artículo original: Nature pide inicio de sesión y PubMed Central no lo
tiene. Por eso se verificaron con los propios datos (27.911 jugador-días):

| Métrica | Valores observados | Orientación verificada | Evidencia |
|---|---|---|---|
| Fatiga | 1–5 | 5 = muy fresco | Baja tras partido (−0,19) y tras más carga (ρ = −0,15) |
| Dolor muscular | 1–5 | 5 = sin dolor | Baja tras partido (−0,15) y tras más carga (ρ = −0,15) |
| Estrés | 1–5 | 5 = muy relajado | Correlaciona con ánimo (ρ = 0,61) |
| Estado de ánimo | 1–5 | 5 = muy bueno | Correlaciona con estrés y sueño |
| Calidad del sueño | 1–5 | 5 = muy buena | Correlaciona con fatiga (0,40) y ánimo (0,42) |
| Horas de sueño | 3–12 h | más = mejor (dentro de lo razonable) | Baja tras partido (−0,15 h) |
| Disposición para entrenar | 1–10 | 10 = muy dispuesto | Baja tras partido (−0,72) |

- **Correlaciones entre las siete variables:** todas positivas (Spearman 0,07–0,61). Por
  tanto, **en todas, más alto = mejor estado**.
- **Antes de esta verificación:** el backend ya usaba esta orientación. El problema estaba
  en la presentación:
  - "Dolor muscular por debajo de su rango habitual" significaba en realidad **más dolor**;
  - los cambios se mostraban con signo bruto ("−1,3") y un color que dependía del signo.

## 2. Valor, cambio numérico y cambio de estado

Cada lectura de la API separa tres cosas:

| Campo | Qué es | Ejemplo (dolor muscular 2 frente a habitual 3,3) |
|---|---|---|
| `raw_change` | valor − habitual | −1,3 |
| `health_direction` | cambio de ESTADO | `worsening` |
| `state_label` / `change_label` | lo que se lee | "Más dolor muscular de lo habitual" · "Peor · 1,3 puntos" |
| `tone` | color | `unfavorable` (ámbar) |

**Regla:**
- `stable` si el valor está dentro de su rango habitual o si el cambio es menor que el
  mínimo relevante (0,5 puntos; 1 punto en disposición).
- Si no, `improving` o `worsening` según la orientación.

**Carga:** no tiene "mejor". La API usa `higher` / `lower`, y solo se colorea el exceso.

**Colores:**
- verde = evolución favorable;
- ámbar = desfavorable;
- sin color = estable o sin dato.

**Nunca "positivo = verde".**

## 3. Disposición ≠ disponibilidad

La disposición para entrenar es **una respuesta subjetiva** del jugador. No indica
disponibilidad médica, y una disposición baja no se interpreta como lesión. SoccerMon no
registra disponibilidad ni RTP, así que la app los muestra como "no registrados".

## 4. Lenguaje parametrizado (sin LLM)

[`backend/app/services/language.py`](../../backend/app/services/language.py) construye las
frases a partir de atributos, no de textos escritos por jugador.

- **Atributos:** métrica (`worse_state` / `better_state`), dirección, magnitud (ligero /
  moderado / marcado, según las desviaciones personales), duración (registros seguidos),
  cobertura y procedencia.
- **Variantes:** un pequeño catálogo de estructuras ("… respecto a su referencia
  habitual", "… durante N registros seguidos", "Registra … que en sus semanas previas").
  La variante se elige con un hash estable de (jugador, fecha, métrica): el mismo caso da
  siempre la misma frase, así que es testeable, y hay variedad entre jugadores.
- **Ejemplos reales:**
  - "Peor calidad del sueño respecto a su referencia habitual (cambio marcado)."
  - "3 registros seguidos con menor disposición para entrenar que de costumbre."
