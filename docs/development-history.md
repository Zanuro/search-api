# Development history

Newest first. One section per completed task or PRD: what now works and how to verify it.

## 2026-12-11 — Plan for the Nevis search API

Brief, scope (R1–R13), decision log (D-001…D-024), embedding and search-engine spikes, architecture
sketch, PRDs 001–004, tasks TASK-001…020, golden seed/eval dataset, local Postgres (`make db-up`).
Verify: `make next-task` shows TASK-001; `make db-up` starts Postgres with `vector`, `pg_trgm`,
`unaccent` available.

## 2026-12-10 — Scaffold

Agentic layer (AGENTS.md, `.agents/` skills, docs and scripts, `.claude/` symlinks and Stop hook)
and an empty Python 3.12 skeleton with a green gate (`make check && make test`, `make docker-test`,
CI).
