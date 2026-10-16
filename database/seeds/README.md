# Seed de desarrollo

El fixture canónico está en `data/samples/synthetic.json`, generado con UUIDv5
deterministas por `scripts/generate_mock.py`. No se incluyen duplicados SQL de los datos.

Desde raíz:

```powershell
.\.venv\Scripts\python -m scripts.seed_demo
# O exportar SQL sintético para el SQL Editor/MCP:
.\.venv\Scripts\python -m scripts.seed_demo --sql .artifacts/seed.sql
```

La carga requiere `PIPELINE_DATABASE_URL`. Usa una sola transacción y upsert por ID;
no borra registros. El export SQL solo acepta fuentes synthetic y usa
ON CONFLICT DO NOTHING. Se ha aplicado a Supabase mediante MCP.

12 jugadores, 14 sesiones, 168 métricas, 168 wellness, 168 disponibilidades,
4 alertas, 1 fuente. Lesiones, tests físicos y métricas derivadas vacíos.
No constituye estudio, evidencia, validación de modelo ni resultado del TFM.
