# Fill concept-map gaps found by the search lab, checked on held-out queries

## Parent PRD
../.prds/006-audit-fixes.md

## Status
- [ ] Todo
- [ ] In Progress
- [x] Done

## What to build
Search-lab experiment E3. Queries such as `ID`, `identification`, `evidence of address`, `lease`, US spelling `driving license`, `PEP`, `IPO documents`, `stock options` and `wealth source` return nothing or only a client, and filler words (`docs`, `documents`) are treated as required words, so `proof of identity docs` returns nothing. E3 added these purposes and the filler list (map version `2026-12-12.2`): adversarial set 25→33/40, recall@5 0.545→0.909, golden unchanged. Because E3 was tuned on the lab's own queries, write a fresh held-out query set first (fictional, committed), measure before, then apply the map changes. Words that already name evidence (`id card`, `lease agreement`) still never expand.

## Acceptance criteria
- [x] A new held-out set (at least 12 queries not used for tuning) is committed and its before/after numbers are in the eval report under `docs/evals/`; golden eval does not drop
- [x] Each new purpose and the filler list are covered by unit tests on the pure concept-map module
- [x] D-NNN entry records the additions and the held-out evidence
- [x] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md`
- [x] Every failure path the slice touches has a specific exception, a problem+json response or labelled startup message, and a failing-first test
- [x] Docs updated: `docs/development-history.md` entry; a D-NNN entry for each choice between alternatives (supersede, never edit); README and `docs/api.md`/`docs/architecture.md` where behaviour or layout changed
- [x] `make check && make test` green locally **and** `make docker-test` green; `make test-db` green when SQL or migrations were touched
- [x] Diff conforms to `.agents/docs/review.md`

## Testing approach
- Red → green → refactor (`/tdd`), one acceptance criterion at a time. Tests fail for the business intent, not for a mock shape.
- Follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- [x] TASK-045

## User stories addressed
- User stories #2
