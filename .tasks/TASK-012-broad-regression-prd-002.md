# Broad regression check for PRD 002 (hybrid search) + README examples

## Parent PRD
../.prds/002-hybrid-search.md

## Status
- [ ] Todo
- [ ] In Progress
- [ ] Done

## What to build
Final regression gate for PRD 002. No new production code. Full gate, eval, and runtime verification of every search scenario through `docker compose up`; capture real request/response examples into the README (both brief examples, typo, accent, paraphrase, mixed, filter, no-match, 422).

## Acceptance criteria
- [ ] `make check`, `make test`, `make test-db`, `make test-integration`, `make docker-test` pass
- [ ] `make eval` meets targets; final report committed and linked from README
- [ ] Runtime verification (compose + curl) for each scenario above, read as a developer
- [ ] README **Examples** section shows each request and a trimmed real response
- [ ] Walk `.agents/docs/review.md` against `git diff <base>..HEAD`; no Blocking items
- [ ] `Verified:` block consolidates evidence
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
- [ ] TASK-006
- [ ] TASK-007
- [ ] TASK-008
- [ ] TASK-009
- [ ] TASK-010
- [ ] TASK-011

## User stories addressed
- User stories #19, #21 (consolidated regression gate)
