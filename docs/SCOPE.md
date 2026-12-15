# Scope — Nevis search API

Source: [`assignment/README.md`](assignment/README.md). Decisions and their reasons:
[`decision-log.md`](decision-log.md). Read this before planning or picking a task.

## Problem

Financial advisors need to find a client, or a client's document, from one search box, quickly
and "intelligently": by fragments of names, emails or company names, and by **what a document
is for** (e.g. *address proof*) rather than the exact words it contains (e.g. *utility bill*).

The [requirements review](requirements-review.md) covers the original PDF, current verification,
remaining search limitations and historical fixes. The [PRD 005 regression](development-history.md#task-024)
also verified the hosted checks and local release recovery.

## Requirement checklist

| ID | Requirement | Source | PRD / tasks | Done and evidence |
|---|---|---|---|---|
| R1 | `POST /clients` creates a client (`first_name`, `last_name`, `email` required; `description`, `social_links` optional) → `201 Client` | brief | 001 / T001–T002 | [x] [client creation](../tests/unit/test_create_client_api.py) |
| R2 | `POST /clients/{id}/documents` creates a document (`title`, `content`) → `201 Document` with `created_at` | brief | 001 / T003 | [x] [document creation](../tests/unit/test_create_document_api.py) |
| R3 | `GET /search?q=` returns a JSON array of matching clients and documents | brief | 002 / T006, T008 | [x] [mixed results and filters](../tests/db/test_search_api.py) |
| R4 | Client matches on email, name, description — `NevisWealth` → `john.doe@neviswealth.com` | brief | 002 / T006–T007 | [x] [client queries](evals/066-golden.md) |
| R5 | Document matches on similar terms — `address proof` → document containing `utility bill` | brief | 002 / T010–T011 | [x] [document ranks](evals/066-golden.md) |
| R6 | REST conventions and proper HTTP codes (201, 404, 409, 422, 401, 503) | brief | 001 / T002–T003, 004 / T018 | [x] [response contracts](../tests/unit/test_openapi_docs.py), [auth](../tests/unit/test_auth.py) |
| R7 | API documented (Swagger UI at `/docs` + `docs/api.md`) | brief | 001 / T004, 004 / T020 | [x] [reference](api.md), [Swagger](https://nevis-search-api.vercel.app/docs) |
| R8 | `docker-compose` reproduces the whole stack (API + Postgres) offline after build, no keys | brief | 001 / T001 | [x] [clean setup](development-history.md#task-020), offline model ([D-004](decision-log.md#d-004-embeddings-local-fastembed-baaibge-small-en-v15-384-d-quantized-onnx), [D-041](decision-log.md#d-041-bundle-bge-small-for-vercel)) |
| R9 | Tests for core logic and edge cases | brief | every task (TDD) | [x] [unit](../tests/unit/), [DB](../tests/db/), [integration](../tests/integration/) |
| R10 | README: setup + example search queries **and responses** | brief | 001 / T004, 004 / T020 | [x] [quick start](../README.md#quick-start), [live examples](../README.md#examples) |
| R11 | Optional: quick summary of document content | brief (optional) | 003 / T013–T015 | [x] [offline](../tests/unit/test_summaries.py), [Qwen and fallback](../tests/unit/test_summary_profiles.py), [Groq](../tests/integration/test_groq.py) |
| R12 | Bonus: deployed with credentials for reviewers | brief (bonus) | 004 / T017–T020 | [x] [reviewer access](deployment.md#try-the-reviewer-api), [live tests](../tests/live/test_smoke.py) |
| R13 | Decision trade-offs documented | brief (evaluation) | `decision-log.md`, ongoing | [x] [decision log](decision-log.md), [ADRs](adr/README.md) |

## Quality targets

[`make eval`](evals/README.md) checks ranking; the index names the current report. The [local benchmark](evals/075-results.md#warm-search-latency) measures warm search latency.

- Both brief examples rank their target in the **top 3** (hard assertion in tests).
- Golden set (`evals/datasets/search_golden.json`): document recall@5 ≥ 0.9, MRR ≥ 0.7;
  client top-1 accuracy ≥ 0.9.
- `GET /search` p95 < 300 ms locally on the seed dataset (warm model).

## Assumptions (challenge them in the decision log)

- One advisor workspace: every caller sees every client (no multi-tenancy) — D-017.
- Client email is unique (case-insensitive) → duplicate is `409` — D-012.
- The original JSON document endpoint remains available. [File imports](api.md#file-imports) extend the brief with PDF, DOCX and TXT support.
- English content — D-021.
- Data volume: hundreds to low thousands of documents (demo scale).

[Pagination](api.md#pagination) was added in TASK-028 after the original brief. The [local benchmark](evals/075-results.md#warm-search-latency) checks reads and page continuity at up to 20,018 documents. The default upload cap remains 500.

[Permanent deletes](api.md#permanent-deletion-in-api-03) were added in TASK-030 as a follow-up to the demo walkthrough.

[A browser playground](demo.md) was added in TASK-031 to exercise the API.

## Out of scope

Update endpoints, OCR, permanent storage of original files, multi-tenancy,
per-advisor permissions, multilingual search and external job brokers.

## Time budget

The original brief estimated 10–14 hours. The initial plan allowed about 3 hours for
PRD 001, 5 for PRD 002, 2 for PRD 003 and 2–3 for PRD 004.
All six [PRDs](../.prds/) are complete, including the optional summaries, tags and hosted demo.
See the [development history](development-history.md) for subsequent work.
