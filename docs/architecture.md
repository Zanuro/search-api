# Architecture (planned — becomes the MAP as PRDs ship)

Decisions referenced as D-NNN live in [`decision-log.md`](decision-log.md).

## Overview

```
HTTP (FastAPI, problem+json errors, optional X-API-Key)            web/
   │
   ├── POST /clients ───────────────► ClientService ──► ClientRepository ─┐
   ├── POST /clients/{id}/documents ► DocumentService                     │
   │        ├─ Chunker (pure) ─► Embedder port (fastembed | Fake)         │   Postgres 17
   │        ├─ Summarizer port (Groq gpt-oss | extractive | Fake)         ├── clients
   │        └─► DocumentRepository ───────────────────────────────────────┤   documents (+tsvector)
   └── GET /search ─► SearchService                                       │   document_chunks (+vector)
            ├─ QueryNormalizer + ConceptMap expansion (pure)              │   schema_migrations
            ├─ candidates: ClientSearchRepo (trgm/substring/FTS) ─────────┤
            │              DocumentSearchRepo lexical (FTS) ──────────────┤
            │              DocumentSearchRepo semantic (pgvector) ────────┘
            └─ Ranker: RRF fusion, floor, cross-type merge (pure)
```

Composition root: one factory builds services from `Settings` (`SEARCH_API_` env prefix), picking
real or Fake adapters (`SEARCH_API_USE_FAKES`, presence of `SEARCH_API_GROQ_API_KEY`).

## Planned package layout (decided in PRD 001/002; adjust there, not ad hoc)

```
src/search_api/
  config.py            Settings
  factory.py           composition root
  domain/              Pydantic models: Client, Document, SearchHit; errors
  clients/             service + repository port + postgres/in-memory adapters
  documents/           service + chunker + repository
  search/              normalizer, concept_map, ranker (pure); search repositories
  embeddings/          port, fastembed adapter, fake
  summaries/           port, groq adapter, extractive adapter, fake
  db/                  pool, migration runner, database probe (/health)
  web/                 app factory, routers, problem+json handlers, OpenAPI docs, auth
  seed.py              `make seed`: golden dataset → public API (python -m search_api.seed)
  evals/               `make eval`: golden queries → metrics → docs/evals/ report (D-034)
migrations/            NNNN_*.sql
evals/                 golden dataset (seed + eval queries)
```

## Data model (planned)

- `clients(id uuid pk, first_name, last_name, email, email_normalized unique, description,
  social_links text[], created_at)` + trigram indexes on names/email/description, FTS on
  description.
- `documents(id uuid pk, client_id fk → clients on delete cascade, title, content, summary,
  summary_source, tags text[], created_at, search_tsv tsvector generated: title A, tags B,
  content C)` + GIN index.
- `document_chunks(document_id fk, ordinal, text, embedding vector(384))` + HNSW (cosine) index.

## Search pipeline (D-003, D-005, D-006, D-010, D-011, D-014)

1. Normalise `q` (trim, collapse spaces, length 1–200).
2. Clients: substring + trigram + description FTS → scored candidates.
3. Documents: lexical FTS with concept-map expansion ∥ semantic kNN over chunks (best chunk per
   doc) → semantic cosine floor 0.67 → RRF (k=60, D-036).
4. Normalise scores per type, merge, sort, apply `type`/`limit`; attach `matched_fields`,
   `matched_terms`, highlight snippet.

## External services

| Service | Port | Real adapter | Fake | Needed for |
|---|---|---|---|---|
| Embeddings | `Embedder` | fastembed bge-small (in-process ONNX) | scripted unit vectors | document create, search, reindex |
| Summaries | `Summarizer` | Groq `openai/gpt-oss-20b` (OpenAI-compatible) | scripted | document create (optional) |
| Database | repositories | psycopg 3 async pool | in-memory | everything |

## Runtime topologies

- **Local / reviewers:** `docker compose up` → `db` (pgvector/pgvector:pg17) + `api` (migrations on
  start, model baked into the image). No keys needed; summaries extractive unless a Groq key is set.
- **Deployed:** Vercel Python function + Neon Postgres (D-016), `X-API-Key` (D-017).
