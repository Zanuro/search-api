# Assignment — Nevis backend home assignment (search API)

Paraphrase of the brief we received (the PDF itself is not committed: it holds third-party contact
details — see decision D-019 in [`../decision-log.md`](../decision-log.md)). The original API sketch
is kept verbatim in [`openapi-original.yaml`](openapi-original.yaml).

## Context

A WealthTech automation platform for financial **advisors**, who need to search across their
**clients** and **clients' documents** quickly and intelligently. Language: Java/Kotlin or Python
(we chose Python). Using LLMs to build the solution is encouraged.

## Required behaviour

1. **Client search** — find clients by matches in email, name or description.
   Example: `NevisWealth` must return the client whose email is `john.doe@neviswealth.com`.
2. **Document search** — find documents by *similar terms* in their content.
   Example: `address proof` must also return documents containing `utility bill`.
3. **Optional** — a quick summary of a document's content.

## API (from the brief)

- `POST /clients` — body `{first_name, last_name, email, description?, social_links?[]}` → `201 Client`
- `POST /clients/{id}/documents` — body `{title, content}` → `201 Document`
- `GET /search?q=...` — `q` required → `200` array of objects (shape left to us)
- `Client`: `id, first_name, last_name, email, description, social_links`
- `Document`: `id, client_id, title, content, created_at (date-time)`

Follow REST conventions and proper HTTP status codes. Document the API (Swagger or Markdown).
**Extending the response models is allowed when needed.**

## Deliverables

See the [requirement checklist](../SCOPE.md) for verification and links.

- [x] Source code in a repo
- [x] `docker-compose` for reproducibility
- [x] Tests for core logic and edge cases
- [x] `README.md` with setup instructions and **example search queries and responses**
- [x] API documentation (Swagger or Markdown)
- [x] Bonus: deployed somewhere, with credentials for the reviewers

## Effort and evaluation

- Estimated 10–14 hours; 2–3 days focused or up to a week part-time.
- Evaluated on technical implementation **and decision-making trade-offs**: balance correctness,
  clarity and simplicity. → Every decision is logged with its reason in
  [`../decision-log.md`](../decision-log.md).
- Questions/blockers go to the hiring contacts named in the PDF (not reproduced here).
