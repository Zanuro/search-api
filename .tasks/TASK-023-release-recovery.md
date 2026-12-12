# Rehearse release recovery without touching production

## Parent PRD
../.prds/005-hosting-reliability.md

## Status
- [ ] Todo
- [ ] In Progress
- [ ] Done

## What to build
Add a tested recovery procedure to [deployment.md](../docs/deployment.md). Rehearse on isolated Compose stacks using a controlled stand-in for Vercel. Keep the production release process manual.

## Acceptance criteria
- [ ] Demonstrate failure after migration or during seed, before publishing. Identify the last applied migration and verify that retry completes the fixtures exactly once.
- [ ] Simulate a smoke failure after the alias changes. Identify the active and previous revisions, effective key generation and schema compatibility without printing credentials.
- [ ] Document when to fix forward and when an earlier build is compatible. Reject a recovery that would re-enable a retired key or expect a different schema. Consult [Vercel rollback behavior](https://vercel.com/docs/instant-rollback).
- [ ] Rehearse recovery locally with disposable keys and persisted rows. Verify old-key 401, current-key 200, the brief examples, semantic search, summaries and unchanged unrelated data.
- [ ] Follow ADRs 0005 and 0006. Keep application routing separate from database recovery. Record sanitized commands and evidence. No live rollback, DNS change, key rotation or database reset.
- [ ] Check conformance against `.agents/skills/python-design-patterns/SKILL.md` and record scoped deferrals in `.agents/refactor-backlog.md`.
- [ ] Verify failure paths with specific exceptions, safe labelled CLI errors or appropriate problem responses. Cover new behavior with failing-first tests. Keep secrets and personal data out of output.
- [ ] Update README **Progress** and `docs/development-history.md`. Record new decisions in `docs/decision-log.md` and README **Key design decisions**.
- [ ] `make check`, `make test` and `make docker-test` pass. Run `make test-db` for storage changes.
- [ ] Diff conforms to `.agents/docs/review.md`.

## Testing approach
Demonstrate the two missing recovery cases before writing the procedure. Use `/tdd` for executable changes. Run the documented steps on a disposable stack and verify the resulting revision, schema, records and access by value.

## Blocked by
- [ ] TASK-021
- [ ] TASK-022

## User stories addressed
- User stories #5, #6
