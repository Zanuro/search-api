# Search eval harness: make eval with recall@5, MRR, client top-1

## Parent PRD
../.prds/002-hybrid-search.md

## Status
- [ ] Todo
- [ ] In Progress
- [ ] Done

## What to build
PRD 002 story 20: `make eval` resets a throwaway database, seeds `evals/datasets/search_golden.json`, runs every query through the search service (real adapters) and writes `docs/evals/<date>-search.md` + `.json` with per-query rank of expected items, document recall@5, MRR, client top-1 accuracy, and pass/fail per expectation type (`expect_top`, `expect_any_top3/5`, `expect_top3_include`, `expect_empty`). Commit the baseline report (lexical only) before tuning.

## Acceptance criteria
- [ ] `make eval` runs end to end on a clean checkout with Docker and writes both report files
- [ ] Metric functions are pure and unit-tested (recall@k, MRR, expectation checks incl. `expect_empty`)
- [ ] Baseline report committed; it shows which golden queries fail today (expected: concept and paraphrase queries)
- [ ] `docs/SCOPE.md` quality targets referenced in the report header
- [ ] Follow ready architecture decision note `Hybrid retrieval with RRF fusion` in the parent PRD (decision, rationale and confirmation evidence)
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
- [x] TASK-008

## User stories addressed
- User stories #20, #21
