# Submission package + broad regression check for PRD 004

## Parent PRD
../.prds/004-deploy-and-submission.md

## Status
- [ ] Todo
- [ ] In Progress
- [ ] Done

## What to build
Final gate and hand-off. README final pass (Quick start, API, Examples with real responses captured from the live API, Design decisions & trade-offs linking `docs/decision-log.md`, Testing lanes, Deploy & credentials-request note), `docs/api.md` refreshed from `/openapi.json`, `docs/SCOPE.md` checklist ticked with evidence links, credentials hand-off template kept outside git, final full gate.

## Acceptance criteria
- [ ] Every `docs/SCOPE.md` requirement R1–R13 ticked with a link to its evidence (test, report or doc)
- [ ] README examples reproduced against the live API match the README text
- [ ] `make check`, `make test`, `make test-db`, `make docker-test`, `make test-integration` (or labelled skip), `make eval`, `make test-live` pass
- [ ] Fresh clone → `docker compose up` → `make seed` → brief examples work, with no keys (verified)
- [ ] Walk `.agents/docs/review.md` against the full diff since the scaffold; no Blocking items
- [ ] Credentials hand-off prepared outside git; API key rotated before sending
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
- [ ] TASK-019

## User stories addressed
- User stories #7, #8, #13 (consolidated regression + submission)
