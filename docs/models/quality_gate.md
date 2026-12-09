# Puerta de calidad de los modelos (v2, prerregistrada)

**Fijada antes de ejecutar los experimentos de la iteración de noviembre de 2026** (lesión
ampliada, supervivencia y recuperación). Código: [`src/models/quality_gate.py`](../../src/models/quality_gate.py).
El commit que introduce este fichero es anterior a cualquier resultado nuevo.

## Estados

| Estado | Qué significa | Qué ve el producto |
|---|---|---|
| **APPROVED** | Mejora demostrada, estable, sin más carga de falsas alertas y útil | Predicción operativa (nivel, percentil, factores SHAP) |
| **EXPERIMENTAL** | Mejor que el baseline en estimación puntual, sin evidencia suficiente | "Experimental · no disponible para uso operativo". Sin puntuaciones |
| **REJECTED** | No mejora al baseline o empeora la carga de revisión | "No disponible" |

## Criterios (frente al mejor baseline, mismas filas y particiones)

| | Criterio | Regla |
|---|---|---|
| C1 | Mejora significativa | IC 95 % (bootstrap por jugador) de la diferencia de PR-AUC > 0 en validación temporal **y** por jugador. *Igual que la puerta v1* |
| C2 | Estabilidad | PR-AUC ≥ baseline en al menos 2 de los 3 periodos temporales |
| C3 | Carga de falsas alertas | Con el top 10 % revisado, revisiones por acierto ≤ las del baseline |
| C4 | Utilidad operativa | Recall al 10 % (por **episodio** en lesión) ≥ el del baseline |

**APPROVED** = C1 ∧ C2 ∧ C3 ∧ C4 · **EXPERIMENTAL** = no aprobado ∧ mejor en estimación
puntual (temporal y LOPO) ∧ C3 ∧ C4 · **REJECTED** = el resto.

## Por qué así

- C1 es el criterio de siempre: sin significación no hay evidencia, con ~30 inicios de episodio.
- C2, C3 y C4 añaden lo que importa al staff: que no funcione solo en un semestre, que no
  multiplique las revisiones inútiles y que anticipe episodios (no solo días).
- El estado intermedio EXPERIMENTAL permite enseñar con honestidad un modelo prometedor
  sin exponer puntuaciones.

## Registro de cambios

| Versión | Fecha | Cambio |
|---|---|---|
| v1 | 16-nov-2026 | Solo C1 |
| v2 | 23-nov-2026 | Añade C2–C4 y los tres estados. Definida antes de ver los resultados nuevos |

## Resultados al aplicarla (iteración 3)

| Modelo | Estado |
|---|---|
| Lesión · regresión logística / Random Forest / XGBoost | REJECTED (C1 no se cumple) |
| Recuperación · dolor muscular, disposición, fatiga, bienestar (RF y XGBoost) | APPROVED |
| Recuperación · regresión logística | approved (disposición, bienestar), experimental (fatiga), rejected (dolor muscular) |
| Recuperación + GPS frente a recuperación sin GPS (iteración 4) | REJECTED (dolor muscular, fatiga, bienestar), EXPERIMENTAL (disposición) |
| Iteración 5 (carga corregida) · recuperación | APPROVED (cuatro targets con XGBoost y RF) |
| Iteración 5 · lesión | REJECTED (los tres modelos) |
| Iteración 5 · GPS 2020 frente a sin GPS | EXPERIMENTAL (dolor muscular, disposición), REJECTED (fatiga, bienestar) |
| GPS 2020–2021 frente a sin GPS (adenda) | **APPROVED (disposición)**, EXPERIMENTAL (bienestar), REJECTED (dolor muscular, fatiga) |
| Iteración final · GPS corregido (día sin registro ≠ 0) frente a sin GPS | **APPROVED (disposición, se mantiene)**, EXPERIMENTAL (dolor muscular, fatiga, bienestar) |
| Iteración final · lesión, 6 candidatos prerregistrados | Elegido LR-abs-locf: **REJECTED**; LR-abs-team EXPERIMENTAL; resto REJECTED (C1 en ninguno) → decisión B, modelo retirado de la app |

