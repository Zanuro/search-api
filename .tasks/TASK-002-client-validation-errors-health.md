# Client validation, problem+json errors, GET /clients/{id}, /health

## Parent PRD
../.prds/001-core-api-and-storage.md

## Status
- [ ] Todo
- [ ] In Progress
- [x] Done

## What to build
PRD 001 § Implementation Contract for clients: field validation (trimmed non-blank names ≤ 100, valid email ≤ 254, description ≤ 2,000, ≤ 10 http(s) social links), case-insensitive unique email → `409`, `GET /clients/{id}` (`404` for unknown or malformed ids), one `application/problem+json` error shape for 404/409/422/500/503, `/health` reporting database status, `503` when the database is unreachable.

## Acceptance criteria
- [x] Missing/blank names, invalid email, overlong fields and bad social links → `422` problem+json with `errors[]` naming each field
- [x] Creating `JOHN.DOE@NevisWealth.com` after `john.doe@neviswealth.com` → `409` problem+json; email returned as submitted on success
- [x] `GET /clients/{id}` → `200` for an existing client, `404` problem+json for unknown or non-UUID ids
- [x] `/health` → `200 {"status":"ok","database":"ok"}`; with the database stopped → `503` problem+json (verified at runtime with `docker compose stop db`)
- [x] Unexpected exceptions → `500` problem+json with a generic detail and no stack trace (test with a failing Fake repository)
- [x] Follow ready architecture decision note `problem+json error contract` in the parent PRD (decision, rationale and confirmation evidence)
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
- [x] TASK-001

## User stories addressed
- User stories #2, #4, #5, #6, #7, #16, #17, #18
