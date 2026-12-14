# Evaluation reports

The [December 14 search archive](075/README.md) includes all eight suites,
[28 recorded runs](075/runs.json), [hosted checks](075/README.md#hosted-checks)
and [per-query scale timings](075-scale.json). See [how to replay the suites](075-results.md#reproduce).

Every report is committed by the task that produced it and is never rewritten, so most files
here are history. The table below names the **current** report for each evaluation. Targets are
in [SCOPE.md](../SCOPE.md#quality-targets).

| Evaluation | Command | Current report | Result |
|---|---|---|---|
| Residence and income | `make eval EVAL_DATASET=evals/datasets/search_evidence.json` | [Comparison and reproduction](075-results.md) | 12/12 paraphrases, 13/13 competing evidence and context checks |
| File imports | `make benchmark-imports` | [Sync vs queued](072-imports.md) | 108 local imports and seven live uploads across PDF, DOCX and TXT |
| Search at scale | `make benchmark` | [Timing and reproduction](075-results.md#warm-search-latency) | Up to 20,018 documents with one and eight concurrent requests |
| Follow-up portfolio | `make eval EVAL_DATASET=evals/datasets/search_followup.json` | [Replay](073-followup.md) | 24/24, hybrid document recall@5 1.00 |
| Previous independent portfolio | `make eval EVAL_DATASET=evals/datasets/search_independent.json` | [Replay](066-independent.md) | 38/38, hybrid document recall@5 1.00 |
| Golden regression | `make eval` | [Golden](066-golden.md) | 18/18, document recall@5 1.00 |
| Previously held out | `make eval EVAL_DATASET=evals/datasets/search_heldout.json` | [Held-out](061-hybrid-heldout.md) | 17/17, document recall@5 1.00 |
| Extended | `make eval EVAL_DATASET=evals/datasets/search_extended.json` | [Extended](061-hybrid-extended.md) | 40/40, document recall@5 0.97, client top-1 0.93 |
| Strict top five | `make eval EVAL_DATASET=evals/datasets/search_relevance.json` | [Strict](065-strict.md) | 20/20, precision 1.00, required recall 1.00 |
| Embedding models (21 configurations; golden, held-out and multilingual sets) | `make eval-embeddings` | [embeddings](2026-12-12-embeddings.md) (TASK-049) | keep bge-small; int8 `multilingual-e5-small` if multilingual is required ([D-073](../decision-log.md#d-073-keep-baaibge-small-en-v15-with-a-multilingual-requirement-switch-to-int8-multilingual-e5-small)) |
| Metric scorers on deliberately broken inputs | `make eval-scorers` | [scorers](2026-12-12-scorers.md) (TASK-026) | the fixed scorers catch all 8 planted faults (3/3 client, 5/5 amount) |
| Offline summary facts | `make eval-scorers` | [Current extractor](058-summaries.md) | 6/6, zero diagnostic flags |
| Local Qwen and Granite summaries | [Run with Ollama](069-local-summaries.md#how-to-reproduce) | [Local comparison](069-local-summaries.md) | 12 benchmark cases plus all 18 seed documents, with separate review flags |
| Summary prompts and models on 12 unseen documents | `make eval-holdout` | [holdout](2026-12-12-holdout.md) (TASK-027) | all variants kept the required facts; the 20B model stays |
| Advisory LLM judge (never a gate) | `make eval-judge` | [judge](2026-12-12-judge.md) (TASK-025) | found a superseded payment amount in a summary |
| Opus 5.5 judge on all three query sets (never a gate) | `make eval-judge EVAL_DATASET=…` | [judge-opus](2026-12-12-judge-opus.md) (TASK-050) | relevance / ranking: golden 1.94 / 1.72, held-out 1.71 / 1.65, extended 1.70 / 1.50; agreed with all 9 failures, found 16 lenient passes |

TASK-066 replayed all six sets after tightening exact client lookups. Four result
lists changed. See the [before and after results](../requirements-review.md#exact-client-lookups).

TASK-061 reran the default hybrid path on all four sets. The returned results and ordering
matched TASK-055. Metrics without eligible queries now show a dash. See the [checkpoint](061-modes.md).

The four earlier sets and the first independent portfolio informed fixes. TASK-065
froze a second portfolio before implementation. See [the comparison](065-results.md).
The strict set progressed from [10](052-relevance.md) to [13](053-relevance.md),
[18](054-relevance.md) and [20](055-relevance.md) passing cases. Previous Opus
grades apply to the earlier implementation. TASK-055 used deterministic scorers.

The older reports below describe earlier versions. TASK-048 measured 15/17 on
the held-out set. The [v0.4.0 reports](2026-12-12-search-v040-extended.md) predate
the later ranking fixes. See the [TASK-061 comparison](061-modes.md) for all 95 cases.

## How the golden metrics evolved

| Stage | Report | Recall@5 | MRR | Client top-1 | Pass |
|---|---|---:|---:|---:|---:|
| **Original baseline: keywords only, no concept map, no embeddings** | [search](2026-12-12-search.md) (TASK-009) | 0.17 | 0.56 | 0.86 | 11/18 |
| + concept map | [search-concept-map](2026-12-12-search-concept-map.md) (TASK-010) | 0.89 | 0.91 | 0.86 | 17/18 |
| + semantic channel and RRF | [search-hybrid](2026-12-12-search-hybrid.md) (TASK-011) | 1.00 | 0.97 | 1.00 | 18/18 |
| PRD 002 regression | [search-prd-002](2026-12-12-search-prd-002.md) (TASK-012) | 1.00 | 0.97 | 1.00 | 18/18 |
| Without and with Groq tags | [search-no-tags](2026-12-12-search-no-tags.md), [search-tags](2026-12-12-search-tags.md) (TASK-015) | 1.00 | 0.97 | 1.00 | 18/18 |
| Pagination, dataset v2, scale check | [search-pages](2026-12-12-search-pages.md) (TASK-028) | 1.00 | 0.97 | 1.00 | 18/18 |
| Client substrings at word starts | [search-word-starts](2026-12-12-search-word-starts.md) (TASK-038) | 1.00 | 0.97 | 1.00 | 18/18 |
| Concept-map gaps | [search-concept-map-gaps](2026-12-12-search-concept-map-gaps.md) (TASK-046) | 1.00 | 0.97 | 1.00 | 18/18 |
| Documents below identifier matches | [search-document-ceiling](2026-12-12-search-document-ceiling.md) (TASK-041) | 1.00 | 0.97 | 1.00 | 18/18 |

The held-out set went from 5/17 ([before](2026-12-12-search-heldout-before.md)) to 15/17
([after](2026-12-12-search-heldout-after.md)) when TASK-046 filled the concept-map gaps it
exposed. TASK-041 left it unchanged.

Where provided, the JSON files contain machine-readable results for comparing runs.
`2026-12-12-search-scorers.json` is the input of the scorer audit.
