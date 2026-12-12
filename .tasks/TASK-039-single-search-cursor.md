# Use one cursor model for every search

## Parent PRD
../.prds/006-audit-fixes.md

## Status
- [x] Todo
- [x] In Progress
- [x] Done

## What to build
PRD 006 item 4. `search/service.py:42-61` uses a keyset cursor for `type=client` (`ClientPosition`, the row-comparison with a sentinel start key in `search/postgres.py`, `after` plumbing in both adapters) and a window cursor for mixed and document search. Use the window cursor for all searches and delete the keyset path. Document listing (`GET /clients/{client_id}/documents`) keeps its keyset cursor. State the single rule in `docs/api.md`.

## Acceptance criteria
- [x] `type=client`, `type=document` and mixed search page with the same cursor rules; a cursor from one query, type or client is still rejected with 422
- [x] `ClientPosition` and the client keyset SQL are gone; the client candidate query has no cursor parameters
- [x] Paging e2e/unit tests cover client-only paging across two pages with no duplicates or gaps
- [x] A D-NNN entry supersedes the earlier search-cursor decision
- [x] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md`
- [x] Every failure path the slice touches has a specific exception, a problem+json response or labelled startup message, and a failing-first test
- [x] Docs updated: `docs/development-history.md` entry; a D-NNN entry for each choice between alternatives (supersede, never edit); README and `docs/api.md`/`docs/architecture.md` where behaviour or layout changed
- [x] `make check && make test` green locally **and** `make docker-test` green; `make test-db` green when SQL or migrations were touched
- [x] Diff conforms to `.agents/docs/review.md`

## Testing approach
- Red → green → refactor (`/tdd`), one acceptance criterion at a time. Tests fail for the business intent, not for a mock shape.
- Follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- [x] TASK-038

## User stories addressed
- User stories #5
