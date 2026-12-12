# Refactor Backlog

Findings too big for the bounded boy-scout rule (`AGENTS.md` § Code Standards) land here instead of being fixed opportunistically. Each entry names the file or slice, the violation (conformance checklist item where applicable — `.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), and an estimated scope. Entries graduate into PRDs via `/write-a-prd`; they are never picked up as drive-by fixes inside unrelated tasks.

Entry format: `- **<file or slice>** — <violation> — scope: <estimate>`

## Entries

- **Test helpers in tests/unit/test_openapi_docs.py, test_read_documents_api.py and test_search_api.py** — replace untyped `dict` response annotations with typed JSON structures (checklist 10, test code only) — scope: three test files.
- **evals/judge/__main__.py `save` (35 lines), evals/judge/claude.py `ClaudeJudge.score` (45), evals/report.py `render_markdown` (31)** — over the ~30-line function size (checklist 9); found when TASK-036 moved the package unchanged — scope: split three functions, eval tooling only.
- **evals/embeddings/__main__.py `main` (38 lines), evals/embeddings/report.py `render_markdown` (43, a flat list of sections), evals/embeddings/candidates.py `plan` (32)** — over the ~30-line function size (checklist 9); deferred by TASK-049 because splitting them would only move list literals around — scope: eval tooling only, three functions.
- **src/search_api/db/pool.py `make_pool`** — no `check=` callback, so a connection that died while idle (Neon scale-to-zero, Postgres restart) fails the first request that borrows it with a `503`; `docs/design-notes.md` claimed the opposite until TASK-048 corrected it. Pass `check=AsyncConnectionPool.check_connection` (one extra round trip per borrow, three per search since D-066) or rely on a short `max_idle`; measure the latency cost and add a DB test that terminates an idle backend (`pg_terminate_backend`) and expects `200` — scope: one function plus one DB test.
- **src/search_api/search/postgres.py client description match (F1 in docs/evals/2026-12-12-search-v040-extended.md)** — `bakery owner` finds no client: the description match is an AND over stemmed words and `owner` ≠ `owns`. Score by the share of matching words, or embed client descriptions; a ranking change under D-006, so run all three eval sets — scope: one SQL query plus the tier rules.
- **src/search_api/search/concept_map.py purposes (F2, F4, F5)** — no trigger for `proof of wealth`, `proof of employment` or `property documents`; triggers match whole words, so `identity documents` misses; words outside a matched purpose stay required (`employee stock options`). Write a fresh held-out set first: the extended set is now measured — scope: map data plus the expansion function.
