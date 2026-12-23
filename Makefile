.PHONY: install test lint format api

install:
	pip install -e ".[dev]"

test:
	pytest -q

lint:
	ruff check ledgerlens tests scripts
	ruff format --check ledgerlens tests scripts

format:
	ruff format ledgerlens tests scripts
	ruff check --fix ledgerlens tests scripts

api:
	uvicorn ledgerlens.interfaces.api.main:app --reload
