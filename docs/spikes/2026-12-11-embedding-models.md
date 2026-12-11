# Spike 2026-12-11 — can a small local embedding model do "address proof → utility bill"?

**Question.** The brief's example says `address proof` must return documents containing
`utility bill`. Is a small local ONNX embedding model (fastembed, no API key, fits docker-compose
and ideally Vercel) enough on its own?

**Setup.** 9 toy wealth/KYC documents (two utility bills, bank statement, passport, lease, tax
return, portfolio review, KYC questionnaire, meeting notes), 5 queries, cosine similarity,
`query_embed` vs `passage_embed`. Scripts: [`scripts/spikes/`](../../scripts/spikes/)
(`uv run --with fastembed python scripts/spikes/embedding_models.py <model>...`).

## Result 1 — vectors alone: top-4 for `address proof`

| Model (size) | Top-4 (score) | Utility bills in top-4 |
|---|---|---|
| BAAI/bge-small-en-v1.5 (67 MB, 384-d) | lease .59, utility2 .58, passport .57, tax .50 | 1 of 2 |
| BAAI/bge-base-en-v1.5 (210 MB, 768-d) | bank .53, passport .52, tax .51, lease .50 | 0 |
| snowflake-arctic-embed-s (130 MB) | meeting .69, lease .67, utility2 .67, passport .65 | 1 |
| snowflake-arctic-embed-m (430 MB) | kyc .75, meeting .73, passport .70, portfolio .68 | 0 |
| granite-embedding-small-english-r2 (180 MB) | bank .79, passport .78, lease .77, tax .75 | 0 |
| thenlper/gte-base (440 MB) | lease .80, passport .79, bank .78, utility2 .77 | 1 |
| sentence-transformers/all-MiniLM-L6-v2 (90 MB) | lease .28, passport .12, bank .09 | 0 |
| minishlab/potion-retrieval-32M (static) | bank .18, utility2 .16, passport .08, lease .08 | 1 |

Scores are tightly bunched (a 0.02–0.05 spread) and bigger models are **not** better here. All
models do fine on "easy" semantic queries (`estate planning` → meeting notes, `identity document`
→ passport). The link *proof of address ⇄ utility bill* is **domain (KYC) knowledge**, not
general semantic similarity.

## Result 2 — helping the vectors (bge-small)

| Approach | `address proof` top-4 |
|---|---|
| A. Query expansion with a concept map (`address proof utility bill bank statement lease…`) | lease .73, utility2 .69, utility .64, tax .62 |
| B. LLM-style enrichment at ingest (`Document type: utility bill. Useful as: proof of address`) | lease .72, utility2 .68, bank .61, passport .61 |

Both help, but vectors still dilute long content; neither puts *both* utility bills on top.
A **lexical channel over the expanded query** (`utility bill` as a phrase in full-text search) hits
both utility bills exactly.

## Conclusions → decisions

- Hybrid search: lexical (Postgres FTS + curated wealth/KYC concept map) **plus** semantic (vectors),
  fused with reciprocal rank fusion → D-003, D-005.
- Model: `BAAI/bge-small-en-v1.5` — best of the cheap models, 67 MB quantized ONNX, 384-d →
  D-004. Bigger models cost size (Vercel bundle) without helping the target case.
- Optional LLM enrichment at ingest (doc type + purposes) feeds the lexical channel → D-009.
- Search quality is measured by a golden query set (`evals/datasets/search_golden.json`,
  `make eval`) rather than eyeballed → D-015.

## Size notes (for Vercel, D-016)

fastembed install ≈ 148 MB site-packages (onnxruntime 80 MB, numpy 22 MB, PIL 12 MB,
tokenizers 10 MB) + model cache ≈ 67 MB (bge-small-Q). Close to a 250 MB serverless bundle limit →
verified in TASK-017 before the deploy work.
