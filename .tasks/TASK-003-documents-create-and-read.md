# Documents: POST /clients/{id}/documents, GET /documents/{id}, GET /clients/{id}/documents

## Parent PRD
../.prds/001-core-api-and-storage.md

## Status
- [ ] Todo
- [ ] In Progress
- [x] Done

## What to build
PRD 001 § Implementation Contract for documents: create a document for an existing client (`title` non-blank ≤ 300, `content` non-blank ≤ 100,000) → `201` with `id, client_id, title, content, created_at` (UTC, ISO-8601) and `Location: /documents/{id}`; unknown client → `404`; read a document; list a client's documents newest first. New migration creates `documents` with an FK to `clients` (on delete cascade).

## Acceptance criteria
- [x] Creating a document for the seeded John Doe returns `201` with all brief fields and a UTC `created_at`
- [x] Unknown or malformed client id → `404` problem+json; blank title/content or overlong content → `422`
- [x] `GET /documents/{id}` → `200`/`404`; `GET /clients/{id}/documents` → newest first, `404` for unknown client
- [x] Repository contract tests (in-memory + Postgres) cover create/get/list and the FK
- [x] Runtime check via compose + curl and `psql` row check recorded
- [x] Follow ready architecture decision note `problem+json error contract` in the parent PRD (decision, rationale and confirmation evidence)
- [x] Follow ready architecture decision note `Postgres as the single store (with pgvector / pg_trgm enabled from day one)` in the parent PRD (decision, rationale and confirmation evidence)
- [x] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md` per the bounded boy-scout rule (`AGENTS.md` § Code Standards)
- [x] Error handling for this slice is complete: every failure path it introduces (bad input, vendor/runtime error, I/O or database error, malformed model output) is caught with a specific exception type, returned as an `application/problem+json` error with the right status (or a labelled startup message), logged without client PII, and covered by a failing-first test — no bare `except`, no swallowed errors, no stack traces in responses
- [x] Docs updated: README **Progress** row for this task (what now works + how to try it); any decision made or refined is added to `docs/decision-log.md` (new D-NNN entry, never edit history) and summarised in README **Key design decisions**; `docs/development-history.md` entry
- [x] `make check && make test` green locally **and** `make docker-test` green; `make test-db` green when SQL or migrations were touched
- [x] Diff conforms to `.agents/docs/review.md` (the PR review rubric)

## Testing approach
- Write tests before implementation (red-green-refactor), one acceptance criterion at a time (`/tdd`).
- Tests should fail for the business intent in the acceptance criteria, not for incidental implementation shape.
- Use deterministic tools for deterministic checks: tests, typecheck, running the entry point (`make up` + curl), and inspecting persisted rows (`psql`).
- Shape modules first with `/python-design-patterns`; follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- [x] TASK-002

## User stories addressed
- User stories #8, #9, #10, #11, #12
