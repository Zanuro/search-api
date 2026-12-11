# Scope — Nevis search API

Source: [`assignment/README.md`](assignment/README.md). Decisions and their reasons:
[`decision-log.md`](decision-log.md). Read this before planning or picking a task.

## Problem

Financial advisors need to find a client, or a client's document, from one search box, quickly
and "intelligently": by fragments of names, emails or company names, and by **what a document
is for** (e.g. *address proof*) rather than the exact words it contains (e.g. *utility bill*).

## Requirement checklist

| ID | Requirement | Source | PRD / tasks | Done |
|---|---|---|---|---|
| R1 | `POST /clients` creates a client (`first_name`, `last_name`, `email` required; `description`, `social_links` optional) → `201 Client` | brief | 001 / T001–T002 | [ ] |
| R2 | `POST /clients/{id}/documents` creates a document (`title`, `content`) → `201 Document` with `created_at` | brief | 001 / T003 | [ ] |
| R3 | `GET /search?q=` returns a JSON array of matching clients and documents | brief | 002 / T006, T008 | [ ] |
| R4 | Client matches on email, name, description — `NevisWealth` → `john.doe@neviswealth.com` | brief | 002 / T006–T007 | [ ] |
| R5 | Document matches on similar terms — `address proof` → document containing `utility bill` | brief | 002 / T010–T011 | [ ] |
| R6 | REST conventions and proper HTTP codes (201, 404, 409, 422, 401, 503) | brief | 001 / T002–T003, 004 / T018 | [ ] |
| R7 | API documented (Swagger UI at `/docs` + `docs/api.md`) | brief | 001 / T004, 004 / T020 | [ ] |
| R8 | `docker-compose` reproduces the whole stack (API + Postgres) offline, no keys | brief | 001 / T001 | [ ] |
| R9 | Tests for core logic and edge cases | brief | every task (TDD) | [ ] |
| R10 | README: setup + example search queries **and responses** | brief | 001 / T004, 004 / T020 | [ ] |
| R11 | Optional: quick summary of document content | brief (optional) | 003 / T013–T015 | [ ] |
| R12 | Bonus: deployed with credentials for reviewers | brief (bonus) | 004 / T017–T020 | [ ] |
| R13 | Decision trade-offs documented | brief (evaluation) | `decision-log.md`, ongoing | [ ] |

## Quality targets (measured by `make eval`)

- Both brief examples rank their target in the **top 3** (hard assertion in tests).
- Golden set (`evals/datasets/search_golden.json`): document recall@5 ≥ 0.9, MRR ≥ 0.7;
  client top-1 accuracy ≥ 0.9.
- `GET /search` p95 < 300 ms locally on the seed dataset (warm model).

## Assumptions (challenge them in the decision log)

- One advisor workspace: every caller sees every client (no multi-tenancy) — D-017.
- Client email is unique (case-insensitive) → duplicate is `409` — D-012.
- Documents are plain text in JSON (no file upload, no PDF/OCR).
- English content — D-021.
- Data volume: hundreds to low thousands of documents (demo scale).

## Out of scope

Update/delete endpoints (beyond what tests need), file uploads/OCR, multi-tenancy and per-advisor
permissions, pagination beyond `limit`, multilingual search, a UI, background job queues.

## Time budget

Brief: 10–14 h. Plan: PRD 001 ≈ 3 h · PRD 002 ≈ 5 h · PRD 003 ≈ 2 h · PRD 004 ≈ 2–3 h.
If time runs short, cut in this order: D-009 enrichment (T015) → summary LLM (keep extractive) →
deploy (keep compose).
