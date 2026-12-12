# Resume an interrupted demo seed safely

## Parent PRD
../.prds/005-hosting-reliability.md

## Status
- [ ] Todo
- [ ] In Progress
- [x] Done

## What to build
Repair the shared seed behavior used by Compose and in-process deployment. Reproduce the [partial seed](../docs/requirements-review.md#hosting-follow-ups) in a disposable database before implementation.

## Acceptance criteria
- [x] With only the golden John Doe client present, a retry restores all three of his documents and finishes with 8 fixture clients and 18 fixture documents. `address proof` returns the utility bill in the top three.
- [x] After an interruption partway through one client's documents, create only missing fixtures. A second retry adds zero rows and keeps existing IDs, summaries and chunk vectors unchanged.
- [x] An unrelated client sharing an email, conflicting document content or ambiguous duplicate never receives guessed data. Fail with a fixture identifier and safe resolution steps. Preserve unrelated records.
- [x] Verify complete coverage and report created and already-present counts accurately. An unresolved conflict stops the release before publication. Evaluation continues to reject a populated fixture database.
- [x] Respect ADR 0007. Keep each document and its chunks atomic. Verify persisted document ownership, vector dimensions and searchable content through both seed entry points.
- [x] Check conformance against `.agents/skills/python-design-patterns/SKILL.md` and record scoped deferrals in `.agents/refactor-backlog.md`.
- [x] Verify failure paths with specific exceptions, safe labelled CLI errors or appropriate problem responses. Cover new behavior with failing-first tests. Keep secrets and personal data out of output.
- [x] Update README **Progress** and `docs/development-history.md`. Record new decisions in `docs/decision-log.md` and README **Key design decisions**.
- [x] `make check`, `make test` and `make docker-test` pass. Run `make test-db` for storage changes.
- [x] Diff conforms to `.agents/docs/review.md`.

## Testing approach
Use `/tdd` for interruption, repeat, ambiguity and transport errors. Test both a fresh and a partially populated disposable Postgres database. Exercise keyless Compose and the in-process path with local credentials. Never test repair on Neon.

## Blocked by
- None

## User stories addressed
- User stories #3, #4
