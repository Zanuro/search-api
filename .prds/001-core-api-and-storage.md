# PRD 001 — Core API and storage (clients, documents, docker-compose)

Status: completed 2026-12-12 · Owner decisions: see `docs/decision-log.md` (D-001, D-002, D-012, D-013, D-015,
D-020, D-022) · Requirements: `docs/SCOPE.md` R1, R2, R6–R10

## Problem Statement

Advisors (and the reviewers evaluating this assignment) need a running service where clients and
their documents can be created and read back through a clean REST API, reproducibly on any
machine with one command, before any search can exist.

## Solution

A FastAPI service backed by Postgres (pgvector image, so later PRDs need no infra change) that
implements `POST /clients` and `POST /clients/{id}/documents` exactly as the brief specifies, plus
the read endpoints needed to verify writes, consistent `application/problem+json` errors, an
OpenAPI/Swagger UI, seed data, and a `docker compose up` that works offline with no keys.

## User Stories

1. As an advisor, I want to create a client with first name, last name and email, so that I can
   start keeping their records.
2. As an advisor, I want to add an optional description and social links to a client, so that I
   can capture context about them.
3. As an advisor, I want the created client returned with its id, so that I can attach documents
   to it.
4. As an advisor, I want an invalid email or a missing required field rejected with a clear
   message naming the field, so that I can fix my input.
5. As an advisor, I want creating a second client with an email that already exists (any letter
   case) rejected, so that I don't create duplicates.
6. As an advisor, I want to fetch a client by id, so that I can see their details.
7. As an advisor, I want a clear "not found" when a client id doesn't exist or is malformed, so
   that I know the id is wrong.
8. As an advisor, I want to add a document (title + content) to a client, so that it is stored
   with them.
9. As an advisor, I want the created document returned with its id, client id and creation time,
   so that I can reference it.
10. As an advisor, I want adding a document to an unknown client rejected with "not found", so
    that documents never become orphans.
11. As an advisor, I want empty titles or contents rejected, so that useless documents are not
    stored.
12. As an advisor, I want to fetch a document by id and list a client's documents (newest first),
    so that I can review what is on file.
13. As a reviewer, I want `docker compose up` to start the API and database with no API keys, so
    that I can evaluate the work quickly.
14. As a reviewer, I want interactive API docs at `/docs` and a Markdown API reference, so that I
    can try every endpoint.
15. As a reviewer, I want a `make seed` that loads realistic demo clients and documents, so that I
    can try searches immediately.
16. As a reviewer, I want every error in one consistent JSON shape with the right HTTP status, so
    that the API is predictable.
17. As an operator, I want a `/health` endpoint that reports database connectivity, so that
    deploys and compose can check readiness.
18. As an operator, I want the API to answer 503 (not a stack trace) when the database is
    unreachable, so that failures are safe and visible.
19. As a developer, I want schema changes as ordered SQL migration files applied automatically, so
    that every environment has the same schema.
20. As a developer, I want hermetic unit tests (in-memory repositories) and a database test lane
    against real Postgres, so that I can iterate fast and still trust the SQL.
21. As a developer, I want CI to run the same gate plus the database lane, so that `main` stays
    green.

## Technical Context

- Scaffold exists: Python 3.12 package `search_api`, uv/ruff/ty/pytest, `make check|test|docker-test`,
  CI workflow, Dockerfile (test image), `compose.yaml` with a `db` service
  (`pgvector/pgvector:pg17`). Agent rules in `AGENTS.md`.
- Brief contract (verbatim): `docs/assignment/openapi-original.yaml`. Field names and required
  fields must match it; extensions are allowed.
- Seed/golden data: `evals/datasets/search_golden.json` (clients + documents with stable `key`s).
- Settings prefix `SEARCH_API_` (pydantic-settings); `SEARCH_API_DATABASE_URL`,
  `SEARCH_API_USE_FAKES`.

## Implementation Contract

