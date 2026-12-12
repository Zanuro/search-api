# Evaluation reports

Every report is committed by the task that produced it and is never rewritten, so most files
here are history. The table below names the **current** report for each evaluation. Targets are
in [SCOPE.md](../SCOPE.md#quality-targets).

| Evaluation | Command | Current report | Result |
|---|---|---|---|
| Independent portfolio | `make eval EVAL_DATASET=evals/datasets/search_independent.json` | [Protocol and failures](063-independent.md) | 26/38 hybrid, 27/38 keyword. Hybrid document recall@5 0.70 |
| Golden regression | `make eval` | [Golden](061-hybrid-golden.md) | 18/18, document recall@5 1.00 |
| Previously held out | `make eval EVAL_DATASET=evals/datasets/search_heldout.json` | [Held-out](061-hybrid-heldout.md) | 17/17, document recall@5 1.00 |
| Extended | `make eval EVAL_DATASET=evals/datasets/search_extended.json` | [Extended](061-hybrid-extended.md) | 40/40, document recall@5 0.97, client top-1 0.93 |
| Strict top five | `make eval EVAL_DATASET=evals/datasets/search_relevance.json` | [Strict](061-hybrid-relevance.md) | 20/20, precision 1.00, required recall 1.00 |
| Embedding models (21 configurations; golden, held-out and multilingual sets) | `make eval-embeddings` | [embeddings](2026-12-12-embeddings.md) (TASK-049) | keep bge-small; int8 `multilingual-e5-small` if multilingual is required ([D-073](../decision-log.md#d-073-keep-baaibge-small-en-v15-with-a-multilingual-requirement-switch-to-int8-multilingual-e5-small)) |
| Metric scorers on deliberately broken inputs | `make eval-scorers` | [scorers](2026-12-12-scorers.md) (TASK-026) | the fixed scorers catch all 8 planted faults (3/3 client, 5/5 amount) |
| Offline summary facts | `make eval-scorers` | [Current extractor](058-summaries.md) | 6/6, zero diagnostic flags |
| Summary prompts and models on 12 unseen documents | `make eval-holdout` | [holdout](2026-12-12-holdout.md) (TASK-027) | all variants kept the required facts; the 20B model stays |
| Advisory LLM judge (never a gate) | `make eval-judge` | [judge](2026-12-12-judge.md) (TASK-025) | found a superseded payment amount in a summary |
| Opus 5.5 judge on all three query sets (never a gate) | `make eval-judge EVAL_DATASET=…` | [judge-opus](2026-12-12-judge-opus.md) (TASK-050) | relevance / ranking: golden 1.94 / 1.72, held-out 1.71 / 1.65, extended 1.70 / 1.50; agreed with all 9 failures, found 16 lenient passes |

TASK-061 reran the default hybrid path on all four sets. The returned results and ordering
matched TASK-055. Metrics without eligible queries now show a dash. See the [checkpoint](061-modes.md).

The four earlier query sets have informed fixes. The independent portfolio was frozen before retrieval. Use fresh labels for a generalization test.
The strict set progressed from [10](052-relevance.md) to [13](053-relevance.md),
[18](054-relevance.md) and [20](055-relevance.md) passing cases. Previous Opus
grades apply to the earlier implementation. TASK-055 used deterministic scorers.

TASK-048 reran both search evaluations on `main` at `def2aa7`, after every PRD 006 change. Apart
from the label, the reports matched the two current reports line for line, so no new file was
committed.

TASK-050 reran golden and held-out on v0.4.0 (`78de604`). They again matched the TASK-041 reports
line for line. At the owner's request they are committed this time, as
[search-v040-golden](2026-12-12-search-v040-golden.md) and
[search-v040-heldout](2026-12-12-search-v040-heldout.md), so the v0.4.0 snapshot that the Opus
report reads has all three sets in one place; the TASK-041 reports stay the current entries above.

**Caveat.** The golden set guided the tuning of the concept map, the floor and the ceilings, so
it guards against regressions rather than proving the design generalises. The held-out and
extended sets are the fairer estimates; the extended set's seven failures are listed with
follow-ups in [its report](2026-12-12-search-v040-extended.md#failures-and-candidate-follow-ups).
The held-out set still fails two queries: `identity documents` (the concept map matches
whole words, so the plural misses) and `employee stock options` (the extra word `employee` becomes
required context, and the RSU grant letter does not contain it). See [D-072](../decision-log.md#d-072-concept-map-2026-12-122-short-purposes-guarded-by-evidence-filler-words-not-required-checked-on-held-out-queries).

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

Each `.md` report has a `.json` twin with the same results for diffing runs.
`2026-12-12-search-scorers.json` is the input of the scorer audit.
