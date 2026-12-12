# Match client substrings at word starts only

## Parent PRD
../.prds/006-audit-fixes.md

## Status
- [x] Todo
- [ ] In Progress
- [ ] Done

## What to build
PRD 006 item 1, refining D-006. The substring tier (`search/postgres.py` `LIKE '%term%'` over `search_identity`, scored `SUBSTRING_SCORE = 0.8` in `ranker.py`) matches a fragment anywhere: `q=a` returns every client and `q=ann` ranks Joanna and Hannah at 0.8 above description matches. Match a term only at the start of a word of the name or email parts (e.g. `NevisWealth` is the start of the email domain word `neviswealth`), keeping it index-served. Fragments inside a word may still surface through the fuzzy tier. Use the search-lab findings in `docs/evals/` or the PR notes if available.

## Acceptance criteria
- [ ] `q=ann` → Ann/Annabel ranked above Joanna/Hannah; Joanna/Hannah are no longer in the substring tier
- [ ] `q=a` no longer returns every client at 0.8
- [ ] `NevisWealth`, `neviswealth.com`, `john`, `doe`, `john doe`, partial first names and email local parts still match (DB tests)
- [ ] `make eval` run before and after; the report is committed under `docs/evals/` with the comparison; recall and MRR do not drop
- [ ] `make test-db` green; EXPLAIN shows the query still uses an index
- [ ] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md`
- [ ] Every failure path the slice touches has a specific exception, a problem+json response or labelled startup message, and a failing-first test
- [ ] Docs updated: `docs/development-history.md` entry; a D-NNN entry for each choice between alternatives (supersede, never edit); README and `docs/api.md`/`docs/architecture.md` where behaviour or layout changed
- [ ] `make check && make test` green locally **and** `make docker-test` green; `make test-db` green when SQL or migrations were touched
- [ ] Diff conforms to `.agents/docs/review.md`

## Testing approach
- Red → green → refactor (`/tdd`), one acceptance criterion at a time. Tests fail for the business intent, not for a mock shape.
- Follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- [ ] TASK-037

## User stories addressed
- User stories #1, 2
