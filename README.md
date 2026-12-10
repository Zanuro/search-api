# search-api

Python search API. **Status: scaffold only** — the agentic layer (skills, protocols, task scripts)
and a green Python skeleton are in place; the product is defined by the first PRD.

## Quick start

```bash
make setup          # uv sync
make check          # format + lint + typecheck
make test           # hermetic unit tests
make docker-test    # same gate in a clean container
```

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/). Copy `.env.example` to `.env` when
settings appear.

## How work happens here

Agent-first workflow; the rules live in [`AGENTS.md`](AGENTS.md) (`CLAUDE.md` is a symlink to it).

| Step | Command / skill |
|---|---|
| Plan a feature | `/write-a-prd` → `.prds/<name>.md` |
| Slice it | `/prd-to-tasks` → `.tasks/TASK-XXX-*.md` |
| Build one slice | `/next-task` (TDD red → green → refactor, then `make check && make test`) |
| Build all slices | `make run-tasks` (fresh CLI context per task; `CLI=claude\|codex`) |
| Open / ship a PR | `/create-draft-pr`, `/local-claude-review`, `/ship-pr` |
| Close the PRD | `/archive` (folds knowledge into `docs/`, archives `.prds/` + `.tasks/`) |

Skills live in `.agents/skills/` (canonical, shared by Claude Code / Codex / Opencode);
`.claude/skills/` holds symlinks so Claude Code lists them as slash commands.

## Layout

```
src/search_api/     application package
tests/unit/         hermetic tests (Fakes, no network)
tests/integration/  real-service tests (`make test-integration`)
docs/               SCOPE, architecture, ADRs, specs, history, design notes
.prds/ .tasks/      plans and task slices
.agents/            skills, protocol docs, task scripts
```

## Progress

| Task | What works | How to try it |
|---|---|---|
| — | Scaffold: agentic layer + empty green skeleton | `make check && make test` |

## Key design decisions

| Decision | Rationale |
|---|---|
| uv + ruff + ty + pytest, Python 3.12 | Fast, single-tool toolchain; same gate locally, in Docker and CI |
| External services behind port + Fake + factory | Hermetic unit tests; vendors swappable by settings |
