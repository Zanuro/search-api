# Broad regression check for reviewer demo reliability

## Parent PRD
../.prds/005-hosting-reliability.md

## Status
- [ ] Todo
- [ ] In Progress
- [x] Done

## What to build
Close PRD 005 with a full regression run and recorded evidence. No new application code. Compare the resulting behavior with the [requirements review](../docs/requirements-review.md).

## Acceptance criteria
- [x] Starting from a clean keyless clone, load all 8 clients and 18 documents. Re-run a complete and interrupted seed, check for duplicates and verify counts, IDs, summaries, vectors and unrelated records in Postgres.
- [x] Repeat both release failure exercises locally. Verify the corrected release, current key acceptance and retired key rejection without changing production.
- [x] On the verified hosted alias run read-only `make test-live` for health, docs, authentication, both examples, paraphrase, summary and no-match. Record timing context and results without secrets.
- [x] Run `make test-db`, `make test-integration` and `make eval`. Both brief targets rank in the top three and all scope quality targets hold. Name any unavailable credential-dependent lane.
- [x] Check formatting, lint and types against `03cfcbd`. Review the whole diff from that base against `.agents/docs/review.md`. Record each scenario, deferral and labelled skip in the closing `Verified:` block per the verification playbook.
- [x] Check conformance against `.agents/skills/python-design-patterns/SKILL.md` and record scoped deferrals in `.agents/refactor-backlog.md`.
- [x] Verify failure paths with specific exceptions, safe labelled CLI errors or appropriate problem responses. Cover new behavior with failing-first tests. Keep secrets and personal data out of output.
- [x] Update README **Progress** and `docs/development-history.md`. Record new decisions in `docs/decision-log.md` and README **Key design decisions**.
- [x] `make check`, `make test` and `make docker-test` pass. Run `make test-db` for storage changes.
- [x] Diff conforms to `.agents/docs/review.md`.

## Testing approach
Run existing suites and the documented drill. No new tests in this task. Inspect response values and stored rows. Resolve any blocking regression before closing the PRD.

## Blocked by
- [x] TASK-021
- [x] TASK-022
- [x] TASK-023

## User stories addressed
- User stories #7
