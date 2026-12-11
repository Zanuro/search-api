# Re-check 2026-12-11 — Postgres (pgvector + pg_trgm) vs Elasticsearch/OpenSearch, given Vercel

Asked by the owner after D-002: "did we take the right decision? what about ES/OpenSearch on
Vercel?" Outcome: **keep Postgres** (D-024), with explicit revisit triggers.

## Facts checked (web, 2026-12-11)

- **Vercel** runs functions only, not databases or JVM services: a search engine must be an
  external managed service either way. The Python function bundle limit is now **500 MB**
  uncompressed (was 250 MB) and a "large functions" beta allows up to 5 GB → bundling fastembed +
  bge-small (~215 MB) is plausible (still verified in TASK-017). [Vercel changelog][v500],
  [Vercel large functions][v5gb]
- **Amazon OpenSearch Serverless** is in the Vercel Marketplace (one-click wiring), but it is a
  paid AWS service billed by capacity units — no free tier for a reviewer demo. [Vercel marketplace][aoss]
- **Elastic Cloud (Serverless/Hosted)**: usage-based pricing, free *trial* only — the demo would
  expire during the review window. [Elastic serverless pricing][es]
- **Bonsai** (managed OpenSearch): a free "sandbox" cluster exists (OpenSearch 3.x, us-east-1;
  third-party tracker lists ~125 MB storage / 35K docs). Enough for demo data; k-NN support on the
  sandbox is unverified. [Heroku Bonsai docs][bonsai-h], [Bonsai][bonsai]
- **Neon**: pgvector on every plan including Free; pg_trgm in the supported list; Free = 1 GB
  storage/project, scale-to-zero after 5 min idle (first query after idle pays a cold start).
  [Neon pgvector][neon-v], [Neon extensions][neon-x], [Neon changelog][neon-c]

## Comparison for *this* assignment

| Criterion | Postgres + pgvector + pg_trgm (chosen) | Elasticsearch / OpenSearch |
|---|---|---|
| Lexical relevance | `ts_rank` (no true BM25, no field-length norms) — fine at demo scale | **BM25**, per-field boosts, mature analyzers — better |
| Synonyms / "address proof → utility bill" | Concept map in code, expanded into the tsquery (D-005) | **`synonym_graph` filter / synonyms API** — native fit for D-005 |
| Fuzzy names / emails | `pg_trgm` similarity + substring; we split email into local/domain | `fuzzy`/`match_bool_prefix`, `uax_url_email`, n-gram analyzers — slightly richer |
| Semantic search | pgvector HNSW; embeddings computed in-app (fastembed) | dense_vector/k-NN; embeddings still in-app (or paid inference) |
| Hybrid fusion | RRF in Python (D-014), ~10 lines, unit-tested | Built-in hybrid/RRF retrievers (license/version dependent) |
| Highlighting | `ts_headline` | Built-in highlighter — better |
| Source of truth | **Same DB**: FKs (document → client), unique email (409), transactions | Needs a primary store too (or ES-as-DB: no FK/unique constraints) → dual-write + reindex logic |
| docker-compose for reviewers | 1 light container (~100 MB RAM) | JVM, ~1–2 GB RAM, slower start; + Postgres if kept as primary |
| Deploy with Vercel | Neon free tier, durable | Paid (AOSS, Elastic) or tiny sandbox (Bonsai) + still a DB for clients |
| Build time within 10–14 h | Lowest | +2–4 h (mappings, index lifecycle, dual write, two test fixtures) |
| "Production" story to tell | Credible up to ~millions of rows; clear migration path | Strongest at large scale / heavy relevance tuning |

## Verdict

ES/OpenSearch would win on relevance tooling (BM25, synonyms, highlighting) but costs a second
system, dual-write consistency, a heavy compose stack and a paid or fragile deploy — exactly the
"complexity vs simplicity" trade-off the brief says it grades. Postgres covers every required
behaviour with one service. We borrow the good ideas instead: a curated synonym map (D-005), email
tokenisation (D-006), RRF hybrid (D-003), `ts_headline` highlights.

**Keep the door open:** retrieval sits behind candidate-repository ports (D-014), so an
OpenSearch adapter could replace the lexical channel later without touching ranking or the API.

**Revisit if:** corpus > ~1M chunks or p95 search > 300 ms on Postgres; advisors need
per-field relevance tuning / analyzers we can't express in FTS; or the company already runs
Elastic/OpenSearch (then use it and drop the in-app concept map for its synonyms API).

[v500]: https://vercel.com/changelog/python-vercel-functions-bundle-size-limit-increased-to-500mb
[v5gb]: https://vercel.com/changelog/vercel-functions-can-now-be-up-to-5-gb-in-package-size
[aoss]: https://vercel.com/marketplace/aws/opensearch
[es]: https://www.elastic.co/pricing/serverless-search
[bonsai-h]: https://devcenter.heroku.com/articles/bonsai
[bonsai]: https://bonsai.io/pricing
[neon-v]: https://neon.com/docs/extensions/pgvector
[neon-x]: https://neon.tech/docs/reference/pg-extensions
[neon-c]: https://neon.com/docs/changelog/2026-10-02