- `POST /clients` → `201` with `Location: /clients/{id}` and the Client body
  (`id, first_name, last_name, email, description, social_links`, plus `created_at`).
  Required: `first_name`, `last_name` (non-blank after trim, ≤ 100 chars), `email` (valid,
  ≤ 254). `description` ≤ 2,000 chars, `social_links` ≤ 10 http(s) URLs. Unknown fields ignored.
- Email uniqueness is case-insensitive; duplicate → `409`. Email is returned as submitted.
- `POST /clients/{id}/documents` → `201`, `Location: /documents/{id}`, Document body
  (`id, client_id, title, content, created_at`). `title` non-blank ≤ 300; `content` non-blank ≤
  100,000 chars. Unknown/malformed client id → `404`.
- `GET /clients/{id}`, `GET /documents/{id}` → `200` or `404`; `GET /clients/{id}/documents` →
  `200` array newest first, `404` for unknown client.
- Errors: `application/problem+json` with `type, title, status, detail` and for 422 an
  `errors[]` list of `{field, message}`. Never a stack trace; unexpected errors → `500` problem
  with a generic detail, logged server-side.
- DB unreachable → `503` problem; `/health` → `200 {"status":"ok","database":"ok"}` or `503`.
- ids are UUIDv4 strings; `created_at` UTC ISO-8601 with offset.
- `docker compose up` works with no `.env` and no network beyond image pulls.
- Customer data (emails, document content) never logged at info level.

## Implementation Decisions

- Modules (see `docs/architecture.md`): `config`, `factory` (composition root), `domain` (Pydantic
  request/response models, domain errors), `clients` and `documents` (service + repository port +
  postgres and in-memory adapters), `db` (async pool, migration runner), `web` (app factory,
  routers, problem+json handlers).
- Services raise domain errors (`ClientNotFound`, `DuplicateEmail`, `DatabaseUnavailable`); the web
  layer maps them to HTTP. Routers hold no business logic.
- Migrations: `migrations/NNNN_name.sql`, applied in order by a runner that records versions in
  `schema_migrations`; `make migrate`; the compose `api` service migrates on start. The first
  migration enables `vector`, `pg_trgm` and `unaccent` so later PRDs need no extension changes.
- Compose: `db` (healthcheck) + `api` (built from a runtime stage of the Dockerfile, port 8000,
  depends on healthy db). `make up` / `make down` / `make serve` (local uvicorn with reload).
- Seed: `make seed` posts the golden dataset through the public API (so seeding also exercises the
  API) and prints the created ids by fixture key.

## Architecture Decision Notes

### Python + FastAPI service
Status: ready
Archive action: create ADR if shipped

Decision:
FastAPI on Python 3.12 with Pydantic v2 models for all request/response bodies (D-001).

Context:
Brief allows Python; OpenAPI/Swagger docs and typed validation are deliverables.

Alternatives considered:
- Flask: no built-in validation/OpenAPI. Django REST: heavy for 3 resources.

Consequences:
- Positive: docs for free, consistent 422s, async DB access.
- Negative: FastAPI's default error shape must be overridden for problem+json.
- Risks: none notable.

Confirmation:
`/openapi.json` lists every endpoint with typed schemas; `/docs` renders.

Missing info:
None

### Postgres as the single store (with pgvector / pg_trgm enabled from day one)
Status: ready
Archive action: create ADR if shipped

Decision:
Postgres 17 (`pgvector/pgvector:pg17` locally, Neon when deployed) is the only datastore (D-002,
re-checked in D-024).

Context:
Search (PRD 002) needs FTS, trigram and vectors; one service keeps compose light and deploy cheap.

Alternatives considered:
- Elasticsearch/OpenSearch: better relevance tooling, but second system, heavy compose, paid deploy
  (see `docs/spikes/2026-12-11-search-engine-options.md`).
- SQLite: no pgvector, weak concurrency.

Consequences:
- Positive: FK + unique constraints guarantee R2/R6 semantics; one migration path.
- Negative: no BM25 out of the box.
- Risks: Neon cold start after idle → `/health` warm-up in deploy docs.

