# Atajos del proyecto. En Windows sin make, usa los comandos de la derecha (README).
PY ?= python

setup:            ## Instala dependencias de Python y del frontend
	$(PY) -m pip install -e ".[dev]"
	cd frontend && npm ci

pipeline:         ## Bronze -> Silver -> Gold -> features -> señales/alertas (datos reales)
	$(PY) -m pipeline.run

pipeline-sample:  ## Igual, con la muestra versionada (sin descargar nada)
	$(PY) -m pipeline.run --sample

load:             ## Pipeline + carga en Supabase (requiere PIPELINE_DATABASE_URL)
	$(PY) -m pipeline.run --load

models:           ## Entrena y evalúa baselines y modelos (experimento)
	$(PY) -m src.models.train

ml:               ## Flujo ML completo: datos -> perfilado -> lesión -> recuperación -> GPS + histórico walk-forward -> inferencia
	$(PY) -m pipeline.run
	$(PY) -m src.models.profiling
	$(PY) -m src.models.injury_experiment
	$(PY) -m src.models.recovery_experiment
	$(PY) -m src.models.gps_history_experiment
	$(PY) -m src.models.readiness_gps
	$(PY) -m pipeline.run

readiness:        ## Modelo de producto Disposición prevista + GPS (registro + histórico walk-forward)
	$(PY) -m src.models.readiness_gps

demo:             ## MODO VALIDACIÓN: data/demo = SoccerMon real + 4 escenarios sintéticos
	$(PY) -m pipeline.run --demo

api-demo:         ## API sobre el conjunto de validación (nunca toca data/)
	cd backend && DATA_SOURCE=files DATA_DIR=../data/demo $(PY) -m uvicorn app.main:app --reload --port 8000

survival:         ## Experimento DeepHit (opcional; requiere pip install -e ".[survival]")
	$(PY) -m src.models.survival

test:             ## Tests de Python
	$(PY) -m pytest -q

lint:             ## Linter de Python
	$(PY) -m ruff check .

api:              ## Backend local en http://127.0.0.1:8000
	$(PY) -m uvicorn app.main:app --app-dir backend --reload

web:              ## Frontend local en http://localhost:3000
	cd frontend && npm run dev

check: lint test  ## Todo lo que comprueba la CI para Python
	cd frontend && npm run lint && npm run typecheck && npm run build

.PHONY: setup pipeline pipeline-sample load models ml readiness demo api-demo survival test lint api web check
