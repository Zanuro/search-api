# A new portfolio for a first-pass evaluation

The four previous sets informed development. For this check we wrote a new
[fictional portfolio](../../evals/datasets/search_independent.json) without sampling the
API. Commit `a67132b` fixed all records, queries and labels before the first search.
The runtime matches `e4c563a`. No ranking changes were made in this experiment.

The data contains 10 clients and 20 documents. The 38 queries cover 12 client
lookups, 21 document requests and five unrelated requests. A test checks that queries,
email addresses and document bodies are disjoint from all five earlier search files.
This is a new corpus written with knowledge of the application. No external assessor
validated the labels. Treat these cases as regression data after using them for tuning.

## Results

| Measure | [Hybrid](063-hybrid.md) | [Keyword with purpose expansion](063-keyword.md) |
|---|---:|---:|
| All expectations met | 26/38 | 27/38 |
| Client top result correct | 12/12 | 12/12 |
| Correct empty responses | 5/5 | 5/5 |
| Document recall@5 | 0.698 | 0.603 |
| Mean reciprocal rank | 0.803 | 0.742 |
| Precision among returned top five | 0.778 | 0.758 |
| Required recall@5 across positive queries | 0.808 | 0.747 |

Every positive case specifies all required hits in the first five. An unrelated hit
fails the case even when the first result is right. Selected owner queries also allow
a matching client. The empty cases require no hits. See [scorers](../models.md#how-the-numbers-were-scored).

Hybrid retrieved more of the right documents, including two of three photo IDs.
It also returned a 2024 filing for `2025 tax filing` alongside the correct result.
That extra hit accounts for the one-case difference. Both modes fall below the
golden set’s 0.90 document recall reference on this stricter, different corpus.

## What to address first

- Preserve explicit years in document queries. A relevant document from the wrong
  year can mislead a reviewer. Check multi-year statements before enforcing a filter.
- Independent queries like `residential address proof` and `payroll slips` missed
  relevant records. Check paraphrases against distractors such as a commercial lease.
- Exact name and email matches can include a second family member as a fuzzy hit.
  Keep client IDs and names visible when reviewing results.

## Reproduce

Run from the root with Docker and the development environment available. Each mode
uses a new PostgreSQL database and the real local embedding model for ingestion.
No hosted credentials, LLM or network judge is required. Each mode ran twice and
produced identical JSON on both runs.

```sh
for keyword in 0 1; do
  make eval EVAL_DATASET=evals/datasets/search_independent.json \
    EVAL_LABEL="TASK-063 fresh portfolio" EVAL_KEYWORD_ONLY="$keyword" \
    EVAL_OUT_DIR="build/independent/$keyword"
done
```

Frozen dataset SHA-256 `9766263ee0457e3ea2760491408c7fdc668e010801385317ead3d9716c8c749f`.
