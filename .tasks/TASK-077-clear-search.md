# Reset the playground when the search box is cleared

## Parent PRD
Playground follow-up to TASK-031.

## Status
- [ ] Todo
- [ ] In Progress
- [x] Done

## Acceptance criteria
- [x] Restore example searches when the last character is removed after a hit or a miss.
- [x] Keep an empty submission local and avoid the browser's required-field prompt.
- [x] Prevent a late response from restoring cleared results, even after typing resumes.
- [x] Dismiss errors from the cleared search while preserving the explicit whitespace validation demo.
- [x] Refresh a submitted query on filter changes without submitting unfinished edits.
- [x] Return focus to the empty field from Examples and keep page changes visible on mobile.
- [x] Retain the query for retry after a network error and remove unrelated hits.
