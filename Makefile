# On Windows without `make`, run the commands shown in README.md directly.
PY ?= python

setup:
	$(PY) -m venv .venv
	.venv/bin/python -m pip install -e ".[dev]" || .venv/Scripts/python -m pip install -e ".[dev]"

setup-all:
	$(PY) -m pip install -e ".[all]"

test:
	$(PY) -m pytest -q

smoke:
	$(PY) -m pipeline.cli smoke

run:
	$(PY) -m pipeline.cli run --repo configs/repos/official_repo.yaml

api:
	$(PY) -m uvicorn backend.api.main:app --reload --port 8000

ui:
	cd frontend && npm install && npm run dev

lint:
	$(PY) -m ruff check .

.PHONY: setup setup-all test smoke run api ui lint
