# PRD 002 — Hybrid search across clients and documents

Status: completed 2026-12-12 · Depends on: PRD 001 · Decisions: D-003, D-004, D-005, D-006, D-010, D-011,
D-014, D-015, D-018, D-021, D-024 · Evidence: `docs/spikes/2026-12-11-embedding-models.md`,
`docs/spikes/2026-12-11-search-engine-options.md` · Requirements: `docs/SCOPE.md` R3–R5, R9, R10

## Problem Statement

An advisor types a fragment — a company name, part of an email, a misspelt name, or what a
document is *for* ("address proof") — and needs the right clients and documents back, ranked
sensibly and fast. The words the advisor uses are often not the words in the data
(`NevisWealth` vs `john.doe@neviswealth.com`; `address proof` vs `utility bill`).

## Solution

`GET /search?q=` returns one ranked array mixing clients and documents. Clients are matched on
names, email (including the domain split into words) and description with substring, trigram
(typo-tolerant) and full-text matching. Documents are matched by two channels — lexical full-text
search whose query is expanded by a curated wealth/KYC concept map, and semantic vector search over
content chunks embedded locally with bge-small — fused with reciprocal rank fusion and cut by a
relevance floor. Each hit says why it matched. A golden query set and `make eval` measure quality
so ranking can be tuned with evidence.

## User Stories

1. As an advisor, I want to type a company name and find clients whose email domain contains it
   (`NevisWealth` → `john.doe@neviswealth.com`), so that I can find people by employer.
2. As an advisor, I want to find a client by first name, last name or full name in any order and
   letter case, so that lookup is effortless.
3. As an advisor, I want small typos tolerated (`Jon Doe`), so that I still find the client.
4. As an advisor, I want accents not to matter (`maria garcia` → María García), so that I can type
   quickly.
5. As an advisor, I want to find clients by words in their description (`vineyard`), so that I can
   find them by context.
6. As an advisor, I want exact email or name matches ranked above partial and fuzzy ones, so that
   the obvious answer comes first.
7. As an advisor, I want to find documents by words in their title or content, so that keyword
   searches work.
8. As an advisor, I want to find documents by what they are used for (`address proof`,
   `proof of income`, `source of wealth`, `identity document`), so that compliance checks are fast.
9. As an advisor, I want paraphrases to work (`employee shares vesting` → RSU grant letter), so
   that I don't need the exact wording.
10. As an advisor, I want one result list with clients and documents, each labelled with its type,
    so that I can search from one box.
11. As an advisor, I want each document hit to include its client id and a highlighted snippet, so
    that I can see the context without opening it.
12. As an advisor, I want each hit to show which fields and terms matched (including expanded
    synonyms), so that I can trust the result.
13. As an advisor, I want to filter results to only clients or only documents, so that I can
    narrow down.
14. As an advisor, I want to limit how many results come back, so that responses stay small.
15. As an advisor, I want an unrelated query to return an empty list instead of random documents,
    so that "no match" is meaningful.
16. As an advisor, I want a missing, blank or overlong `q` rejected with a clear 422, so that I
    understand what went wrong.
17. As an advisor, I want search to stay fast (p95 < 300 ms locally on the demo data), so that it
    feels instant.
18. As an advisor, I want documents I just added to be searchable immediately, so that I don't
    wait for indexing.
19. As a reviewer, I want README examples of real queries and responses (both brief examples), so
    that I can verify behaviour without running anything.
20. As a developer, I want a golden query set and `make eval` reporting recall@5, MRR and client
    top-1, so that ranking changes are measured, not guessed.
21. As a developer, I want the brief's two examples as hard assertions in automated tests, so that
    they can never regress.
22. As a developer, I want ranking, expansion and fusion as pure functions with unit tests, so
    that tuning is safe and fast.
23. As a developer, I want a `make reindex` that re-embeds all documents, so that changing the model
    or chunking is one command.
24. As an operator, I want the embedding model baked into the Docker image, so that the compose
    stack runs offline and starts predictably.

## Technical Context

- PRD 001 provides: FastAPI app, problem+json errors, `clients`/`documents` tables, psycopg pool,
  SQL migrations (extensions `vector`, `pg_trgm`, `unaccent` already enabled), in-memory and
  Postgres repository adapters, unit + db test lanes, `make seed`.
- Golden data: `evals/datasets/search_golden.json` (clients, documents, queries with expectations).
- Spike scripts: `scripts/spikes/` (model comparison; expansion vs enrichment).
- Embedding model: fastembed `BAAI/bge-small-en-v1.5` (quantized ONNX, 384-d); use `query_embed`
  for queries and `passage_embed` for chunks.