Confirmation:
First migration enables the three extensions; db lane runs against the same image.

Missing info:
None

### psycopg 3 + plain SQL migrations, no ORM
Status: ready
Archive action: create ADR if shipped

Decision:
Async psycopg 3 with a connection pool; SQL migration files with a tiny runner (D-013).

Context:
Search SQL is the core of the product; an ORM adds little for 3 tables.

Alternatives considered:
- SQLAlchemy + Alembic: more machinery; SQLModel: couples API and DB models.

Consequences:
- Positive: readable SQL, few deps.
- Negative: hand-written row mapping.
- Risks: SQL injection → only parameterised queries (review rubric).

Confirmation:
No ORM dependency in `pyproject.toml`; every query parameterised (grep for f-strings in SQL).

Missing info:
None

### problem+json error contract
Status: ready
Archive action: create ADR if shipped

Decision:
RFC 9457 problem+json for every error; 404/409/422/503/500 semantics as in the Implementation
Contract (D-012).

Context:
"Proper HTTP codes" is an explicit requirement.

Alternatives considered:
- FastAPI default `{detail}`: inconsistent shapes.

Consequences:
- Positive: one shape to document and test.
- Negative: custom exception handlers.
- Risks: leaking internals → generic 500 detail, tested.

Confirmation:
Unit tests assert content type and body for each status.

Missing info:
None

### Test lanes: hermetic unit + database lane
Status: ready
Archive action: create ADR if shipped

Decision:
`make test` runs with in-memory repositories (no Docker); `make test-db` runs repository tests
against a throwaway pgvector Postgres; CI runs both (D-015).

Context:
Fast TDD loop, but SQL can only be trusted against real Postgres.

Alternatives considered:
- testcontainers: extra dependency. SQLite stand-in: different dialect.

Consequences:
- Positive: fast unit loop; real SQL coverage.
- Negative: two fixtures for repositories (in-memory and postgres) must agree → shared contract
  tests run against both.
- Risks: drift between fakes and SQL → contract test suite parametrised over both adapters.

Confirmation:
CI has a `db` job with a Postgres service; repository contract tests run in both lanes.

Missing info:
None

## Testing Decisions

- Test behaviour through the HTTP API (FastAPI test client / httpx ASGI transport) with in-memory
  repositories in the unit lane: status codes, Location header, body shape, error bodies.
- Repository contract tests (create/get/list, unique email, FK) parametrised over the in-memory
  and Postgres adapters; Postgres variant in `make test-db`.
- Migration runner: idempotent re-run, order, recorded versions (db lane).
- Edge cases: blank/whitespace names, invalid email, overlong fields, non-UUID ids, duplicate
  email with different case, unknown client on document create, DB down → 503.
- Prior art: none yet; this PRD establishes the conventions.
- The implementation must satisfy `.agents/docs/review.md` (standing criterion on every task).

## Task Planning Notes

1. Tracer bullet: `POST /clients` → Postgres → `201`, with compose (db + api), migrations,
   settings, pool, factory, unit + db lanes and CI db job. Thickest slice; keep validation minimal.
2. Client validation and errors: problem+json handlers, 422 field errors, 409 duplicate,
   `GET /clients/{id}` + 404, `/health` + 503.
3. Documents: `POST /clients/{id}/documents`, `GET /documents/{id}`, `GET /clients/{id}/documents`.
4. Docs + seed: OpenAPI metadata and examples, `docs/api.md`, `make seed`, README setup section.
5. Broad regression check.
Runtime verification for each: `docker compose up` + curl the endpoint, read the JSON; storage:
`psql` the row.

## Out of Scope

Search (PRD 002), summaries (PRD 003), auth and deploy (PRD 004), update/delete endpoints, file
uploads, pagination.

## Further Notes

Keep the compose `api` image ready for PRD 002's embedding model (a runtime stage that can bake the
model later).
