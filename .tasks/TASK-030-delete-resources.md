# Delete individual documents and clients

## Parent PRD
Ad-hoc follow-up to TASK-029.

## Status
- [ ] Todo
- [ ] In Progress
- [x] Done

## Acceptance criteria
- [x] DELETE by ID returns empty 204 on success, structured 404 on a missing or malformed ID.
- [x] Use data-route authentication. Map database outages to 503.
- [x] Remove owned documents and search chunks atomically, preserving other owners and siblings.
- [x] Check both adapters, real SQL, OpenAPI and disposable HTTP cleanup.
- [x] Pass red-green tests, local and Docker gates and review.

## Blocked by
None.