## Implementation Contract

- `GET /search` params: `q` required (trimmed, whitespace collapsed, 1–200 chars, else 422);
  `type` ∈ {`client`, `document`} optional; `limit` 1–100, default 20.
- Response `200`: JSON array (never an envelope — brief contract), each item:
  `type`, `score` (0–1, higher is better), `matched_fields` (e.g. `email`, `last_name`, `content`),
  `matched_terms` (query terms plus any concept-map expansions that hit), `highlight` (documents:
  short snippet with the match), and `client` or `document` (full resource, without the large
  `content` for documents → `content_preview` ≤ 300 chars).
- Ordering: score desc; ties → clients before documents, then newest. Exact email/name hits rank
  above substring, above fuzzy, above description-only.
- Brief examples (hard): `NevisWealth` → john.doe client is #1; `address proof` → the utility-bill
  document is in the top 3.
- Relevance floor: a query with no lexical hit and only weak semantic similarity returns `[]`
  (threshold tuned on the golden set and recorded in the decision log).
- New documents are searchable as soon as `POST` returns (embedding + chunks written in the same
  transaction as the document).
- Concept map is data in code (versioned, reviewed), English only; expansions are phrase-level,
  directional (purpose → evidence documents) and appear in `matched_terms`.
- No user input is ever concatenated into SQL; tsquery built with parameterised functions.
- Search never 500s on odd input (quotes, operators, emoji, SQL-ish strings) → tested.

## Implementation Decisions

- Modules: `search/normalizer` (pure), `search/concept_map` (pure data + expansion), `search/ranker`
  (pure: RRF k=60, floor, per-type normalisation, merge, limit), `search/service` (orchestrates),
  candidate repositories (client lexical; document lexical; document semantic) with Postgres and
  in-memory adapters, `embeddings/` (port, fastembed adapter, deterministic Fake),
  `documents/chunker` (pure, ~200 words, ~40 overlap, title prepended).
- Schema additions (new migrations): generated `search_tsv` on documents (title A, tags B, content
  C; `english` config) + GIN; `document_chunks(document_id, ordinal, text, embedding vector(384))`
  + HNSW cosine index; client search columns/indexes (unaccented lower name/email/description,
  email local part and domain words) with trigram GIN indexes.
- Client candidates: substring (ILIKE on normalised columns), `word_similarity`/`similarity`
  thresholds for typos, FTS on description; each candidate carries matched fields and a tiered
  score.
- Document semantic candidates: top-N chunks by cosine distance → best chunk per document.
- `make reindex` re-chunks and re-embeds all documents; `make eval` seeds a fresh database with the
  golden set, runs every query through the service and writes `docs/evals/<date>-search.{md,json}`.
- Docker: runtime image downloads the model at build time into a fixed cache dir.

## Architecture Decision Notes

### Hybrid retrieval with RRF fusion
Status: ready
Archive action: create ADR if shipped

Decision:
Documents are retrieved by a lexical channel (FTS + concept-map expansion) and a semantic channel
(pgvector over chunk embeddings), fused with RRF (k=60) and a relevance floor (D-003).

Context:
Spike: vectors alone fail the brief's `address proof` example; lexical alone misses paraphrases.

Alternatives considered:
- Vectors only: fails the example. Lexical only: no "similar terms". Weighted sum: needs
  calibration. Cross-encoder re-ranker: heavier, slower.

Consequences:
- Positive: both brief examples and paraphrases covered; explainable.
- Negative: two retrieval queries per search.
- Risks: floor too strict/loose → tuned on golden set, value logged.

Confirmation:
Golden eval meets `docs/SCOPE.md` targets; brief examples asserted in tests.

Missing info:
None

### Local embeddings with fastembed bge-small
Status: ready
Archive action: create ADR if shipped

Decision:
`BAAI/bge-small-en-v1.5` quantized ONNX via fastembed behind an `Embedder` port with a Fake (D-004).

Context:
Owner chose local ONNX; spike picked the model (best of 8 small models on the target case).

Alternatives considered:
- Hosted embeddings: keys for reviewers, network in write path. Bigger local models: not better
  here, 3–6× size.

Consequences:
- Positive: offline, deterministic, free.
- Negative: ~215 MB of deps + model; model load on cold start.
- Risks: Vercel size → TASK-017 measures (500 MB limit).

Confirmation:
Image builds offline-capable; integration test embeds with the real model; unit tests use the Fake.

Missing info:
None

### Curated wealth/KYC concept map for query expansion
Status: ready
Archive action: create ADR if shipped

Decision:
Phrase-level, directional concept groups expand the lexical query (D-005).

