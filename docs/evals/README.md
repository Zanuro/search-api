# Evaluation reports

Every report is committed by the task that produced it and is never rewritten, so most files
here are history. The table below names the **current** report for each evaluation. Targets are
in [SCOPE.md](../SCOPE.md#quality-targets).

| Evaluation | Command | Current report | Result |
|---|---|---|---|
| Search ranking, golden set (18 queries) | `make eval` | [search-document-ceiling](2026-12-12-search-document-ceiling.md) (TASK-041) | 18/18 pass; document recall@5 1.00, MRR 0.97, client top-1 1.00 |
| Search ranking, held-out set (17 queries, never tuned on) | `make eval EVAL_DATASET=evals/datasets/search_heldout.json` | [search-heldout-document-ceiling](2026-12-12-search-heldout-document-ceiling.md) (TASK-041) | 15/17 pass; document recall@5 0.88, MRR 0.84 |
| Embedding models (21 configurations; golden, held-out and multilingual sets) | `make eval-embeddings` | [embeddings](2026-12-12-embeddings.md) (TASK-049) | keep bge-small; int8 `multilingual-e5-small` if multilingual is required ([D-073](../decision-log.md#d-073-keep-baaibge-small-en-v15-with-a-multilingual-requirement-switch-to-int8-multilingual-e5-small)) |
| Metric scorers on deliberately broken inputs | `make eval-scorers` | [scorers](2026-12-12-scorers.md) (TASK-026) | the fixed scorers catch all 8 planted faults (3/3 client, 5/5 amount) |
| Summary prompts and models on 12 unseen documents | `make eval-holdout` | [holdout](2026-12-12-holdout.md) (TASK-027) | all variants kept the required facts; the 20B model stays |
| Advisory LLM judge (never a gate) | `make eval-judge` | [judge](2026-12-12-judge.md) (TASK-025) | found a superseded payment amount in a summary |

TASK-048 reran both search evaluations on `main` at `def2aa7`, after every PRD 006 change. Apart
from the label, the reports matched the two current reports line for line, so no new file was
committed.

**Caveat.** The golden set guided the tuning of the concept map, the floor and the ceilings, so
it guards against regressions rather than proving the design generalises. The held-out set is
the fairer estimate. It still fails two queries: `identity documents` (the concept map matches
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
