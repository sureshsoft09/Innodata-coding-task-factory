# On Windows without `make`, run the commands shown in README.md directly.
PY ?= python

setup:
	$(PY) -m venv .venv
	.venv/bin/python -m pip install -e ".[vertex,harbor,api,dev]" || .venv/Scripts/python -m pip install -e ".[vertex,api,dev]"

setup-all:
	$(PY) -m pip install -e ".[all]"

test:
	$(PY) -m pytest -q

smoke:
	$(PY) -m pipeline.cli smoke

run-click:
	$(PY) -m pipeline.cli run --repo configs/repos/pallets_click.yaml --config configs/click_run.yaml --llm vertex --strategies S2,S3

docker-build:
	docker build -t task-factory .

docker-smoke:
	docker run --rm task-factory smoke

api:
	$(PY) -m uvicorn backend.api.main:app --reload --port 8000

ui:
	cd frontend && npm install && npm run dev

lint:
	$(PY) -m ruff check .

.PHONY: setup setup-all test smoke run-click docker-build docker-smoke api ui lint
