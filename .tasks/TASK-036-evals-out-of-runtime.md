# Move the evaluation tooling out of the runtime package

## Parent PRD
../.prds/006-audit-fixes.md

## Status
- [x] Todo
- [ ] In Progress
- [ ] Done

## What to build
PRD 006 item 3. `src/search_api/evals/` (about 1.6k lines: golden runner, metrics, report, Opus judge, Groq holdout) ships in the runtime image (`Dockerfile:29` copies `src`). Move it to the top-level `evals/` folder (beside `evals/datasets/`) as its own package, importable by `make eval*` targets and tests, and outside `src/search_api`. The runtime image and the Vercel bundle must not contain it.

## Acceptance criteria
- [ ] `make eval`, `make eval-scorers`, `make eval-holdout` and `make eval-judge` keep working with the same commands (run `make eval` and `make eval-scorers` as proof)
- [ ] `src/search_api` contains no evaluation code; the built runtime image has no `evals` package (inspect the image)
- [ ] Eval unit tests still run in `make test`; `make check` type-checks the moved package
- [ ] README, `docs/architecture.md` and AGENTS.md repo-structure paths are updated
- [ ] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md`
- [ ] Every failure path the slice touches has a specific exception, a problem+json response or labelled startup message, and a failing-first test
- [ ] Docs updated: `docs/development-history.md` entry; a D-NNN entry for each choice between alternatives (supersede, never edit); README and `docs/api.md`/`docs/architecture.md` where behaviour or layout changed
- [ ] `make check && make test` green locally **and** `make docker-test` green; `make test-db` green when SQL or migrations were touched
- [ ] Diff conforms to `.agents/docs/review.md`

## Testing approach
- Red → green → refactor (`/tdd`), one acceptance criterion at a time. Tests fail for the business intent, not for a mock shape.
- Follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- [ ] TASK-035

## User stories addressed
- User stories #4
