# Predicción de lesión · iteración 3

> **Estado final:** la iteración final ([injury_final_results.md](injury_final_results.md))
> confirmó el resultado y el modelo de lesión **se retiró de la aplicación** (decisión B).
> Este documento conserva la iteración 3 como investigación.

**Decisión (iteración 3): REJECTED** (puerta v2 prerregistrada, [quality_gate.md](quality_gate.md)).
Código:
[`src/models/injury_experiment.py`](../../src/models/injury_experiment.py) · resultados:
`models/results/injury_summary.json`.

## Datos

23.572 jugador-días en riesgo, **210 positivos** (0,89 %), **30 inicios de episodio
utilizables en 10 jugadores** (19 en la validación temporal, 30 por jugador). Ningún dato
nuevo de lesión en esta iteración: el GPS de 2021 no está disponible en local.

## Horizontes (mismo episodio, distinta ventana)

| Target | Positivos | Prevalencia | Episodios | Jugadores | Molestia reciente PR-AUC (temp.) | Reg. logística PR-AUC (temp.) |
|---|---|---|---|---|---|---|
| 1 día | 30 | 0,13 % | 30 | 10 | 0,008 | 0,004 |
| 3 días | 90 | 0,38 % | 30 | 10 | 0,024 | 0,013 |
| 5 días | 150 | 0,63 % | 30 | 10 | 0,042 | 0,039 |
| **7 días** | **210** | **0,89 %** | **30** | **10** | **0,062** | **0,059** |

Se mantiene **7 días**: más filas positivas con los mismos episodios y es la semana de
planificación del staff. Ningún horizonte cambia la conclusión.

## Resultados (k = 7)

Hiperparámetros elegidos dentro de cada train (validación interna cronológica).

| Candidato | PR-AUC temporal [IC 95 %] | PR-AUC por jugador | Recall@5 % | Recall@10 % | Episodios anticipados (temp. / jugador) |
|---|---|---|---|---|---|
| **Molestia reciente** | **0,062** [0,009–0,156] | **0,104** | 0,53 | 0,53 | 10/19 · 18/30 |
| Regresión logística | 0,059 [0,005–0,193] | 0,110 | 0,45 | 0,54 | **11/19** · 18/30 |
| Random Forest | 0,040 | 0,031 | 0,37 | 0,41 | 10/19 · 15/30 |
| XGBoost | 0,032 | 0,101 | 0,32 | 0,38 | 10/19 · **19/30** |
| Regla de monitorización | 0,006 | 0,009 | 0,08 | 0,11 | 3/19 · 9/30 |
| ACWR | 0,006 | 0,009 | 0,01 | 0,02 | 2/19 · 7/30 |

Antelación mediana de los episodios anticipados: **7 días** (el primer aviso llega al
principio de la ventana: lo que prioriza es el historial, no un cambio de los días previos).

**Puerta v2:** C1 (mejora significativa) **no** se cumple en ningún modelo (el IC de la
diferencia incluye el 0). RF y XGBoost tampoco son estables (C2). → los tres **REJECTED**.

## Presupuesto de alertas (validación temporal, 19 episodios)

| Revisión | Molestia reciente: episodios / falsos avisos / revisiones por episodio | Regresión logística |
|---|---|---|
| 1 jugador/día y equipo | 7 / 1.045 / 154 | **9** / 1.042 / **120** |
| 2 jugadores/día y equipo | 10 / 2.053 / 212 | **12** / 2.045 / **177** |
| Top 5 % | 10 / 961 / 103 | 10 / 971 / 103 |
| Top 10 % | 10 / 1.992 / 206 | 11 / 1.990 / 188 |

Hacen falta **más de 100 revisiones por cada episodio anticipado**. Operativamente, el
modelo no justifica una alerta diaria de lesión.

## Ablaciones (PR-AUC temporal / por jugador)

| Variante | Reg. logística | XGBoost |
|---|---|---|
| Solo absolutas | **0,069 / 0,133** | 0,052 / 0,070 |
| Absolutas + personales (principal) | 0,059 / 0,110 | 0,032 / 0,101 |
| Sin missingness del cuestionario | 0,057 / 0,113 | 0,032 / 0,126 |

- **Las features personales no mejoran la predicción de lesión** (al revés de lo que pasa
  en recuperación). La señal está en el historial de molestias.
- Quitar `wellness_missing_7d` apenas cambia: la ausencia de cuestionario **no** es una
  señal fiable aquí. En cualquier caso sería un proxy de adherencia o de qué se registra,
  nunca una causa ("no rellenar el cuestionario no provoca lesiones").

## Imputación (regresión logística, PR-AUC temporal / por jugador)

| Método | Nulos restantes | Temporal | Por jugador |
|---|---|---|---|
| Ninguna (mediana global + indicador, en el Pipeline) | 20,3 % | 0,059 | 0,110 |
| Mediana personal del pasado | 3,8 % | 0,061 | 0,106 |
| Arrastre del último valor (≤ 7 días) | 14,7 % | 0,062 | 0,098 |
| "Bespoke" (arrastre ≤ 3 días → mediana personal) | 3,8 % | 0,065 | 0,109 |
| Interpolación lineal (**usa el futuro**) | 0,3 % | 0,067 | 0,101 |

Las diferencias son menores que el ruido. La interpolación lineal mejora algo en temporal
**porque mira valores posteriores**: no es utilizable en producción y explica parte del
optimismo de enfoques que la usan. Las distribuciones apenas cambian (fatiga media 7 d:
media 3,03 ± 0,43 sin imputar, 3,03 ± 0,41 con "bespoke").

## SHAP

- **XGBoost (TreeSHAP):** días desde la última molestia (0,91), disposición de 7 días (0,47),
  calidad del sueño (0,43), carga semanal frente a lo habitual (0,40).
- **Regresión logística (coeficiente × valor):** calidad del sueño de 7 días, días desde la
  última sesión, minutos de 7 días.

No se muestran en el frontend: el modelo no está aprobado.

## Tipos de lesión

SoccerMon solo registra **zona y gravedad autorreportadas**: no permite distinguir agudo /
sobrecarga ni contacto / sin contacto. El 97,5 % de los episodios es de miembro inferior
(muslo derecho 17, rodilla derecha 13…); 29 leves y 11 importantes. Mezclar mecanismos
distintos limita la predicción, pero con 30 inicios no se pueden separar modelos.
