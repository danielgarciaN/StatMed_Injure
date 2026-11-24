# Modelos

| Carpeta | Qué hay | En Git |
|---|---|---|
| `results/` | `summary.json` (métricas, comparación, errores, decisión), `train_log.txt` | Sí (las predicciones `.parquet`, no) |
| `trained/` | Artefacto `.joblib` del modelo registrado | No: se regenera con `make ml` |
| `metadata/` | Ficha de cada versión (features, fechas, target, umbrales, métricas) y `current.json` | Sí |
| [`model_card.md`](../docs/models/model_card.md) | Ficha del modelo para personas | Sí |

Flujo: `python -m pipeline.run` → `python -m src.models.train` (experimento + registro)
→ `python -m pipeline.run` (inferencia: escribe `model_outputs` solo si el modelo
registrado está aprobado). Detalle: [docs/models/ml_pipeline.md](../docs/models/ml_pipeline.md).
