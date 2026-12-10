.DEFAULT_GOAL := help
.PHONY: help setup check format lint typecheck test test-unit test-integration docker-test next-task run-tasks

PY_PATHS := src tests

help: ## List targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-18s %s\n", $$1, $$2}'

setup: ## Install deps into .venv (uv)
	uv sync

check: ## Green gate: format check + lint + typecheck
	uv run ruff format --check $(PY_PATHS)
	uv run ruff check $(PY_PATHS)
	uv run ty check $(PY_PATHS)

format: ## Auto-format + autofix lint
	uv run ruff format $(PY_PATHS)
	uv run ruff check --fix $(PY_PATHS)

lint: ## Lint only
	uv run ruff check $(PY_PATHS)

typecheck: ## Type-check only
	uv run ty check $(PY_PATHS)

test: test-unit ## Default test lane (hermetic unit tests)

test-unit: ## Hermetic tests: Fake adapters, no network, no keys
	uv run pytest tests/unit -q

test-integration: ## Real external services (marker `integration`); exit 5 = no tests collected yet
	uv run pytest tests/integration -q -m integration || [ $$? -eq 5 ]

docker-test: ## Green gate (check + unit tests) inside a clean container
	docker compose run --rm --build test

next-task: ## Show the next unblocked task in .tasks/
	@bash .agents/scripts/next-task.sh

run-tasks: ## Run all pending tasks, fresh CLI context each (CLI=claude|codex)
	@bash .agents/scripts/run-tasks.sh
