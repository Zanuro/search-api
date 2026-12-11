# Broad regression check for PRD 001 (core API and storage)

## Parent PRD
../.prds/001-core-api-and-storage.md

## Status
- [ ] Todo
- [ ] In Progress
- [ ] Done

## What to build
Final regression gate for PRD 001. No new code. Run the full gate plus runtime and storage verification for every behaviour the PRD touched, end to end through `docker compose up`.

## Acceptance criteria
- [ ] `make check`, `make test`, `make test-db`, `make docker-test` pass clean (zero new ruff/ty warnings vs the PRD's base commit)
- [ ] Runtime verification (compose + curl), each read as a developer:
  - [ ] create client → 201; duplicate email (other case) → 409; invalid body → 422 with field errors
  - [ ] create document → 201; unknown client → 404; list newest first
  - [ ] `/health` ok; database stopped → 503 problem+json, no stack trace
  - [ ] `make seed` twice → 8 clients, 18 documents
- [ ] Storage: rows in `clients`/`documents` hold the submitted values; `schema_migrations` lists every migration
- [ ] Walk `.agents/docs/review.md` against `git diff <base>..HEAD`; no Blocking items, or deferrals listed in the closing commit
- [ ] `Verified:` block consolidates gate + scenario evidence; skipped layers use accepted skip reasons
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
- [x] TASK-001
- [x] TASK-002
- [ ] TASK-003
- [ ] TASK-004

## User stories addressed
- User stories #13, #16, #21 (consolidated regression gate)
