# Search by year and document purpose

On a fresh fictional portfolio, the revised search passed **20 of 24 strict cases**.
The previous version passed nine. All five queries that should return nothing now do.
A 2023 filing query returned both 2023 returns and excluded the 2022 filing.
An owner-scoped residence query found the electricity bill and excluded the office lease.

## Fresh portfolio

The [dataset](../../evals/datasets/search_followup.json) contains eight clients, 18 documents
and 24 queries. Commit `95faee0` fixed the data and labels before implementation.
Commit `e3cf4b3` fixed the search code before the first run on these queries.
Both versions used the same deterministic [scorers](../models.md#how-the-numbers-were-scored),
fresh PostgreSQL databases, the local embedding model and no generated tags. Every
run was repeated, with identical JSON for each configuration.

| Metric | [Previous hybrid](065-before.md) | [Revised hybrid](065-followup.md) | [Revised keyword](065-keyword.md) |
|---|---:|---:|---:|
| All expectations met | 9/24 | 20/24 | 20/24 |
| Document recall@5, 17 queries | 0.765 | 0.922 | 0.824 |
| Precision among returned top five, 19 positive queries | 0.702 | 0.879 | 0.800 |
| Mean reciprocal rank | 0.754 | 0.868 | 0.684 |
| Empty when expected | 2/5 | 5/5 | 5/5 |

Strict checks require every labelled result in the first five and reject unrelated
hits. An explicitly allowed client may accompany its documents. The author knew the
application and the problem areas when designing the cases. No outside reviewer
labelled them. This small, targeted set cannot estimate production accuracy.

**Four hybrid misses remain.** `remuneration slips` retrieved two of three records.
`documents proving inheritance` missed the grant of probate. `pension statement 2024`
also returned a salary record from that year. An exact email lookup ranked the
right client first and included four extra clients with the same domain.
Keyword mode avoided the pension false positive but missed the employee stock award.

## Regression checks

The [previously independent portfolio](063-independent.md) guided these changes.
Its [replay](065-replay.md) rose from 26/38 to 36/38. Both remaining failures are
extra client matches for a shared surname. All 21 document cases passed.
The original 95 checks passed. Golden, extended and held-out reports reproduced
apart from the label. The [strict report](065-strict.md) changed one result list.
The optional sale document disappeared from `vineyard inheritance`.

## Reproduce

With local Docker and uv, run from the repository root. Set `EVAL_KEYWORD_ONLY=1`
and use a separate output directory for the keyword comparison. For the original
hybrid result, run the same command at `95faee0`, which has the new fixture and
the application code from `9a2c401`.

```sh
make setup
make eval EVAL_DATASET=evals/datasets/search_followup.json EVAL_OUT_DIR=build/followup
make eval EVAL_DATASET=evals/datasets/search_independent.json EVAL_OUT_DIR=build/replay
make benchmark
```

## Scale check

The [original benchmark](064-scale.md) now includes `2023 tax filing` at each
size. Only the 2023 return is allowed as a document hit. All 1,600 timed probes
passed, including 240 year-specific searches. Both pagination checks passed.
These are warm, in-process measurements on synthetic data. They exclude Vercel
startup, network time and writes. The mix changed since TASK-064. See the
[per-query data](065-scale.json).

| Documents | In flight | Successful | p95 ms | Year query p95 ms | Successful requests/s |
|---:|---:|---:|---:|---:|---:|
| 18 | 1 | 240/240 | 9.94 | 10.02 | 133.46 |
| 18 | 8 | 240/240 | 38.00 | 37.85 | 300.21 |
| 1,018 | 1 | 280/280 | 10.44 | 8.13 | 113.92 |
| 1,018 | 8 | 280/280 | 42.46 | 39.58 | 270.13 |
| 20,018 | 1 | 280/280 | 84.38 | 48.98 | 20.86 |
| 20,018 | 8 | 280/280 | 155.67 | 125.76 | 89.22 |
