# Accept the brief's client field shapes

## Parent PRD
../.prds/006-audit-fixes.md

## Status
- [x] Todo
- [ ] In Progress
- [ ] Done

## What to build
Audit findings N3 and N4. `social_links` accepts only http(s) URLs (`domain/clients.py:52-57`), so `["linkedin.com/in/jd"]`, `["@jd"]` and `null` get 422, while the brief types it as an optional array of strings. The OpenAPI schema lacks `format: email`, and `description` is returned as `null` when omitted where the sketch types it as `string`. Accept any non-blank string (trimmed, length-capped), treat `null` as `[]`, add `format: email` to the schema, and decide whether `description` defaults to `null` or `""` (record it).

## Acceptance criteria
- [ ] `social_links: ["linkedin.com/in/jd"]`, `["@jd"]`, `["https://x.com/jd"]` → 201 and returned as sent (trimmed); `null` or omitted → `[]`; blank strings and over-long values → 422
- [ ] `/openapi.json` shows `format: email` on `email`
- [ ] The `description` choice is consistent across create, read and search, documented in `docs/api.md`
- [ ] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md`
- [ ] Every failure path the slice touches has a specific exception, a problem+json response or labelled startup message, and a failing-first test
- [ ] Docs updated: `docs/development-history.md` entry; a D-NNN entry for each choice between alternatives (supersede, never edit); README and `docs/api.md`/`docs/architecture.md` where behaviour or layout changed
- [ ] `make check && make test` green locally **and** `make docker-test` green; `make test-db` green when SQL or migrations were touched
- [ ] Diff conforms to `.agents/docs/review.md`

## Testing approach
- Red → green → refactor (`/tdd`), one acceptance criterion at a time. Tests fail for the business intent, not for a mock shape.
- Follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- [ ] TASK-042

## User stories addressed
- User stories #1
