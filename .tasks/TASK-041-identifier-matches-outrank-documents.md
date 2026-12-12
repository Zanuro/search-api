# A document never outranks a client identifier match

## Parent PRD
../.prds/006-audit-fixes.md

## Status
- [x] Todo
- [ ] In Progress
- [ ] Done

## What to build
Audit finding N1. Document scores are relative to the best document for the query (`search/ranker.py:66-72`) and reach 1.0 when keyword and semantic channels agree, while a client substring match scores 0.8. A document titled "NevisWealth onboarding memo" would therefore list above the john.doe client for `q=NevisWealth`, which breaks the brief's first example. The seed data does not trigger it, so no test catches it. Make client identifier matches (exact and substring tiers) rank above documents in mixed search, or move documents onto absolute scores; pick the simpler rule and record it.

## Acceptance criteria
- [ ] A test with a document about NevisWealth (keyword + semantic agreement) still lists the john.doe client first for `q=NevisWealth`, at unit and DB level
- [ ] `address proof` still returns the utility bill first among documents; `make eval` before/after committed under `docs/evals/`, no metric drops
- [ ] `docs/api.md` explains how client and document scores compare in one short paragraph
- [ ] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md`
- [ ] Every failure path the slice touches has a specific exception, a problem+json response or labelled startup message, and a failing-first test
- [ ] Docs updated: `docs/development-history.md` entry; a D-NNN entry for each choice between alternatives (supersede, never edit); README and `docs/api.md`/`docs/architecture.md` where behaviour or layout changed
- [ ] `make check && make test` green locally **and** `make docker-test` green; `make test-db` green when SQL or migrations were touched
- [ ] Diff conforms to `.agents/docs/review.md`

## Testing approach
- Red → green → refactor (`/tdd`), one acceptance criterion at a time. Tests fail for the business intent, not for a mock shape.
- Follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- [ ] TASK-040

## User stories addressed
- User stories #1, 2
