.DEFAULT_GOAL := help
.PHONY: help setup qwen up down seed reindex serve migrate db-up db-down db-psql check format lint typecheck test test-unit test-db test-integration test-live test-e2e test-e2e-local test-playground test-readme record-demos deploy benchmark benchmark-imports eval eval-embeddings eval-scorers eval-holdout eval-judge docker-test next-task run-tasks

PY_PATHS := src api tests evals
TEST_DB_PORT ?= 55433
TEST_DATABASE_URL := postgresql://search:search@localhost:$(TEST_DB_PORT)/search_test
EVAL_DB_PORT ?= 55434
EVAL_DATABASE_URL := postgresql://search:search@localhost:$(EVAL_DB_PORT)/search_eval
EVAL_LABEL ?= current ranking
EVAL_OUT_DIR ?= docs/evals
EVAL_DATASET ?= evals/datasets/search_golden.json
EVAL_WITH_TAGS ?= 0
EVAL_KEYWORD_ONLY ?= 0

help: ## List targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-18s %s\n", $$1, $$2}'

setup: ## Install deps into .venv (uv)
	uv sync

qwen: ## Install the benchmarked Qwen 4B model into a running local Ollama
	bash scripts/qwen.sh

up: ## Build and start the stack (db + api on :8000; api migrates on start), wait until healthy
	docker compose up -d --build --wait db api

down: ## Stop the stack (data kept in the pgdata volume)
	docker compose down

ifdef SEED_MODEL_DIR
seed:
	uv run --locked python -m search_api.seed --in-process "$$SEED_MODEL_DIR"
else
seed: up ## Load the golden demo data (8 clients, 18 documents) through the API; safe to re-run
	docker compose --profile seed run --rm seed
endif

reindex: ## Re-embed all stored documents in the running stack (make up first)
	docker compose exec -T api python -m search_api.reindex

serve: ## Local uvicorn with reload against SEARCH_API_DATABASE_URL (make db-up && make migrate first)
	uv run uvicorn search_api.factory:create_app_from_env --factory --no-access-log --reload --port 8000

migrate: ## Apply pending SQL migrations to SEARCH_API_DATABASE_URL
	uv run python -m search_api.db.migrations

db-up: ## Start only the local Postgres (pgvector + pg_trgm) and wait until healthy
	docker compose up -d --wait db

db-down: ## Stop the local stack (data kept in the pgdata volume; add -v manually to wipe)
	docker compose down

db-psql: ## psql shell into the local database
	docker compose exec db psql -U search -d search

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

test-db: ## Repository + SQL tests against a throwaway pgvector Postgres (port $(TEST_DB_PORT))
	SEARCH_API_TEST_DB_PORT=$(TEST_DB_PORT) docker compose --profile testdb up -d --wait testdb
	SEARCH_API_GROQ_API_KEY= SEARCH_API_USE_FAKE_EMBEDDINGS=true SEARCH_API_TEST_DATABASE_URL=$(TEST_DATABASE_URL) uv run pytest tests/db -q; \
		status=$$?; docker compose --profile testdb rm -sfv testdb >/dev/null; exit $$status

test-integration: ## Real embeddings and Postgres, plus two Groq uploads if keyed
	SEARCH_API_TEST_DB_PORT=$(TEST_DB_PORT) docker compose --profile testdb up -d --wait testdb
	SEARCH_API_USE_FAKE_EMBEDDINGS=false SEARCH_API_TEST_DATABASE_URL=$(TEST_DATABASE_URL) uv run pytest tests/integration -q -m integration; \
		status=$$?; docker compose --profile testdb rm -sfv testdb >/dev/null; exit $$status

benchmark-imports: ## Compare file formats, sync and queued indexing, BGE Small and MiniLM
	@bash scripts/scale.sh imports

benchmark: ## Time warm search at 18, 1,018 and 20,018 documents on disposable PostgreSQL
	@bash scripts/scale.sh

