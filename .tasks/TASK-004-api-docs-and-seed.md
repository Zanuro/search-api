# API documentation, seed data and README setup

## Parent PRD
../.prds/001-core-api-and-storage.md

## Status
- [ ] Todo
- [ ] In Progress
- [ ] Done

## What to build
Make the API self-explanatory (PRD 001 stories 14–15): OpenAPI title/description/version, tags, request/response examples taken from the golden dataset, error responses declared per endpoint; `docs/api.md` (Markdown reference: endpoints, fields, status codes, error shape, curl examples); `make seed` that loads `evals/datasets/search_golden.json` through the public API (idempotent: existing emails are skipped via the 409 path) and prints fixture key → id; README Quick start (compose, seed, Swagger URL).

## Acceptance criteria
- [ ] `/docs` shows every endpoint with examples and declared error responses; `/openapi.json` validates as OpenAPI 3.1
- [ ] `docs/api.md` covers every endpoint, field, status code and the problem+json shape, with curl examples that work against `make up`
- [ ] `make seed` on a fresh stack creates 8 clients and 18 documents; running it twice creates no duplicates
- [ ] README Quick start lets a new person go from clone to a seeded running API in ≤ 3 commands (verified from a clean clone)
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
- [x] TASK-003

## User stories addressed
- User stories #14, #15
