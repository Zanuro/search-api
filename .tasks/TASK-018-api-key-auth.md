# API-key authentication (X-API-Key), off when unconfigured

## Parent PRD
../.prds/004-deploy-and-submission.md

## Status
- [ ] Todo
- [ ] In Progress
- [ ] Done

## What to build
PRD 004 § Implementation Contract for auth: router-level dependency checking `X-API-Key` against `SEARCH_API_API_KEYS` with constant-time comparison; `/health` and docs stay open; `401` problem+json with `WWW-Authenticate: ApiKey`; OpenAPI security scheme so Swagger Authorize works; auth off when the setting is empty.

## Acceptance criteria
- [ ] With keys configured: no key or wrong key → `401` problem+json on `/clients`, `/documents`, `/search`; valid key → normal responses; `/health`, `/docs`, `/openapi.json` open
- [ ] With no keys configured: every endpoint works without a header (compose and tests unaffected)
- [ ] Swagger UI shows Authorize and calls succeed with the key (runtime check)
- [ ] Keys never logged (test)
- [ ] Follow ready architecture decision note `Static API key for reviewers` in the parent PRD (decision, rationale and confirmation evidence)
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
- [ ] TASK-005

## User stories addressed
- User stories #2, #3, #5, #6, #14
