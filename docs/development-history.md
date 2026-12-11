# Development history

Newest first. One section per completed task or PRD: what now works and how to verify it.

## 2026-12-11 — TASK-001 tracer: `POST /clients` persists to Postgres

`make up` builds and starts `db` + `api` (runtime image; migrates on start). `POST /clients`
returns `201`, a UUIDv4 `id`, the submitted fields, `created_at` and `Location: /clients/{id}`;
the row lands in `clients`. Invalid body → `422` problem+json with `errors[]`; database down →
`503` problem+json. New: `Settings`, composition root, async psycopg pool, SQL migration runner
(`make migrate`, `0001_init` enables `vector`/`pg_trgm`/`unaccent`), in-memory + Postgres client
repositories held to one contract suite, `make test-db` (throwaway Postgres on 55433), CI `db` job.
Verify: `make up && curl -i --json '{"first_name":"John","last_name":"Doe","email":"john.doe@neviswealth.com"}' localhost:8000/clients`,
then `make db-psql` → `select * from clients;`. Gates: `make check && make test && make test-db && make docker-test`.

## 2026-12-11 — Plan for the Nevis search API

Brief, scope (R1–R13), decision log (D-001…D-024), embedding and search-engine spikes, architecture
sketch, PRDs 001–004, tasks TASK-001…020, golden seed/eval dataset, local Postgres (`make db-up`).
Verify: `make next-task` shows TASK-001; `make db-up` starts Postgres with `vector`, `pg_trgm`,
`unaccent` available.

## 2026-12-10 — Scaffold

Agentic layer (AGENTS.md, `.agents/` skills, docs and scripts, `.claude/` symlinks and Stop hook)
and an empty Python 3.12 skeleton with a green gate (`make check && make test`, `make docker-test`,
CI).
