# Check hosted search, authentication and summaries

## Parent PRD
../.prds/005-hosting-reliability.md

## Status
- [ ] Todo
- [ ] In Progress
- [ ] Done

## What to build
Extend the existing read-only `make test-live` checks. A successful health response alone cannot confirm semantic retrieval. Keep the two original examples and verify the behaviors from the [review](../docs/requirements-review.md).

## Acceptance criteria
- [ ] An anonymous health check and Swagger load succeed. Missing and invalid keys independently produce 401 problem responses and the ApiKey challenge on search.
- [ ] With the reviewer key, `employee shares vesting` finds the seeded RSU grant letter in the first three results. Its nonempty summary equals the summary fetched by document ID.
- [ ] An unrelated query returns an empty list on the clean demo. A missing target, timeout or mismatched summary fails the check with a named scenario.
- [ ] Report first and repeat request timings without assuming an idle worker or applying the local p95 target to Vercel. Use GET only, bounded waits and no credential forwarding on redirects.
- [ ] Keep ADRs 0005 and 0006 in force. Exercise the bundled model and existing header auth on the verified production alias without changing data.
- [ ] Check conformance against `.agents/skills/python-design-patterns/SKILL.md` and record scoped deferrals in `.agents/refactor-backlog.md`.
- [ ] Verify failure paths with specific exceptions, safe labelled CLI errors or appropriate problem responses. Cover new behavior with failing-first tests. Keep secrets and personal data out of output.
- [ ] Update README **Progress** and `docs/development-history.md`. Record new decisions in `docs/decision-log.md` and README **Key design decisions**.
- [ ] `make check`, `make test` and `make docker-test` pass. Run `make test-db` for storage changes.
- [ ] Diff conforms to `.agents/docs/review.md`.

## Testing approach
Use `/tdd` with controlled HTTP responses for a missing semantic hit, stale summary and unsafe redirect. Run the tests on an isolated seeded stack and then the read-only live lane. Check output for sensitive values.

## Blocked by
- None

## User stories addressed
- User stories #1, #2
