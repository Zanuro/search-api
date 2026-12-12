# Replace the custom auth route class with one clear dependency or middleware

## Parent PRD
../.prds/006-audit-fixes.md

## Status
- [x] Todo
- [ ] In Progress
- [ ] Done

## What to build
PRD 006 item 5. `web/auth.py:54-82` subclasses `APIRoute` to check the key before body parsing and to cap the body size, and the key is checked twice per POST. Replace it with the simplest mechanism that keeps the contract: an ASGI middleware (or a single dependency plus a separate size limit) that checks `X-API-Key` once, before the body is read, and caps request bodies at 1 MiB (`413`). Keep constant-time comparison over all keys, duplicate-header rejection, keyless local mode, open `/health`, `/docs`, `/openapi.json` and the playground, the `WWW-Authenticate: ApiKey` header and the OpenAPI security scheme.

## Acceptance criteria
- [ ] All existing auth, size-limit and OpenAPI tests pass unchanged in intent (401/413 bodies, open paths, Swagger Authorize)
- [ ] A test proves the key is checked exactly once per request and before the body is parsed (an unauthenticated oversized or malformed POST gets 401, not 413/422)
- [ ] The auth module is shorter and readable top to bottom; record the change as a D-NNN entry that refines ADR 0006's implementation
- [ ] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md`
- [ ] Every failure path the slice touches has a specific exception, a problem+json response or labelled startup message, and a failing-first test
- [ ] Docs updated: `docs/development-history.md` entry; a D-NNN entry for each choice between alternatives (supersede, never edit); README and `docs/api.md`/`docs/architecture.md` where behaviour or layout changed
- [ ] `make check && make test` green locally **and** `make docker-test` green; `make test-db` green when SQL or migrations were touched
- [ ] Diff conforms to `.agents/docs/review.md`

## Testing approach
- Red → green → refactor (`/tdd`), one acceptance criterion at a time. Tests fail for the business intent, not for a mock shape.
- Follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- [ ] TASK-036

## User stories addressed
- User stories #5
