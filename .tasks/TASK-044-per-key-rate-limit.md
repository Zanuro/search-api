# Rate-limit each API key in Postgres and cap stored documents

## Parent PRD
../.prds/006-audit-fixes.md

## Status
- [x] Todo
- [ ] In Progress
- [ ] Done

## What to build
Owner decision 2026-12-12: keep the reviewer key as the password and add a per-key limit stored in Postgres, so the free Vercel and Neon tiers survive a leaked or over-eager key. TASK-037 puts a key fingerprint on `request.state.api_key_fingerprint`; count requests per fingerprint in fixed windows with one atomic upsert per request (new migration), e.g. 60 searches/reads per minute and 30 writes per hour, configurable by settings. Over the limit → `429` problem+json with `Retry-After`. Cap the total number of documents (settings, e.g. 500) → `409` or `507`-style problem on create; pick and record the status. Keyless local mode has no limit. Groq stays off on the hosted demo (owner decision).

## Acceptance criteria
- [ ] Over the read or write limit → 429 problem+json with `Retry-After` and no key material in the body or logs; under it, no change
- [ ] Limits are per key: a second key is unaffected; counters survive across app instances (Postgres, not memory) — DB test with two app instances or two pools
- [ ] Creating a document beyond the cap is rejected with a problem body; deleting frees room
- [ ] A limiter database failure follows TASK-035's rule (connection loss → 503) and never lets a request bypass auth
- [ ] Settings documented in `docs/deployment.md` and `docs/api.md`; D-NNN entry; ADR 0006 consequences note updated via a superseding/refining entry
- [ ] `make test-db` green; old counter windows are cleaned up (or the table stays bounded)
- [ ] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md`
- [ ] Every failure path the slice touches has a specific exception, a problem+json response or labelled startup message, and a failing-first test
- [ ] Docs updated: `docs/development-history.md` entry; a D-NNN entry for each choice between alternatives (supersede, never edit); README and `docs/api.md`/`docs/architecture.md` where behaviour or layout changed
- [ ] `make check && make test` green locally **and** `make docker-test` green; `make test-db` green when SQL or migrations were touched
- [ ] Diff conforms to `.agents/docs/review.md`

## Testing approach
- Red → green → refactor (`/tdd`), one acceptance criterion at a time. Tests fail for the business intent, not for a mock shape.
- Follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- [ ] TASK-043

## User stories addressed
- User stories #3
