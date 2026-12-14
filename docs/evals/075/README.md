# Search evaluation archive · 14 December 2026

**182 of 182 search cases passed**, up from 168 on the same fixtures.
The six earlier suites kept their rankings. The 14 additional passes came from
the two suites used to tune residence, income and competing document searches.
The [benchmark report](../075-results.md) explains the changes and their limits.

## Eight suites

Each suite name opens its fictional clients, documents, queries and expectations.
The result links open JSON with ranked fixture keys, checks and scores for each query.
The baseline is `ca21ae8`. The deployed revision is `6131af2`.

| Fixture | Baseline | Deployed | What the suite checks |
|---|---:|---:|---|
| [Golden](../../../evals/datasets/search_golden.json) | [18/18](golden.json) | [18/18](golden.json) | Assignment examples and core searches |
| [Previously held out](../../../evals/datasets/search_heldout.json) | [17/17](heldout.json) | [17/17](heldout.json) | Alternate wording on familiar records |
| [Extended](../../../evals/datasets/search_extended.json) | [40/40](extended.json) | [40/40](extended.json) | Client, document and mixed queries |
| [Relevance](../../../evals/datasets/search_relevance.json) | [20/20](relevance.json) | [20/20](relevance.json) | Missing and unrelated top-five results |
| [Independent portfolio](../../../evals/datasets/search_independent.json) | [38/38](independent.json) | [38/38](independent.json) | Separate fictional portfolio |
| [Follow-up portfolio](../../../evals/datasets/search_followup.json) | [24/24](followup.json) | [24/24](followup.json) | Dates, owners and financial records |
| [Paraphrases](../../../evals/datasets/search_paraphrases.json) | [7/12](paraphrases-baseline.json) | [12/12](paraphrases.json) | At least one relevant example in the first five |
| [Competing evidence](../../../evals/datasets/search_evidence.json) | [4/13](evidence-baseline.json) | [13/13](evidence.json) | All required hits, allowed extras and empty results |

A pass means the query met its own expectations. For example, the extended
suite passed 40/40 with document recall at five of 0.974. Some cases accept
any one of several records. These fixtures informed development, so the
pass rate cannot predict performance on new portfolios.

## Ranking experiments

The extra similarity cutoff applies only when a passage would add a new
document beside keyword hits. The [ranking decision](../../adr/0012-semantic-evidence.md)
explains why the other semantic matches keep the 0.67 cutoff.

| Variant | Paraphrases | Competing evidence | All cases run |
|---|---:|---:|---:|
| Original hybrid | [7/12](paraphrases-baseline.json) | [4/13](evidence-baseline.json) | 168/182 |
| Expanded phrases, original cutoff | [12/12](paraphrases.json) | [9/13](evidence-phrases.json) | 21/25 |
| Expanded phrases, 0.70 for extra hits | [12/12](paraphrases.json) | [12/13](evidence-hybrid-070.json) | 181/182 |
| Expanded phrases, 0.75 for extra hits | [12/12](paraphrases.json) | [13/13](evidence.json) | 182/182 |
| Expanded phrases, keyword only | [12/12](paraphrases.json) | [13/13](evidence-keyword.json) | 25/25 |

Only the two new suites ran in the phrase-only change and keyword comparisons.
The [earlier keyword comparison](../061-modes.md) covers a broader query mix.

## Hosted checks

Read-only requests to the shared demo used `limit=3`. Both smoke runs passed
eight checks. The values below are the rank of **Electricity bill March 2024**.
The four previously empty queries each returned three results after release.

| Query | Before | After |
|---|---:|---:|
| `address proof` | 2 | 2 |
| `electricity bill March 2024` | 1 | 1 |
| `proof of domicile` | No hits | 1 |
| `evidence of residence` | No hits | 1 |
| `verification of residency` | No hits | 1 |
| `residence verification` | No hits | 1 |

The hosted `proof of income` request returned three hits on both runs.
The pay stub recovery was measured on the [local fixture](../075-paraphrases.md).
The [reviewer example](../../examples.md#find-proof-of-address) requests three
hits because other bills can rank first.

## Reproduce and inspect the results

- [Replay all eight search suites](../075-results.md#reproduce) with Docker and uv.
  The two intermediate cutoff experiments were local trials. The table preserves their results.
- [Inspect warm latency and throughput](../075-scale.json) for each of the six
  combinations of corpus size and concurrency. The [scale report](../075-results.md#warm-search-latency)
  explains the 1,600 requests and pagination checks. Run `make benchmark` to repeat them.
- [Repeat the hosted smoke checks](../../deployment.md#try-the-reviewer-api) with a reviewer key.
  Shared records and rankings can change.
- [Browse the other evaluations](../README.md) for file imports, embedding models,
  summaries, scoring and judge comparisons.

### Verify the archive offline

The [run manifest](runs.json) maps 28 original runs to 13 distinct reports.
Runs that differed only by their label share a file. The manifest preserves
each original label and SHA-256 digest. The original label `after` refers to
the 0.70 experiment and `stronger` to the released 0.75 cutoff.

Run this from the repository root with Python 3 to verify every original report.

```sh
python3 - <<'PY'
import hashlib
import json
from pathlib import Path

root = Path("docs/evals/075")
runs = json.loads((root / "runs.json").read_text(encoding="utf-8"))
for run in runs:
    report = json.loads((root / run["report"]).read_text(encoding="utf-8"))
    report["label"] = run["label"]
    data = (json.dumps(report, indent=2, ensure_ascii=False) + "\n").encode()
    if hashlib.sha256(data).hexdigest() != run["sha256"]:
        raise SystemExit(f"Checksum mismatch for {run['label']}")
print(f"Verified {len(runs)} reports")
PY
```
