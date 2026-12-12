# Embedding model benchmark — 2026-12-12

Run by `make eval-embeddings`. Each model gets a fresh database per dataset (schema migrated with the model's own `vector(N)` in memory; production stays `vector(384)`), ingests the seed through the API and answers every query through `GET /search` — the same hybrid pipeline as production (lexical FTS + concept map + pgvector, RRF k=60). Only the embedding model, its documented prefixes and the semantic floor change.

Datasets: golden (`evals/datasets/search_golden.json`, 18 queries), held-out (`evals/datasets/search_heldout.json`, 17 queries), multilingual (`evals/datasets/search_multilingual.json`, 32 queries). The floor is swept on golden only; the others are reported at that floor and at the production 0.67, never tuned on. Full-text search (`english`) and the concept map are English-only, so any multilingual gain comes from the embeddings alone.

fastembed 0.9.1, 2 ONNX threads, Darwin arm64, 12 CPUs. Cells: recall@5 / MRR / client top-1 · passing queries. Negative FPs: negative queries that returned anything (golden / held-out / multilingual). Baseline: production configuration.

## Quality at each model's best golden floor

| Model | Floor | golden | held-out | multilingual | Negative FPs |
|---|---|---|---|---|---|
| BAAI/bge-small-en-v1.5 (production) | 0.67 | 1.00 / 0.97 / 1.00 · 18/18 | 0.88 / 0.84 / n/a · 15/17 | 0.23 / 0.32 / n/a · 14/32 | 0/0/0 |
| BAAI/bge-small-en-v1.5 (query instruction) | 0.67 | 1.00 / 0.97 / 1.00 · 18/18 | 0.88 / 0.84 / n/a · 15/17 | 0.15 / 0.27 / n/a · 12/32 | 0/0/0 |
| BAAI/bge-base-en-v1.5 | 0.45 | 0.97 / 0.96 / 0.86 · 18/18 | 0.92 / 0.88 / n/a · 16/17 | 0.47 / 0.52 / n/a · 19/32 | 0/0/3 |
| snowflake/snowflake-arctic-embed-xs | 0.65 | 1.00 / 0.97 / 1.00 · 18/18 | 0.88 / 0.84 / n/a · 15/17 | 0.10 / 0.21 / n/a · 10/32 | 0/0/0 |
| snowflake/snowflake-arctic-embed-s | 0.60 | 1.00 / 0.96 / 0.86 · 18/18 | 0.88 / 0.84 / n/a · 15/17 | 0.15 / 0.27 / n/a · 12/32 | 0/0/0 |
| snowflake/snowflake-arctic-embed-m | 0.35 | 1.00 / 0.94 / 1.00 · 18/18 | 0.88 / 0.84 / n/a · 15/17 | 0.17 / 0.27 / n/a · 12/32 | 0/0/0 |
| snowflake/snowflake-arctic-embed-m-long | 0.50 | 1.00 / 0.97 / 1.00 · 18/18 | 0.88 / 0.84 / n/a · 15/17 | 0.17 / 0.25 / n/a · 12/32 | 0/0/0 |
| sentence-transformers/all-MiniLM-L6-v2 | 0.40 | 1.00 / 0.97 / 1.00 · 18/18 | 0.91 / 0.91 / n/a · 16/17 | 0.12 / 0.25 / n/a · 10/32 | 0/0/1 |
| nomic-ai/nomic-embed-text-v1.5 | 0.65 | 1.00 / 0.93 / 0.86 · 18/18 | 0.88 / 0.84 / n/a · 15/17 | 0.19 / 0.30 / n/a · 13/32 | 0/0/0 |
| nomic-ai/nomic-embed-text-v1.5-Q | 0.65 | 1.00 / 0.93 / 0.86 · 18/18 | 0.88 / 0.84 / n/a · 15/17 | 0.19 / 0.32 / n/a · 13/32 | 0/0/0 |
| jinaai/jina-embeddings-v2-small-en | 0.80 | 1.00 / 0.93 / 0.86 · 18/18 | 0.88 / 0.84 / n/a · 15/17 | 0.19 / 0.33 / n/a · 13/32 | 0/0/2 |
| jinaai/jina-embeddings-v2-base-en | 0.75 | 0.97 / 0.90 / 0.86 · 18/18 | 0.91 / 0.91 / n/a · 16/17 | 0.33 / 0.41 / n/a · 14/32 | 0/0/4 |
| thenlper/gte-base | 0.80 | 0.97 / 0.96 / 0.86 · 18/18 | 0.94 / 0.94 / n/a · 16/17 | 0.42 / 0.54 / n/a · 19/32 | 0/0/3 |
| ibm-granite/granite-embedding-small-english-r2 | 0.75 | 0.94 / 0.96 / 0.86 · 18/18 | 0.92 / 0.88 / n/a · 16/17 | 0.49 / 0.50 / n/a · 18/32 | 0/0/4 |
| minishlab/potion-retrieval-32M | 0.65 | 1.00 / 0.94 / 1.00 · 18/18 | 0.81 / 0.78 / n/a · 14/17 | 0.10 / 0.21 / n/a · 10/32 | 0/0/0 |
| minishlab/potion-base-8M | 0.60 | 1.00 / 0.94 / 1.00 · 18/18 | 0.81 / 0.78 / n/a · 14/17 | 0.12 / 0.25 / n/a · 11/32 | 0/0/0 |
| sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 | 0.45 | 1.00 / 0.97 / 1.00 · 18/18 | 0.88 / 0.84 / n/a · 15/17 | 0.50 / 0.61 / n/a · 22/32 | 0/0/0 |
| minishlab/potion-multilingual-128M | 0.40 | 1.00 / 0.93 / 0.86 · 18/18 | 0.88 / 0.84 / n/a · 15/17 | 0.35 / 0.45 / n/a · 17/32 | 0/0/0 |
| intfloat/multilingual-e5-small (custom, fp32) | 0.80 | 0.97 / 0.96 / 0.86 · 18/18 | 0.94 / 0.94 / n/a · 16/17 | 0.66 / 0.62 / n/a · 24/32 | 0/0/1 |
| Xenova/multilingual-e5-small (custom, int8) | 0.80 | 0.97 / 0.96 / 0.86 · 18/18 | 0.92 / 0.94 / n/a · 16/17 | 0.68 / 0.63 / n/a · 25/32 | 0/0/1 |
| intfloat/multilingual-e5-large | 0.80 | 0.97 / 0.90 / 0.86 · 18/18 | 0.94 / 0.88 / n/a · 16/17 | 0.59 / 0.66 / n/a · 23/32 | 0/0/0 |

## Quality at the production floor 0.67

| Model | Floor | golden | held-out | multilingual | Negative FPs |
|---|---|---|---|---|---|
| BAAI/bge-small-en-v1.5 (production) | 0.67 | 1.00 / 0.97 / 1.00 · 18/18 | 0.88 / 0.84 / n/a · 15/17 | 0.23 / 0.32 / n/a · 14/32 | 0/0/0 |
| BAAI/bge-small-en-v1.5 (query instruction) | 0.67 | 1.00 / 0.97 / 1.00 · 18/18 | 0.88 / 0.84 / n/a · 15/17 | 0.15 / 0.27 / n/a · 12/32 | 0/0/0 |
| BAAI/bge-base-en-v1.5 | 0.67 | 0.89 / 0.88 / 1.00 · 17/18 | 0.81 / 0.78 / n/a · 14/17 | 0.10 / 0.21 / n/a · 10/32 | 0/0/0 |
| snowflake/snowflake-arctic-embed-xs | 0.67 | 1.00 / 0.94 / 1.00 · 18/18 | 0.88 / 0.84 / n/a · 15/17 | 0.10 / 0.21 / n/a · 10/32 | 0/0/0 |
| snowflake/snowflake-arctic-embed-s | 0.67 | 0.89 / 0.88 / 1.00 · 17/18 | 0.81 / 0.78 / n/a · 14/17 | 0.10 / 0.21 / n/a · 10/32 | 0/0/0 |
| snowflake/snowflake-arctic-embed-m | 0.67 | 0.89 / 0.88 / 1.00 · 17/18 | 0.81 / 0.78 / n/a · 14/17 | 0.10 / 0.21 / n/a · 10/32 | 0/0/0 |
| snowflake/snowflake-arctic-embed-m-long | 0.67 | 0.89 / 0.88 / 1.00 · 17/18 | 0.81 / 0.78 / n/a · 14/17 | 0.10 / 0.21 / n/a · 10/32 | 0/0/0 |
| sentence-transformers/all-MiniLM-L6-v2 | 0.67 | 0.89 / 0.88 / 1.00 · 17/18 | 0.81 / 0.78 / n/a · 14/17 | 0.10 / 0.21 / n/a · 10/32 | 0/0/0 |
| nomic-ai/nomic-embed-text-v1.5 | 0.67 | 1.00 / 0.93 / 0.86 · 18/18 | 0.88 / 0.84 / n/a · 15/17 | 0.15 / 0.29 / n/a · 12/32 | 0/0/0 |
| nomic-ai/nomic-embed-text-v1.5-Q | 0.67 | 0.89 / 0.91 / 1.00 · 17/18 | 0.88 / 0.84 / n/a · 15/17 | 0.12 / 0.25 / n/a · 11/32 | 0/0/0 |
| jinaai/jina-embeddings-v2-small-en | 0.67 | 1.00 / 0.95 / 0.86 · 16/18 | 0.94 / 0.94 / n/a · 16/17 | 0.32 / 0.45 / n/a · 15/32 | 1/0/4 |
| jinaai/jina-embeddings-v2-base-en | 0.67 | 1.00 / 0.95 / 0.86 · 15/18 | 0.94 / 0.94 / n/a · 16/17 | 0.33 / 0.44 / n/a · 14/32 | 1/0/4 |
| thenlper/gte-base | 0.67 | 1.00 / 0.94 / 0.86 · 15/18 | 0.94 / 0.94 / n/a · 16/17 | 0.51 / 0.57 / n/a · 19/32 | 1/0/4 |
| ibm-granite/granite-embedding-small-english-r2 | 0.67 | 1.00 / 0.94 / 0.86 · 16/18 | 0.94 / 0.91 / n/a · 16/17 | 0.56 / 0.54 / n/a · 19/32 | 1/0/4 |
| minishlab/potion-retrieval-32M | 0.67 | 0.89 / 0.88 / 1.00 · 17/18 | 0.81 / 0.78 / n/a · 14/17 | 0.10 / 0.21 / n/a · 10/32 | 0/0/0 |
| minishlab/potion-base-8M | 0.67 | 0.89 / 0.88 / 1.00 · 17/18 | 0.81 / 0.78 / n/a · 14/17 | 0.10 / 0.21 / n/a · 10/32 | 0/0/0 |
| sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 | 0.67 | 0.89 / 0.88 / 1.00 · 17/18 | 0.81 / 0.78 / n/a · 14/17 | 0.19 / 0.32 / n/a · 13/32 | 0/0/0 |
| minishlab/potion-multilingual-128M | 0.67 | 0.89 / 0.88 / 1.00 · 17/18 | 0.81 / 0.78 / n/a · 14/17 | 0.10 / 0.21 / n/a · 10/32 | 0/0/0 |
| intfloat/multilingual-e5-small (custom, fp32) | 0.67 | 1.00 / 0.94 / 0.86 · 16/18 | 0.94 / 0.94 / n/a · 16/17 | 0.85 / 0.73 / n/a · 25/32 | 1/0/4 |
| Xenova/multilingual-e5-small (custom, int8) | 0.67 | 1.00 / 0.94 / 0.86 · 16/18 | 0.94 / 0.94 / n/a · 16/17 | 0.84 / 0.72 / n/a · 26/32 | 1/0/4 |
| intfloat/multilingual-e5-large | 0.67 | 1.00 / 0.94 / 0.86 · 16/18 | 0.94 / 0.94 / n/a · 16/17 | 0.85 / 0.82 / n/a · 26/32 | 1/0/4 |

## Multilingual by query language

The full pipeline on the multilingual set at each model's best floor, by query language (`en` = English queries over the non-English documents). Cells: MRR · passing queries, negatives included.

| Model | es | fr | de | ro | en |
|---|---|---|---|---|---|
| BAAI/bge-small-en-v1.5 (production) | 0.17 · 2/7 | 0.20 · 2/6 | 0.33 · 3/7 | 0.33 · 3/7 | 0.60 · 4/5 |
| BAAI/bge-small-en-v1.5 (query instruction) | 0.17 · 2/7 | 0.20 · 2/6 | 0.33 · 3/7 | 0.33 · 3/7 | 0.30 · 2/5 |
| BAAI/bge-base-en-v1.5 | 0.50 · 4/7 | 0.45 · 4/6 | 0.33 · 2/7 | 0.72 · 5/7 | 0.60 · 4/5 |
| snowflake/snowflake-arctic-embed-xs | 0.17 · 2/7 | 0.20 · 2/6 | 0.33 · 3/7 | 0.33 · 3/7 | 0.00 · 0/5 |
| snowflake/snowflake-arctic-embed-s | 0.17 · 2/7 | 0.20 · 2/6 | 0.33 · 3/7 | 0.33 · 3/7 | 0.30 · 2/5 |
| snowflake/snowflake-arctic-embed-m | 0.17 · 2/7 | 0.20 · 2/6 | 0.33 · 3/7 | 0.33 · 3/7 | 0.30 · 2/5 |
| snowflake/snowflake-arctic-embed-m-long | 0.17 · 2/7 | 0.20 · 2/6 | 0.33 · 3/7 | 0.33 · 3/7 | 0.20 · 2/5 |
| sentence-transformers/all-MiniLM-L6-v2 | 0.17 · 2/7 | 0.20 · 1/6 | 0.33 · 3/7 | 0.33 · 3/7 | 0.20 · 1/5 |
| nomic-ai/nomic-embed-text-v1.5 | 0.17 · 2/7 | 0.20 · 2/6 | 0.33 · 3/7 | 0.33 · 3/7 | 0.50 · 3/5 |
| nomic-ai/nomic-embed-text-v1.5-Q | 0.17 · 2/7 | 0.20 · 2/6 | 0.33 · 3/7 | 0.33 · 3/7 | 0.60 · 3/5 |
| jinaai/jina-embeddings-v2-small-en | 0.21 · 3/7 | 0.20 · 1/6 | 0.33 · 3/7 | 0.58 · 4/7 | 0.30 · 2/5 |
| jinaai/jina-embeddings-v2-base-en | 0.27 · 2/7 | 0.30 · 2/6 | 0.33 · 2/7 | 0.58 · 4/7 | 0.60 · 4/5 |
| thenlper/gte-base | 0.50 · 4/7 | 0.40 · 3/6 | 0.33 · 3/7 | 0.75 · 5/7 | 0.70 · 4/5 |
| ibm-granite/granite-embedding-small-english-r2 | 0.39 · 3/7 | 0.44 · 3/6 | 0.47 · 4/7 | 0.51 · 4/7 | 0.70 · 4/5 |
| minishlab/potion-retrieval-32M | 0.17 · 2/7 | 0.20 · 2/6 | 0.33 · 3/7 | 0.33 · 3/7 | 0.00 · 0/5 |
| minishlab/potion-base-8M | 0.17 · 2/7 | 0.20 · 2/6 | 0.33 · 3/7 | 0.33 · 3/7 | 0.20 · 1/5 |
| sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 | 0.75 · 6/7 | 0.60 · 4/6 | 0.83 · 6/7 | 0.33 · 3/7 | 0.50 · 3/5 |
| minishlab/potion-multilingual-128M | 0.67 · 5/7 | 0.20 · 2/6 | 0.33 · 3/7 | 0.33 · 3/7 | 0.70 · 4/5 |
| intfloat/multilingual-e5-small (custom, fp32) | 0.79 · 6/7 | 0.63 · 6/6 | 0.50 · 4/7 | 0.58 · 4/7 | 0.60 · 4/5 |
| Xenova/multilingual-e5-small (custom, int8) | 0.81 · 7/7 | 0.65 · 6/6 | 0.50 · 4/7 | 0.58 · 4/7 | 0.60 · 4/5 |
| intfloat/multilingual-e5-large | 1.00 · 7/7 | 0.80 · 5/6 | 0.33 · 3/7 | 0.50 · 4/7 | 0.70 · 4/5 |

## Semantic channel only

Document and negative queries ranked by the nearest passages alone (at or above the model's best floor). Cells: recall@5 / MRR.

| Model | Floor | golden | held-out | multilingual | Negative FPs |
|---|---|---|---|---|---|
| BAAI/bge-small-en-v1.5 (production) | 0.67 | 0.37 / 0.44 | 0.19 / 0.19 | 0.23 / 0.32 | 0/0/0 |
| BAAI/bge-small-en-v1.5 (query instruction) | 0.67 | 0.28 / 0.33 | 0.19 / 0.19 | 0.15 / 0.27 | 0/0/0 |
| BAAI/bge-base-en-v1.5 | 0.45 | 0.81 / 0.87 | 0.84 / 0.77 | 0.51 / 0.54 | 0/1/3 |
| snowflake/snowflake-arctic-embed-xs | 0.65 | 0.17 / 0.22 | 0.19 / 0.19 | 0.03 / 0.07 | 0/0/0 |
| snowflake/snowflake-arctic-embed-s | 0.60 | 0.33 / 0.44 | 0.25 / 0.25 | 0.14 / 0.23 | 0/0/0 |
| snowflake/snowflake-arctic-embed-m | 0.35 | 0.11 / 0.11 | 0.22 / 0.25 | 0.12 / 0.12 | 0/0/0 |
| snowflake/snowflake-arctic-embed-m-long | 0.50 | 0.17 / 0.22 | 0.19 / 0.19 | 0.15 / 0.18 | 0/0/0 |
| sentence-transformers/all-MiniLM-L6-v2 | 0.40 | 0.43 / 0.56 | 0.28 / 0.38 | 0.15 / 0.29 | 0/0/1 |
| nomic-ai/nomic-embed-text-v1.5 | 0.65 | 0.28 / 0.33 | 0.19 / 0.19 | 0.19 / 0.30 | 0/0/0 |
| nomic-ai/nomic-embed-text-v1.5-Q | 0.65 | 0.28 / 0.33 | 0.22 / 0.25 | 0.17 / 0.29 | 0/0/0 |
| jinaai/jina-embeddings-v2-small-en | 0.80 | 0.31 / 0.44 | 0.25 / 0.25 | 0.22 / 0.35 | 0/0/2 |
| jinaai/jina-embeddings-v2-base-en | 0.75 | 0.48 / 0.67 | 0.47 / 0.53 | 0.33 / 0.41 | 0/0/4 |
| thenlper/gte-base | 0.80 | 0.75 / 0.78 | 0.69 / 0.68 | 0.46 / 0.57 | 0/1/3 |
| ibm-granite/granite-embedding-small-english-r2 | 0.75 | 0.60 / 0.70 | 0.81 / 0.69 | 0.52 / 0.51 | 0/1/4 |
| minishlab/potion-retrieval-32M | 0.65 | 0.11 / 0.11 | 0.00 / 0.00 | 0.00 / 0.00 | 0/0/0 |
| minishlab/potion-base-8M | 0.60 | 0.11 / 0.11 | 0.12 / 0.12 | 0.05 / 0.11 | 0/0/0 |
| sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 | 0.45 | 0.33 / 0.44 | 0.19 / 0.19 | 0.49 / 0.54 | 0/0/0 |
| minishlab/potion-multilingual-128M | 0.40 | 0.30 / 0.44 | 0.25 / 0.25 | 0.35 / 0.41 | 0/0/0 |
| intfloat/multilingual-e5-small (custom, fp32) | 0.80 | 0.72 / 0.92 | 0.80 / 0.80 | 0.69 / 0.66 | 0/0/1 |
| Xenova/multilingual-e5-small (custom, int8) | 0.80 | 0.72 / 0.92 | 0.80 / 0.73 | 0.71 / 0.66 | 0/0/1 |
| intfloat/multilingual-e5-large | 0.80 | 0.64 / 0.78 | 0.45 / 0.50 | 0.63 / 0.70 | 0/0/0 |

## Cost

Fits Vercel: 198 MB of dependencies (measured bundle minus the bge-small snapshot, `docs/deployment.md`) plus the model files, against 500 MB uncompressed. Cold load: model constructor in a fresh process, files already on local disk. Model files: the weights and tokenizer files the model loads. Peak RSS of the worker process, its RSS before the model loaded in brackets. Latency: median uncached query embedding and passage time per chunk (title + up to 200 words) during ingest.

| Model | Dim | Model files MB | Fits Vercel (bundle) | Cold load s | Peak RSS MB (before) | Query ms | Per chunk ms | Licence | Prefixes (query / passage) |
|---|---|---|---|---|---|---|---|---|---|
| BAAI/bge-small-en-v1.5 (production) | 384 | 67 | yes (266 MB) | 0.18 | 363 (86) | 2.5 | 11.5 | mit | none |
| BAAI/bge-small-en-v1.5 (query instruction) | 384 | 67 | yes (266 MB) | 0.17 | 336 (86) | 4.5 | 11.7 | mit | `Represent this sentence for searching relevant passages:` / `—` |
| BAAI/bge-base-en-v1.5 | 768 | 219 | yes (417 MB) | 0.34 | 998 (86) | 14.4 | 38.8 | mit | `Represent this sentence for searching relevant passages:` / `—` |
| snowflake/snowflake-arctic-embed-xs | 384 | 91 | yes (290 MB) | 0.17 | 315 (87) | 2.4 | 5.9 | apache-2.0 | `Represent this sentence for searching relevant passages:` / `—` |
| snowflake/snowflake-arctic-embed-s | 384 | 134 | yes (332 MB) | 0.21 | 370 (86) | 4.5 | 11.5 | apache-2.0 | `Represent this sentence for searching relevant passages:` / `—` |
| snowflake/snowflake-arctic-embed-m | 768 | 437 | no (635 MB) | 0.35 | 839 (86) | 14.5 | 38.9 | apache-2.0 | `Represent this sentence for searching relevant passages:` / `—` |
| snowflake/snowflake-arctic-embed-m-long | 768 | 548 | no (747 MB) | 0.49 | 1004 (88) | 19.4 | 51.9 | apache-2.0 | `Represent this sentence for searching relevant passages:` / `—` |
| sentence-transformers/all-MiniLM-L6-v2 | 384 | 91 | yes (290 MB) | 0.17 | 325 (87) | 1.4 | 5.9 | apache-2.0 | none |
| nomic-ai/nomic-embed-text-v1.5 | 768 | 548 | no (746 MB) | 0.45 | 943 (86) | 14.6 | 56.1 | apache-2.0 | `search_query:` / `search_document:` |
| nomic-ai/nomic-embed-text-v1.5-Q | 768 | 138 | yes (336 MB) | 0.28 | 402 (87) | 5.6 | 20.4 | apache-2.0 | `search_query:` / `search_document:` |
| jinaai/jina-embeddings-v2-small-en | 512 | 131 | yes (329 MB) | 0.19 | 426 (86) | 1.8 | 8.3 | apache-2.0 | none |
| jinaai/jina-embeddings-v2-base-en | 768 | 548 | no (747 MB) | 0.45 | 996 (86) | 9.8 | 50.7 | apache-2.0 | none |
| thenlper/gte-base | 768 | 437 | no (635 MB) | 0.35 | 834 (87) | 7.7 | 39.1 | mit | none |
| ibm-granite/granite-embedding-small-english-r2 | 384 | 197 | yes (396 MB) | 0.36 | 293 (86) | 3.4 | 16.3 | apache-2.0 | none |
| minishlab/potion-retrieval-32M | 512 | 131 | yes (329 MB) | 0.17 | 288 (86) | 0.1 | 0.2 | mit | none |
| minishlab/potion-base-8M | 256 | 31 | yes (229 MB) | 0.13 | 174 (86) | 0.1 | 0.2 | mit | none |
| sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 | 384 | 252 | yes (451 MB) | 0.47 | 954 (86) | 2.6 | 12.7 | apache-2.0 | none |
| minishlab/potion-multilingual-128M | 256 | 531 | no (729 MB) | 0.88 | 1480 (87) | 0.1 | 0.3 | mit | none |
| intfloat/multilingual-e5-small (custom, fp32) | 384 | 487 | no (686 MB) | 0.60 | 1246 (87) | 3.4 | 12.8 | mit | `query:` / `passage:` |
| Xenova/multilingual-e5-small (custom, int8) | 384 | 135 | yes (334 MB) | 0.42 | 736 (86) | 1.7 | 6.0 | mit | `query:` / `passage:` |
| intfloat/multilingual-e5-large | 1024 | 2253 | no (2451 MB) | 2.76 | 1707 (86) | 35.8 | 149.3 | mit | `query:` / `passage:` |

## Floor sweep (golden)

Passing queries · MRR per floor; the chosen floor in bold (most passing, then fewest false positives, then MRR, then recall; ties → the middle floor).

| Model | 0.30 | 0.35 | 0.40 | 0.45 | 0.50 | 0.55 | 0.60 | 0.65 | 0.67 | 0.70 | 0.75 | 0.80 | 0.85 | 0.90 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BAAI/bge-small-en-v1.5 (production) | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.95 | 17·0.96 | 18·0.96 | 18·0.92 | 18·0.97 | **18·0.97** | 18·0.94 | 18·0.94 | 17·0.88 | 17·0.88 | 17·0.88 |
| BAAI/bge-small-en-v1.5 (query instruction) | 16·0.94 | 16·0.94 | 16·0.95 | 17·0.96 | 17·0.96 | 18·0.92 | 18·0.93 | 18·0.97 | **18·0.97** | 18·0.94 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 |
| BAAI/bge-base-en-v1.5 | 15·0.95 | 15·0.95 | 15·0.96 | **18·0.96** | 18·0.90 | 18·0.93 | 18·0.93 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 |
| snowflake/snowflake-arctic-embed-xs | 16·0.94 | 16·0.94 | 16·0.95 | 16·0.95 | 17·0.92 | 18·0.93 | 18·0.93 | **18·0.97** | 18·0.94 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 |
| snowflake/snowflake-arctic-embed-s | 15·0.94 | 15·0.94 | 15·0.94 | 15·0.95 | 17·0.95 | 18·0.93 | **18·0.96** | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 |
| snowflake/snowflake-arctic-embed-m | 18·0.94 | **18·0.94** | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 |
| snowflake/snowflake-arctic-embed-m-long | 15·0.95 | 17·0.89 | 18·0.90 | 18·0.93 | **18·0.97** | 18·0.94 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 |
| sentence-transformers/all-MiniLM-L6-v2 | 18·0.93 | 18·0.97 | **18·0.97** | 18·0.97 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 |
| nomic-ai/nomic-embed-text-v1.5 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.95 | 16·0.96 | 18·0.93 | 18·0.93 | **18·0.93** | 18·0.93 | 17·0.91 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 |
| nomic-ai/nomic-embed-text-v1.5-Q | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.95 | 16·0.96 | 18·0.93 | 18·0.93 | **18·0.93** | 17·0.91 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 |
| jinaai/jina-embeddings-v2-small-en | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.95 | 16·0.95 | 18·0.90 | **18·0.93** | 17·0.88 | 17·0.88 |
| jinaai/jina-embeddings-v2-base-en | 15·0.94 | 15·0.94 | 15·0.94 | 15·0.94 | 15·0.94 | 15·0.94 | 15·0.94 | 15·0.95 | 15·0.95 | 17·0.95 | **18·0.90** | 17·0.91 | 17·0.88 | 17·0.88 |
| thenlper/gte-base | 15·0.94 | 15·0.94 | 15·0.94 | 15·0.94 | 15·0.94 | 15·0.94 | 15·0.94 | 15·0.94 | 15·0.94 | 15·0.94 | 16·0.95 | **18·0.96** | 17·0.84 | 17·0.88 |
| ibm-granite/granite-embedding-small-english-r2 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.95 | **18·0.96** | 18·0.92 | 18·0.94 | 17·0.88 |
| minishlab/potion-retrieval-32M | 18·0.93 | 18·0.93 | 18·0.93 | 18·0.93 | 18·0.90 | 18·0.90 | 18·0.94 | **18·0.94** | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 |
| minishlab/potion-base-8M | 18·0.93 | 18·0.93 | 18·0.93 | 18·0.93 | 18·0.93 | 18·0.94 | **18·0.94** | 18·0.94 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 |
| sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 | 18·0.92 | 18·0.93 | 18·0.93 | **18·0.97** | 17·0.91 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 |
| minishlab/potion-multilingual-128M | 18·0.92 | 18·0.93 | **18·0.93** | 18·0.93 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 | 17·0.88 |
| intfloat/multilingual-e5-small (custom, fp32) | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.95 | **18·0.96** | 17·0.91 | 17·0.88 |
| Xenova/multilingual-e5-small (custom, int8) | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.95 | **18·0.96** | 17·0.91 | 17·0.88 |
| intfloat/multilingual-e5-large | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.94 | 16·0.95 | **18·0.90** | 17·0.91 | 17·0.88 |

## Skipped and failed

- `BAAI/bge-base-en`: superseded by the v1.5 model of the same family, which runs
- `BAAI/bge-large-en-v1.5`: above the 0.6 GB base-size cap of this run (1.2 GB)
- `BAAI/bge-small-en`: superseded by the v1.5 model of the same family, which runs
- `BAAI/bge-small-zh-v1.5`: Chinese only
- `mixedbread-ai/mxbai-embed-large-v1`: above the 0.6 GB base-size cap of this run (0.64 GB)
- `snowflake/snowflake-arctic-embed-l`: above the 0.6 GB base-size cap of this run (1.02 GB)
- `jinaai/jina-clip-v1`: text tower of an image-text model
- `Qdrant/constella-zero`: query-side only: documents need stella-en-400M-v5-doc (1.75 GB)
- `Qdrant/stella-en-400M-v5-doc-onnx`: document side only, 1.75 GB
- `Qdrant/clip-ViT-B-32-text`: text tower of an image-text model (77 tokens)
- `google/siglip2-base-patch16-224`: text tower of an image-text model (64 tokens)
- `jinaai/jina-embeddings-v2-base-de`: German-English only
- `jinaai/jina-embeddings-v2-base-code`: code search model
- `jinaai/jina-embeddings-v2-base-zh`: Chinese-English only
- `jinaai/jina-embeddings-v2-base-es`: Spanish-English only
- `thenlper/gte-large`: above the 0.6 GB base-size cap of this run (1.2 GB)
- `Qdrant/constella-nano`: query-side only: documents need stella-en-400M-v5-doc (1.75 GB)
- `nomic-ai/nomic-embed-text-v1`: superseded by the v1.5 model of the same family, which runs
- `sentence-transformers/paraphrase-multilingual-mpnet-base-v2`: above the 0.6 GB base-size cap of this run (1.0 GB)
- `jinaai/jina-embeddings-v3`: non-commercial licence (cc-by-nc-4.0), 2.29 GB
- `google/embeddinggemma-300m`: Gemma licence terms, 1.24 GB
- `Qwen/Qwen3-Embedding-0.6B`: above the 0.6 GB base-size cap of this run (2.38 GB)
- `Qwen/Qwen3-Embedding-0.6B-Q`: above the 0.6 GB base-size cap of this run (1.12 GB)
- `BAAI/bge-m3`: not in fastembed 0.9.1 list_supported_models()

## Recommendation

**Keep** `BAAI/bge-small-en-v1.5 (production)`.

With a multilingual requirement: switch to `Xenova/multilingual-e5-small (custom, int8)`.

Rule: a switch needs a model that fits Vercel, passes as many golden queries, adds no negative false positives and gains at least 0.1 held-out MRR, each model at its best floor. The datasets are small (17 to 32 queries): one query moving is noise, which is why the bar is about two.

- Baseline at its best floor 0.67: 18/18 golden queries pass (client top-1 1.00), held-out MRR 0.84, multilingual MRR 0.32.
- Best multilingual MRR overall: intfloat/multilingual-e5-large 0.66 (does not fit Vercel, 2451 MB bundle).
- Xenova/multilingual-e5-small (custom, int8): 18/18 golden queries pass (client top-1 0.86), held-out MRR 0.94, multilingual MRR 0.63.

## Migration sketch

For `Xenova/multilingual-e5-small (custom, int8)` (384 dimensions, 135 MB, best floor 0.80):

1. Same `vector(384)` column: deploy the new model, then re-embed every chunk with `make reindex` (`search_api.reindex`). Until it finishes, queries and passages come from different models — do it in a maintenance window or into a shadow table.
- Settings: model name, prefixes and dimension together (today `MODEL` and the 384 check in `embeddings/fastembed.py`, the Fake's 384 and the migration).
- Floor: set `SEMANTIC_FLOOR` to 0.80, then `make eval` on the golden, held-out and multilingual sets before merging.
- Vercel: 334 MB bundle of 500 MB (fits); cold load 0.42 s locally vs 0.18 s for the baseline; peak RSS 736 MB.
- Neon: 1536 bytes per chunk vector (154 MB per 100k chunks before the HNSW index, which roughly doubles it); the demo corpus has about 20 chunks. Re-embedding costs about 6 ms of CPU per chunk.