Context:
Domain knowledge (proof of address ⇄ utility bill) is not in general embeddings.

Alternatives considered:
- LLM expansion per search: latency, key, non-determinism. Generic synonyms: wrong domain.

Consequences:
- Positive: deterministic, testable, explainable via `matched_terms`.
- Negative: manual curation.
- Risks: over-expansion hurting precision → expansions weighted below original terms; eval.

Confirmation:
Unit tests per concept group; eval queries `doc-proof-*`, `doc-identity`, `doc-source-of-wealth`.

Missing info:
None

### Client matching by substring, trigram and description FTS
Status: ready
Archive action: create ADR if shipped

Decision:
Tiered client matching over normalised names/email parts/description, no embeddings (D-006).

Context:
Client queries are identifiers (names, emails, companies) where characters beat semantics.

Alternatives considered:
- Embedding client profiles: fuzzy on identifiers. ILIKE only: no typos, no ranking.

Consequences:
- Positive: precise, fast with trigram GIN.
- Negative: description semantics limited to FTS.
- Risks: short queries (`Doe`) matching many → tiers + limit.

Confirmation:
Eval client top-1 ≥ 0.9; `brief-client`, `client-typo` assertions.

Missing info:
None

### Search response: typed hits in a top-level array; cross-type merge by normalised score
Status: ready
Archive action: create ADR if shipped

Decision:
Array of `{type, score, matched_fields, matched_terms, highlight, client|document}`; per-type
normalised scores merged (D-010, D-011).

Context:
Brief fixes an array of objects and allows extending models.

Alternatives considered:
- Envelope with total: breaks brief contract. Separate endpoints: brief asks for one search.

Consequences:
- Positive: self-describing, explainable.
- Negative: cross-type scores are heuristic.
- Risks: documents buried under weak client hits → eval query `mixed-name-and-docs`.

Confirmation:
OpenAPI schema shows the discriminated union; API tests assert the shape.

Missing info:
None

### Retrieval in SQL, ranking in pure Python
Status: ready
Archive action: create ADR if shipped

Decision:
Candidate repositories return per-channel lists; normalisation, expansion, fusion, floor and merge
are pure functions (D-014).

Context:
Ranking is the decision-heavy part and must be tunable with fast tests; keeps an OpenSearch adapter
possible later (D-024).

Alternatives considered:
- One SQL ranking query: hard to test.

Consequences:
- Positive: hermetic ranking tests. Negative: candidate pool size (top-50 per channel) caps recall.
- Risks: pool too small → configurable, eval-checked.

Confirmation:
`search/ranker` has no I/O imports; unit tests cover fusion edge cases.

Missing info:
None

## Testing Decisions

- Pure units: normalizer (whitespace, unicode, length), concept-map expansion (each group, no
  expansion when unrelated, phrase boundaries), chunker (sizes, overlap, short docs), ranker (RRF
  maths, ties, floor, normalisation, type filter, limit).
- API (unit lane, in-memory candidate repos + Fake embedder): params validation (422s), response
  shape, ordering, empty result, odd input never 500.
- DB lane: each candidate repository against real Postgres with the golden data (`NevisWealth`,
  `Jon Doe`, `maria garcia`, FTS with expansion); semantic repo with the Fake embedder.
- Integration lane: real fastembed model end to end — brief examples + paraphrase query.
- Eval (`make eval`): full golden set; report committed under `docs/evals/` when ranking changes.
- The implementation must satisfy `.agents/docs/review.md` (standing criterion on every task).

## Task Planning Notes

Order (each a vertical slice through API → service → repository → DB):
1. Client search tracer: `/search` with substring matching on names/email parts/description, typed
   client hits, `q` validation → `NevisWealth` works.
2. Client ranking quality: trigram typos, accents, tiers, full-name order, `matched_fields`.
3. Document keyword search: FTS on title+content, highlights, mixed client+document list, `type`
   and `limit`.
4. Eval harness: `make eval` + report — before tuning, to get a baseline.
5. Concept-map expansion → `address proof` passes.
6. Semantic channel: embedder port + fastembed + chunking + pgvector + RRF + floor + `make reindex`
   + model baked into image → paraphrase passes; eval report updated.
7. Broad regression check (README examples captured from the real stack).
Risky: semantic slice (model in image, cold start); keep the Fake embedder deterministic.

## Out of Scope

LLM enrichment tags (PRD 003), auth/deploy (PRD 004), pagination cursors, multilingual search,
per-advisor access control, synonym admin UI.

## Further Notes

If eval shows the concept map dominates, consider lowering expansion weight rather than removing
the semantic channel; record any tuning in the decision log with before/after numbers.
