# Tracer bullet: POST /clients persists to Postgres via docker-compose

## Parent PRD
../.prds/001-core-api-and-storage.md

## Status
- [ ] Todo
- [ ] In Progress
- [ ] Done

## What to build
Thinnest end-to-end path (PRD 001 § Task Planning Notes 1): `POST /clients` with `first_name`, `last_name`, `email` → stored in Postgres → `201` with the Client body and `Location` header. Establishes the package layout from `docs/architecture.md`, `Settings` (`SEARCH_API_` prefix), the composition root, async psycopg pool, the SQL migration runner (`make migrate`; first migration enables `vector`, `pg_trgm`, `unaccent` and creates `clients`), in-memory + Postgres client repositories, the compose `api` service (runtime image stage, migrates on start) next to the existing `db` service, `make up`/`make down`/`make serve`, the `make test-db` lane (throwaway pgvector Postgres) and a CI job running it with a Postgres service.

## Acceptance criteria
- [ ] `make up` then `curl -X POST localhost:8000/clients -d '{"first_name":"John","last_name":"Doe","email":"john.doe@neviswealth.com"}'` returns `201`, a UUID `id`, the submitted fields and `Location: /clients/{id}`
- [ ] The row exists in Postgres with the same values (`psql` check recorded in `Verified:`)
- [ ] API test (unit lane, in-memory repository) asserts status, Location and body shape
- [ ] Repository contract test runs against both in-memory and Postgres adapters (`make test` / `make test-db`)
- [ ] Migration runner applies files in order, records them in `schema_migrations`, and is idempotent (db lane test)
- [ ] CI runs `make check`, `make test` and `make test-db`; all green on the PR
- [ ] Follow ready architecture decision note `Python + FastAPI service` in the parent PRD (decision, rationale and confirmation evidence)
- [ ] Follow ready architecture decision note `Postgres as the single store (with pgvector / pg_trgm enabled from day one)` in the parent PRD (decision, rationale and confirmation evidence)
- [ ] Follow ready architecture decision note `psycopg 3 + plain SQL migrations, no ORM` in the parent PRD (decision, rationale and confirmation evidence)
- [ ] Follow ready architecture decision note `Test lanes: hermetic unit + database lane` in the parent PRD (decision, rationale and confirmation evidence)
- [ ] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md` per the bounded boy-scout rule (`AGENTS.md` § Code Standards)
- [ ] Error handling for this slice is complete: every failure path it introduces (bad input, vendor/runtime error, I/O or database error, malformed model output) is caught with a specific exception type, returned as an `application/problem+json` error with the right status (or a labelled startup message), logged without client PII, and covered by a failing-first test — no bare `except`, no swallowed errors, no stack traces in responses
- [ ] Docs updated: README **Progress** row for this task (what now works + how to try it); any decision made or refined is added to `docs/decision-log.md` (new D-NNN entry, never edit history) and summarised in README **Key design decisions**; `docs/development-history.md` entry
- [ ] `make check && make test` green locally **and** `make docker-test` green; `make test-db` green when SQL or migrations were touched
- [ ] Diff conforms to `.agents/docs/review.md` (the PR review rubric)

## Testing approach
- Write tests before implementation (red-green-refactor), one acceptance criterion at a time (`/tdd`).
- Tests should fail for the business intent in the acceptance criteria, not for incidental implementation shape.
- Use deterministic tools for deterministic checks: tests, typecheck, running the entry point (`make up` + curl), and inspecting persisted rows (`psql`).
- Shape modules first with `/python-design-patterns`; follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- None

## User stories addressed
- User stories #1, #3, #13, #19, #20, #21
