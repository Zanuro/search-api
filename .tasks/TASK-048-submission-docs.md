# Submission docs: trade-offs, reviewer access, decision-log hygiene

## Parent PRD
../.prds/006-audit-fixes.md

## Status
- [x] Todo
- [x] In Progress
- [x] Done

## What to build
Pre-submission audit, docs findings. Do this last so the numbers are final. (1) README: a short **Design and trade-offs** section — Postgres vs Elasticsearch, hybrid search with the recall progression, summaries at ingest, API key + rate limit, array + cursor paging, limitations including that the golden set was also used for tuning — and a **Reviewer access** note (the key is sent privately; how to use it in the playground, Swagger and curl; the shared workspace, rate limits and the cold start). (2) Decision log: mark D-029 as superseded by D-045 and reconcile D-022 vs D-027 on email storage by a new entry; record acceptance for the entries still marked `proposed` without rewriting their text (e.g. one entry listing them as accepted on 2026-12-12). (3) `docs/evals/README.md` naming the current report for each eval (the latest search report is `*-search-pages.md`, not `*-search.md`). (4) Refresh `docs/requirements-review.md` numbers (tests, eval, latency) for the current main. (5) Fix the `docs/SCOPE.md:27` link (offline model → D-004/D-041). (6) Update `docs/walkthrough.md` where PRD 006 changed behaviour.

## Acceptance criteria
- [x] Every link in README, `docs/` and the walkthrough resolves (scripted check)
- [x] README states how reviewers get and use the key without containing any key
- [x] Decision-log history unchanged except appended entries
- [x] The walkthrough and requirements review match current behaviour and numbers
- [x] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md`
- [x] Every failure path the slice touches has a specific exception, a problem+json response or labelled startup message, and a failing-first test
- [x] Docs updated: `docs/development-history.md` entry; a D-NNN entry for each choice between alternatives (supersede, never edit); README and `docs/api.md`/`docs/architecture.md` where behaviour or layout changed
- [x] `make check && make test` green locally **and** `make docker-test` green; `make test-db` green when SQL or migrations were touched
- [x] Diff conforms to `.agents/docs/review.md`

## Testing approach
- Red → green → refactor (`/tdd`), one acceptance criterion at a time. Tests fail for the business intent, not for a mock shape.
- Follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- [x] TASK-049

## User stories addressed
- User stories #4, 5
