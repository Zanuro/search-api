# Map only connection errors to 503; other database errors are 500

## Parent PRD
../.prds/006-audit-fixes.md

## Status
- [x] Todo
- [ ] In Progress
- [ ] Done

## What to build
PRD 006 item 2. Today `documents/postgres.py:45`, `search/postgres_documents.py:145,173` (and any other `except psycopg.Error` in the request path) raise `DatabaseUnavailable` for every psycopg error, so a SQL bug or data error answers `503 try again shortly`. Map only `psycopg.OperationalError` (and pool timeouts) to `DatabaseUnavailable` → 503 with `Retry-After`. Any other `psycopg.Error` propagates to the existing generic 500 problem handler, logged with the exception type and no PII.

## Acceptance criteria
- [ ] A connection failure on create, read or search still returns `503` problem+json (existing tests stay green)
- [ ] A non-connection database error (e.g. `psycopg.errors.DataError`, `ProgrammingError`) returns `500` problem+json with no stack trace or SQL in the body, and is logged with its type
- [ ] The mapping lives in one helper, not repeated per adapter
- [ ] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md`
- [ ] Every failure path the slice touches has a specific exception, a problem+json response or labelled startup message, and a failing-first test
- [ ] Docs updated: `docs/development-history.md` entry; a D-NNN entry for each choice between alternatives (supersede, never edit); README and `docs/api.md`/`docs/architecture.md` where behaviour or layout changed
- [ ] `make check && make test` green locally **and** `make docker-test` green; `make test-db` green when SQL or migrations were touched
- [ ] Diff conforms to `.agents/docs/review.md`

## Testing approach
- Red → green → refactor (`/tdd`), one acceptance criterion at a time. Tests fail for the business intent, not for a mock shape.
- Follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- None

## User stories addressed
- User stories #3
