# Residence and income search

The five missing paraphrases now retrieve relevant records. All **157 existing
checks** kept their reported top results and scores on the six original sets.
These are regression results on fictional portfolios used to tune the search.

| Check | Before | Revised |
|---|---|---|
| [Paraphrases](../../evals/datasets/search_paraphrases.json) | [7/12](075-paraphrases-before.md) | [12/12](075-paraphrases.md) |
| [Competing evidence, years and owners](../../evals/datasets/search_evidence.json) | [4/13](075-evidence-before.md) | [13/13](075-evidence.md) |
| Precision among the first five hits on ten exhaustively labelled positive queries | 0.475 | 1.000 |
| Required recall at five on those queries | 0.400 | 1.000 |
| Correctly empty searches | 2/3 | 3/3 |

The first set recreates known misses. The second includes multiple legitimate
bills, a mailing policy, a residence permit and three payroll formats. It requires
all specified matches and rejects extra hits, allowing an owner alongside their
documents where indicated. Both sets were committed at `ca21ae8` before the code
changes. Their results guided tuning. They cannot estimate accuracy on unseen data.

## Which changes helped?

| Variant | Paraphrases | Competing evidence |
|---|---:|---:|
| Original hybrid | 7/12 | 4/13 |
| Expanded phrases, original 0.67 cutoff | 12/12 | 9/13 |
| Expanded phrases, 0.70 for additional semantic hits | 12/12 | 12/13 |
| Expanded phrases, 0.75 for additional semantic hits | 12/12 | 13/13 |
| Expanded phrases, keyword mode | 12/12 | 13/13 |

Explicit residence phrases recovered the utility bills. Sharing wage evidence
recovered a pay stub for `proof of income`. With the original cutoff, a mailing
policy still matched `address proof`. At 0.70, a residence permit still ranked
ahead of the owner's water bill. [ADR 0012](../adr/0012-semantic-evidence.md)
explains when 0.75 applies. Both threshold changes preserved the reported top
lists on the six existing sets. Keyword mode also worked on these two narrow
sets. The [broader comparison](061-modes.md) shows why hybrid remains the default.

## Shared demo

The read-only hosted check found **Electricity bill March 2024** second behind
another bill. With `limit=1` the example omitted the seeded hit. With `limit=3`
it was visible. The competing-bill case reproduces this ordering locally.
Searching `electricity bill March 2024` placed it first in both checks.
Order can change on the shared deployment. No fixture receives a ranking bonus.

## Warm search latency

All 1,600 timed requests and both pagination checks passed on disposable
PostgreSQL. These measurements include in-process HTTP, ranking and database
work on a warm local model. They exclude Vercel startup and internet latency.
The [raw timings](075-scale.json) include each query. This run measures the
revised code only, so it cannot establish a speedup.

| Documents | In flight | Successful | p95 across queries | p95 for `address proof` |
|---:|---:|---:|---:|---:|
| 18 | 1 | 240/240 | 4.92 ms | 3.44 ms |
| 18 | 8 | 240/240 | 22.19 ms | 15.75 ms |
| 1,018 | 1 | 280/280 | 9.18 ms | 6.69 ms |
| 1,018 | 8 | 280/280 | 37.54 ms | 31.37 ms |
| 20,018 | 1 | 280/280 | 86.36 ms | 34.70 ms |
| 20,018 | 8 | 280/280 | 122.55 ms | 63.68 ms |

## Reproduce

Run these commands from the repository root with Docker and uv. Use the same
commands at `ca21ae8` for the baseline. Each run seeds a fresh database and uses
the local BGE Small model without generated tags. For keyword mode, set
`EVAL_KEYWORD_ONLY=1` and use a separate output directory.

```sh
for suite in paraphrases evidence golden heldout extended relevance independent followup
do
  make eval EVAL_DATASET="evals/datasets/search_$suite.json" \
    EVAL_OUT_DIR="build/replay/$suite"
done
make benchmark
```
