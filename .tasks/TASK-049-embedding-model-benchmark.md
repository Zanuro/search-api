# Benchmark open-source embedding models, including multilingual ones

## Parent PRD
../.prds/006-audit-fixes.md

## Status
- [ ] Todo
- [ ] In Progress
- [x] Done

## What to build
Owner request 2026-12-12: check whether `BAAI/bge-small-en-v1.5` (384 dimensions, D-004/D-041) is the right
embedding model, with multilingual models in the comparison.

Build a repeatable benchmark (`make eval-embeddings`) that runs the existing search pipeline against a fresh
eval database once per model and writes one comparison report to `docs/evals/`. It changes no production
setting. Switching models is a separate, later decision.

Candidates: start from `TextEmbedding.list_supported_models()` in the pinned fastembed version and confirm
each is available before running it. Suggested set:
- English: `BAAI/bge-small-en-v1.5` (baseline), `BAAI/bge-base-en-v1.5`, `snowflake/snowflake-arctic-embed-s`
  or `-m`, `nomic-ai/nomic-embed-text-v1.5`, `sentence-transformers/all-MiniLM-L6-v2`.
- Multilingual: `intfloat/multilingual-e5-small` or `-large`,
  `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, and `BAAI/bge-m3` if fastembed supports it.
- Respect each model's query and passage prefixes (e5 `query:`/`passage:`, nomic `search_query:`). A model
  run without its prefixes is not a fair comparison.

Datasets:
- The golden set (`evals/datasets/search_golden.json`).
- TASK-046's held-out set.
- The search lab's adversarial queries, if committed.
- A new multilingual set (fictional, committed): Spanish, French, German and Romanian queries over the
  English golden documents (e.g. `comprobante de domicilio`, `justificatif de domicile`, `Gehaltsabrechnung`),
  plus a few non-English documents. Report the semantic channel separately as well. FTS (`english`) and the
  concept map are English-only, so multilingual gains come only from embeddings. Say so in the report.

Fairness: the 0.67 semantic floor (D-036) was tuned for bge-small. For each model, sweep the floor on the
golden set and report its best floor as well as its result at 0.67. Keep the RRF constant k=60.

Per model, report:
- recall@5, MRR and client top-1 per dataset, plus false positives on negative queries;
- query-embedding latency and per-chunk ingest latency (same CPU and thread count);
- vector dimension, model download size and peak RSS;
- whether it fits the Vercel function limit (500 MB uncompressed, see docs/deployment.md) and its
  cold-start load time;
- the licence.

The schema stores `vector(384)`. The benchmark may create the eval database with the model's dimension
(eval-only migration override or a parameterised column). Production migrations stay untouched.

End with a recommendation: keep, switch, or switch only with a multilingual requirement. Give a migration
sketch for a switch (new column or table, re-embed job, dimension, HNSW rebuild, floor re-tune) and its
cost on Vercel and Neon.

## Acceptance criteria
- [x] `make eval-embeddings` (opt-in, not in CI) runs every available candidate on a fresh eval database and writes `docs/evals/<date>-embeddings.md` plus `.json`; unavailable models are listed as skipped with the reason
- [x] The multilingual query set is committed (fictional data only) with expected document IDs
- [x] The report has the metrics table, a per-model floor sweep, latency, size, memory, licence and fits-Vercel columns, and a recommendation with a migration sketch
- [x] Pure parts (metric aggregation, floor sweep, report rendering) are unit-tested in `make test`; model downloads never run in the unit lane
- [x] A D-NNN entry records the outcome (keep or switch) with the numbers, superseding D-004/D-041 only if switching is chosen
- [x] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md`
- [x] Docs updated: `docs/development-history.md` entry; `docs/development.md` explains how to run the benchmark; `docs/walkthrough.md` gains the model-choice answer for panel questions
- [x] `make check && make test` green locally **and** `make docker-test` green
- [x] Diff conforms to `.agents/docs/review.md`

## Testing approach
- Red → green → refactor (`/tdd`) for the harness code. The benchmark run itself is the runtime verification: record the command and the headline numbers in the `Verified:` block.
- Follow `.agents/docs/task-verification-playbook.md`.

## Blocked by
- [ ] TASK-047 (the owner asked for this to run in parallel; it touches no production code)

## User stories addressed
- User stories #6 (matching is measured where it runs)
