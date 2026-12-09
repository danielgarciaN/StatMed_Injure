# Experimento DeepHit (supervivencia) · comparación avanzada

> **Iteración final:** DeepHit (64-32, α 0,5) se repitió junto a Cox y un modelo de riesgo
> discreto: C-index 0,682 cronológico / 0,597 por grupos frente a 0,853 / 0,702 de la regla
> simple. Ver [injury_final_results.md](injury_final_results.md#5-supervivencia).

**Decisión: no se usa en producto.** Código: [`src/models/survival.py`](../../src/models/survival.py)
(`python -m src.models.survival`, requiere `torch`) · resultados: `models/results/survival_summary.json`.

## Formulación

| | |
|---|---|
| Unidad | Jugador-día en riesgo (23.872 filas) |
| Evento | Inicio de episodio en (t, t+7] → **210 eventos**, 10 jugadores |
| Tiempo | Días hasta el inicio (1–7) |
| **Censura** | Si el periodo observado termina antes de 7 días sin evento: censura ese día (**300 filas**). La clasificación descartaba esas filas |
| Entrada | **21 días** de histórico diario (carga, 7 ítems de bienestar, cuestionario respondido, sesión, molestia reportada) + máscaras de ausencia + historial = 464 variables. Huecos: mediana personal del pasado (causal) |
| Salida | Distribución sobre los días 1–7 y "más allá"; riesgo = incidencia acumulada a 7 días |
| Pérdida | DeepHit (Lee et al., 2018): α·verosimilitud con censura + (1 − α)·ranking, σ = 0,1. Implementada en PyTorch (~30 líneas) |

## Configuraciones (punto de partida del artículo, no copia)

| Config. | Capas | α | C-index temporal (media de 3 periodos) | Brier a 7 días |
|---|---|---|---|---|
| Artículo | 256-128-64 | 0,2 | 0,634 | 0,717 |
| Pequeña | 64-32 | 0,2 | 0,660 | 0,745 |
| **Pequeña, α = 0,5** | 64-32 | 0,5 | **0,757** | 0,556 |

Selección: mejor C-index en el **primer** periodo (esa cifra queda algo optimista para la
elegida). Early stopping con el último 20 % cronológico de cada train.

## Comparación (mismas filas y particiones; métrica de supervivencia: C-index)

| | DeepHit (64-32, α 0,5) | Baseline molestia reciente | Regresión logística (misma entrada) |
|---|---|---|---|
| Temporal (3 periodos) | 0,757 | **0,853** | 0,717 |
| Por grupos de jugadores (5 grupos) | 0,611 | **0,702** | 0,569 |

- **La regla simple supera a DeepHit en todos los periodos.**
- **Brier a 7 días:** 0,56 frente a 0,007 prediciendo la prevalencia. DeepHit está **muy
  mal calibrado**: el término de ranking empuja el riesgo acumulado hacia arriba. Sus
  salidas no se podrían leer como probabilidades.
- **Validación por jugador:** se usaron 5 grupos de jugadores en lugar de dejar fuera uno
  a uno (50 entrenamientos de red por configuración): es la versión computacionalmente
  viable de la misma idea.
- **No es comparable con PR-AUC** ni con el 0,762 del artículo, que usó informes de lesión
  no públicos y otra definición de evento.

## Por qué no funciona aquí

30 inicios en 10 jugadores no bastan para que una red con 464 entradas aprenda algo más
que "quién tuvo molestias antes", que la regla captura directamente. **SHAP no se calculó**
para DeepHit: sin ventaja sobre la regla no aporta (KernelSHAP sobre 464 entradas sería caro
y poco estable).

## Cuándo reintentarlo

Con más eventos (otras temporadas, lesiones diagnosticadas con fecha de alta) y el GPS de
2021; mantener la censura y la comparación con la regla simple.