eval: ## Search quality on a fresh throwaway Postgres → docs/evals/<date>-search.{md,json} (EVAL_LABEL="…", EVAL_DATASET=<json>)
	docker compose --profile eval rm -sfv evaldb >/dev/null
	SEARCH_API_EVAL_DB_PORT=$(EVAL_DB_PORT) docker compose --profile eval up -d --wait evaldb
	SEARCH_API_USE_FAKE_EMBEDDINGS=false uv run python -m evals $(if $(filter 1,$(EVAL_KEYWORD_ONLY)),--keyword-only) $(if $(filter 1,$(EVAL_WITH_TAGS)),--with-tags) --database-url $(EVAL_DATABASE_URL) --dataset "$(EVAL_DATASET)" --label "$(EVAL_LABEL)" --out-dir "$(EVAL_OUT_DIR)"; \
		status=$$?; docker compose --profile eval rm -sfv evaldb >/dev/null; exit $$status

eval-embeddings: ## Opt in: compare embedding models on fresh eval databases → docs/evals/<date>-embeddings.{md,json} (EMBED_MODELS=a,b; models cached in ~/.cache/fastembed)
	docker compose --profile eval rm -sfv evaldb >/dev/null
	SEARCH_API_EVAL_DB_PORT=$(EVAL_DB_PORT) docker compose --profile eval up -d --wait evaldb
	uv run python -m evals.embeddings --admin-url $(EVAL_DATABASE_URL) --out-dir "$(EVAL_OUT_DIR)" $(if $(EMBED_MODELS),--models "$(EMBED_MODELS)"); \
		status=$$?; docker compose --profile eval rm -sfv evaldb >/dev/null; exit $$status

eval-scorers: ## Score extractive output or replay EVAL_REPORT=<saved JSON> locally
	@uv run --locked python -m evals.benchmark $(if $(filter 1,$(EVAL_GROQ)),--groq) $${EVAL_REPORT:+--report "$$EVAL_REPORT"}

eval-holdout: ## Run 96 Groq calls across two models and two prompts on fixed fictional inputs
	@uv run --locked python -m evals.holdout

eval-judge: ## Opt in to Opus judging of fictional cases (EVAL_DATASET=<reviewed json>, EVAL_GROQ=1 for Groq summaries)
	docker compose --profile eval rm -sfv evaldb >/dev/null
	SEARCH_API_EVAL_DB_PORT=$(EVAL_DB_PORT) docker compose --profile eval up -d --wait evaldb
	SEARCH_API_USE_FAKE_EMBEDDINGS=false uv run python -m evals.judge $(if $(filter 1,$(EVAL_GROQ)),--groq) --dataset "$(EVAL_DATASET)" --port $(EVAL_DB_PORT) --label "$${EVAL_LABEL:-current}" --out-dir "$${EVAL_OUT_DIR:-build/judge}"; \
		status=$$?; docker compose --profile eval rm -sfv evaldb >/dev/null; exit $$status

deploy: ## Release a clean HEAD to Vercel, migrate and seed Neon, run live tests
	@bash scripts/deploy.sh

record-demos: ## Record verified MP4 walkthroughs with Playwright and FFmpeg on the isolated stack
	command -v ffmpeg >/dev/null
	bash scripts/demo-local.sh record-local
	bash scripts/demo-local.sh record

test-readme: ## Check Markdown links, diagrams and the offline playlist in Chromium
	uv run --locked pytest tests/unit/test_doc_links.py tests/unit/test_demo_links.py -q
	npm install --prefix build/readme --no-save --ignore-scripts --no-audit --no-fund mermaid@11.17.2
	uv run --no-project --with playwright==1.66.0 python -m playwright install chromium --only-shell
	uv run --no-project --with playwright==1.66.0 python scripts/check_readme.py

test-playground: ## Run Chromium against a fresh disposable stack
	bash scripts/demo-local.sh browser

test-e2e-local: ## Walk the assignment including creates on a temporary Docker stack
	bash scripts/demo-local.sh

test-e2e: ## Verify the assignment and rejection paths on the reviewer deployment
	env -u DEMO_LOCAL_PORT -u DEMO_LOCAL_KEY uv run --locked pytest tests/e2e -q -m live --tb=short --log-disable=httpx

test-live: ## Smoke-test the configured production URL with SEARCH_API_LIVE_KEY
	uv run --locked pytest tests/live -q -m live --tb=short --log-disable=httpx

docker-test: ## Green gate (check + unit tests) inside a clean container
	docker compose --profile test run --rm --build test

next-task: ## Show the next unblocked task in .tasks/
	@bash .agents/scripts/next-task.sh || test $$? -eq 1  # No next task is a valid result.

run-tasks: ## Run all pending tasks, fresh CLI context each (CLI=claude|codex)
	@bash .agents/scripts/run-tasks.sh
