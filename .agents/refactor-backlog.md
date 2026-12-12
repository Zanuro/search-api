# Refactor Backlog

Findings too big for the bounded boy-scout rule (`AGENTS.md` § Code Standards) land here instead of being fixed opportunistically. Each entry names the file or slice, the violation (conformance checklist item where applicable — `.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), and an estimated scope. Entries graduate into PRDs via `/write-a-prd`; they are never picked up as drive-by fixes inside unrelated tasks.

Entry format: `- **<file or slice>** — <violation> — scope: <estimate>`

## Entries

- **Test helpers in tests/unit/test_openapi_docs.py, test_read_documents_api.py and test_search_api.py** — replace untyped `dict` response annotations with typed JSON structures (checklist 10, test code only) — scope: three test files.
- **evals/judge/__main__.py `save` (35 lines), evals/judge/claude.py `ClaudeJudge.score` (45), evals/report.py `render_markdown` (31)** — over the ~30-line function size (checklist 9); found when TASK-036 moved the package unchanged — scope: split three functions, eval tooling only.
- **evals/embeddings/__main__.py `main` (38 lines), evals/embeddings/report.py `render_markdown` (43, a flat list of sections), evals/embeddings/candidates.py `plan` (32)** — over the ~30-line function size (checklist 9); deferred by TASK-049 because splitting them would only move list literals around — scope: eval tooling only, three functions.
