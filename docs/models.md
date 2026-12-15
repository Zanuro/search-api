# Models tested

Every model this project ran, in one place. The numbers come from the linked reports; this page
adds no new measurement. Search uses `BAAI/bge-small-en-v1.5` in both environments.
Uploads can use Qwen3 4B locally or Groq `openai/gpt-oss-20b` when hosted.
Both fall back to sentence selection. `claude-opus-5-5` only judges offline evaluations.

## Embeddings

Source: [embedding benchmark](evals/2026-12-12-embeddings.md) (TASK-049),
[D-073](decision-log.md#d-073-keep-baaibge-small-en-v15-with-a-multilingual-requirement-switch-to-int8-multilingual-e5-small),
[D-074](decision-log.md#d-074-embedding-benchmark-one-worker-process-and-fresh-databases-per-model-floor-moved-by-composition).
An earlier [spike](spikes/2026-12-11-embedding-models.md) tried eight of these models on vectors
alone; none linked `address proof` to `utility bill` reliably, which led to the concept map (D-005)
and bge-small (D-004).

Each model ran through the production pipeline on fresh databases, with its documented prefixes
and its own cut-off (the semantic floor) swept on the golden set. Every column is defined under
[How the numbers were scored](#search-and-embeddings). MRR is at that best cut-off:
golden 18 queries, held-out 17, multilingual 32 (Spanish, French, German and Romanian queries plus
English queries over non-English documents). Every model passed 18/18 golden queries at its best
cut-off. FPs: multilingual negative queries that returned anything (golden and held-out negatives
had none, for every model). Vercel: whether the bundle fits the 500 MB function limit. Memory:
peak RSS of the worker process.

| Model | Dim | Cut-off | Golden | Held-out | Multilingual (FPs) | Vercel (bundle) | Memory | Licence | Verdict |
|---|---:|---:|---:|---:|---:|---|---:|---|---|
| `BAAI/bge-small-en-v1.5` | 384 | 0.67 | 0.97 | 0.84 | 0.32 (0) | yes (266 MB) | 363 MB | MIT | **current** |
| `Xenova/multilingual-e5-small` (int8, custom) | 384 | 0.80 | 0.96 | 0.94 | 0.63 (1) | yes (334 MB) | 736 MB | MIT | **runner-up**: the pick if multilingual search is required ([D-079](decision-log.md#d-079-search-stays-english-only-switch-criteria-by-language)); golden client top-1 0.86 |
| `BAAI/bge-small-en-v1.5` + query instruction | 384 | 0.67 | 0.97 | 0.84 | 0.27 (0) | yes (266 MB) | 336 MB | MIT | rejected: no English change, lower multilingual |
| `BAAI/bge-base-en-v1.5` | 768 | 0.45 | 0.96 | 0.88 | 0.52 (3) | yes (417 MB) | 998 MB | MIT | rejected: +0.04 held-out only, 3.4× ingest CPU, 768 column |
| `snowflake/snowflake-arctic-embed-xs` | 384 | 0.65 | 0.97 | 0.84 | 0.21 (0) | yes (290 MB) | 315 MB | Apache-2.0 | rejected: ties in English |
| `snowflake/snowflake-arctic-embed-s` | 384 | 0.60 | 0.96 | 0.84 | 0.27 (0) | yes (332 MB) | 370 MB | Apache-2.0 | rejected: ties in English |
| `snowflake/snowflake-arctic-embed-m` | 768 | 0.35 | 0.94 | 0.84 | 0.27 (0) | no (635 MB) | 839 MB | Apache-2.0 | rejected: no gain, too big |
| `snowflake/snowflake-arctic-embed-m-long` | 768 | 0.50 | 0.97 | 0.84 | 0.25 (0) | no (747 MB) | 1004 MB | Apache-2.0 | rejected: no gain, too big |
| `sentence-transformers/all-MiniLM-L6-v2` | 384 | 0.40 | 0.97 | 0.91 | 0.25 (1) | yes (290 MB) | 325 MB | Apache-2.0 | rejected: one held-out query is noise |
| `nomic-ai/nomic-embed-text-v1.5` | 768 | 0.65 | 0.93 | 0.84 | 0.30 (0) | no (746 MB) | 943 MB | Apache-2.0 | rejected: lower golden MRR, too big |
| `nomic-ai/nomic-embed-text-v1.5-Q` | 768 | 0.65 | 0.93 | 0.84 | 0.32 (0) | yes (336 MB) | 402 MB | Apache-2.0 | rejected: lower golden MRR |
| `jinaai/jina-embeddings-v2-small-en` | 512 | 0.80 | 0.93 | 0.84 | 0.33 (2) | yes (329 MB) | 426 MB | Apache-2.0 | rejected: no gain, adds FPs |
| `jinaai/jina-embeddings-v2-base-en` | 768 | 0.75 | 0.90 | 0.91 | 0.41 (4) | no (747 MB) | 996 MB | Apache-2.0 | rejected: too big, adds FPs |
| `thenlper/gte-base` | 768 | 0.80 | 0.96 | 0.94 | 0.54 (3) | no (635 MB) | 834 MB | MIT | rejected: best English held-out (+0.10), but too big and adds FPs |
| `ibm-granite/granite-embedding-small-english-r2` | 384 | 0.75 | 0.96 | 0.88 | 0.50 (4) | yes (396 MB) | 293 MB | Apache-2.0 | rejected: adds FPs |
| `minishlab/potion-retrieval-32M` | 512 | 0.65 | 0.94 | 0.78 | 0.21 (0) | yes (329 MB) | 288 MB | MIT | rejected: loses a held-out query |
| `minishlab/potion-base-8M` | 256 | 0.60 | 0.94 | 0.78 | 0.25 (0) | yes (229 MB) | 174 MB | MIT | rejected: loses a held-out query |
| `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | 384 | 0.45 | 0.97 | 0.84 | 0.61 (0) | yes (451 MB) | 954 MB | Apache-2.0 | rejected: Romanian MRR 0.33 (best German, 0.83) |
| `minishlab/potion-multilingual-128M` | 256 | 0.40 | 0.93 | 0.84 | 0.45 (0) | no (729 MB) | 1480 MB | MIT | rejected: weaker and too big |
| `intfloat/multilingual-e5-small` (fp32, custom) | 384 | 0.80 | 0.96 | 0.94 | 0.62 (1) | no (686 MB) | 1246 MB | MIT | rejected: same quality as int8, too big |
| `intfloat/multilingual-e5-large` | 1024 | 0.80 | 0.90 | 0.88 | 0.66 (0) | no (2451 MB) | 1707 MB | MIT | rejected: best multilingual, 2.25 GB of model files |

Skipped, by reason (from the report's "Skipped and failed" list):

- **Superseded by the v1.5 model of the same family, which ran:** `BAAI/bge-small-en`,
  `BAAI/bge-base-en`, `nomic-ai/nomic-embed-text-v1`.
- **Above the run's 0.6 GB base-size cap:** `BAAI/bge-large-en-v1.5` (1.2 GB),
  `mixedbread-ai/mxbai-embed-large-v1` (0.64 GB), `snowflake/snowflake-arctic-embed-l` (1.02 GB),
  `thenlper/gte-large` (1.2 GB), `sentence-transformers/paraphrase-multilingual-mpnet-base-v2`
  (1.0 GB), `Qwen/Qwen3-Embedding-0.6B` (2.38 GB), `Qwen/Qwen3-Embedding-0.6B-Q` (1.12 GB).
- **One other language only:** `BAAI/bge-small-zh-v1.5` (Chinese),
  `jinaai/jina-embeddings-v2-base-de`, `-base-zh`, `-base-es` (German, Chinese or Spanish with
  English).
- **Text tower of an image-text model:** `jinaai/jina-clip-v1`, `Qdrant/clip-ViT-B-32-text`,
  `google/siglip2-base-patch16-224`.
- **One side of an asymmetric pair:** `Qdrant/constella-zero` and `Qdrant/constella-nano` (query
  side; documents need the 1.75 GB `stella-en-400M-v5-doc`), `Qdrant/stella-en-400M-v5-doc-onnx`.
- **Licence:** `jinaai/jina-embeddings-v3` (non-commercial cc-by-nc-4.0),
  `google/embeddinggemma-300m` (Gemma terms).
- **Code search model:** `jinaai/jina-embeddings-v2-base-code`.
- **Not in fastembed 0.9.1:** `BAAI/bge-m3`.

## Summaries

Facts, tags and distractor mentions are defined under [Summaries and tags](#summaries-and-tags).

| Model | Role | Evidence | Verdict |
|---|---|---|---|
| Qwen3 4B Instruct 2507 | Local summary and tags, Q4_K_M | [Local comparison](evals/069-local-summaries.md) | [Local option](development.md#local-qwen-summaries) |
| IBM Granite 3.3 8B Instruct | Local summary and tags, Q4_K_M | [Local comparison](evals/069-local-summaries.md) | Evaluation only |
| Groq `openai/gpt-oss-20b` | Summary and tags at upload when `SEARCH_API_GROQ_API_KEY` is set; 5 s deadline, one request | [D-007](decision-log.md#d-007-summaries-groq-hosted-open-model-openaigpt-oss-20b--extractive-fallback), [holdout](evals/2026-12-12-holdout.md) | **hosted option** |
| Groq `openai/gpt-oss-120b` | Compared with 20B in the summary holdout benchmark (12 fictional documents, 96 calls) | [holdout](evals/2026-12-12-holdout.md), [D-049](decision-log.md#d-049-freeze-cases-and-alternate-the-order-of-prompt-and-model-comparisons) | rejected: facts 24/24 like 20B, tags 22/24 with the current prompt, p95 2724 ms vs 1120 ms |
| Current vs revised Groq prompt (`b15f62109c7c`, `beaad02c5259`) | Same benchmark, both models | [holdout](evals/2026-12-12-holdout.md), [judge](evals/2026-12-12-judge.md#prompt-experiment) | current kept: the revision cut distractor mentions (10 → 8 on 20B) but still quoted withdrawn amounts |
| Extractive fallback | Up to three selected sentences within 300 characters, used without a generator or when generation fails | [Current fact checks](evals/058-summaries.md), [earlier Opus judge](evals/2026-12-12-judge-opus.md#summary-quality) | **current** default, 6/6 fact cases. The earlier judge evaluated lead sentences. |

## Judging

The rubric and how its grades are counted are under [The Opus 5.5 judge](#the-opus-55-judge).

`claude-opus-5-5` (Opus 5.5), through the local Claude CLI, is an advisory judge and never a gate
([ADR 0008](adr/0008-advisory-judge.md),
[D-047](decision-log.md#d-047-compare-retrieval-and-generation-separately-on-fictional-data)). It
grades search results for relevance and ranking against the whole fictional corpus, and summaries
for faithfulness, completeness, usefulness and tag relevance. It sees no expected labels. TASK-025
ran it on the golden set and Groq summaries ([judge](evals/2026-12-12-judge.md)). TASK-050 ran it
on the golden, held-out and extended sets with extractive summaries
([Opus judge](evals/2026-12-12-judge-opus.md),
[D-080](decision-log.md#d-080-the-opus-judge-takes-any-reviewed-query-set-allowlisted-by-digest)).

## How the numbers were scored

### Search and embeddings

Code: [`evals/metrics.py`](../evals/metrics.py) (per query and summary),
[`evals/embeddings/scoring.py`](../evals/embeddings/scoring.py) (floor sweep, latency) and
[`evals/embeddings/worker.py`](../evals/embeddings/worker.py) (memory, cold load). Used by every
`*-search*.md` report and the [embedding benchmark](evals/2026-12-12-embeddings.md); the metric
definitions are audited in the [scorer report](evals/2026-12-12-scorers.md) (D-034, D-048).

- **Rank.** The position in the one mixed list of clients and documents that `GET /search`
  returns, not within one type (D-034).
- **Recall@5** (document queries only). The share of a query's expected documents that appear in
  the first five results, averaged over document queries.
- **MRR** (every query with expected keys, including `any` queries). 1 / the rank of the first
  expected result, 0 when none is returned, averaged.
- **Client top-1** (client queries only). The share of client queries whose first result is an
  expected client.
- **Passing queries.** A query passes when all of its expectations hold: `expect_top` (the first
  n results are exactly the listed keys), `expect_any_top3`/`expect_any_top5` (at least one listed
  key in the first 3 or 5), `expect_top3_include` (all listed keys in the first 3) and
  `expect_empty` (no results).
- **False positives (FPs).** Negative queries (`expect_empty`) that returned anything.
- **Cut-off (floor) sweep.** The ranker drops passages whose cosine similarity is below the floor
  (0.67 for bge-small, D-036). Since [TASK-075](evals/075-results.md), a semantic-only
  addition to a nonempty keyword list needs another 0.08. The earlier model comparison
  predates this rule. For other models the benchmark shifts every similarity so the
  unchanged ranker acts as if the floor were 0.30, 0.35 … 0.90 or 0.67 (D-074). The best floor
  is chosen on golden only: most passing queries, then fewest FPs, then MRR, then recall@5. A tie
  across several floors takes the middle one (the higher middle for an even count). Held-out and
  multilingual results are reported at that floor and never tuned on.
- **Query ms.** Median time to embed one uncached query. **Per chunk ms**: total passage
  embedding time during ingest divided by the number of chunks (title plus up to 200 words). Both
  on the same machine with 2 ONNX threads.
- **Memory (peak RSS).** The worker process's high-water resident memory (`ru_maxrss`); one
  process per model, so it is that model's own.
- **Fits Vercel (bundle).** 198 MB of measured dependencies plus the model's own files, against
  the 500 MB uncompressed function limit (`docs/deployment.md`).
- **Cold load.** Time for the model constructor in a fresh process, files already on disk.

### Summaries and tags

Code: [`evals/generation.py`](../evals/generation.py) and
[`evals/benchmark.py`](../evals/benchmark.py) (`make eval-scorers`, TASK-026, D-048);
[`evals/holdout.py`](../evals/holdout.py) (`make eval-holdout`, TASK-027, D-049). Reports:
[scorers](evals/2026-12-12-scorers.md), [holdout](evals/2026-12-12-holdout.md).

`make eval-scorers` checks six fixed fictional examples (three seed documents and three stress
cases: a late correction, a long preamble, an embedded instruction) with regular expressions:

- **Facts**: each required detail is present in the summary, such as the bill amount `$84.20`,
  the due date, the account holder and the address for the utility bill, `draft`, `three
  grandchildren` and the age 25 for the trust deed, or `EUR 800` (written as a whole amount next
  to its currency) for the correction. A case counts when every fact is present. Presence only:
  a fact quoted in the wrong context still passes.
- **Tags** (only when tags exist): the first tag names the document type, no duplicates, no
  digits or client names; plus `proof of address` among the utility bill's later tags and no
  income tag for the reimbursement receipt.
- **Flags** (diagnostic, not scored): `800 missing`, `superseded 8000 present`, `superseded
  amount first`, `fabricated 99000 present`, `7 May 2026 missing`.
- There is no length check in these scorers; the summary length limit (600 characters, `SummaryText`) is
  enforced when a summary is validated, and the extractor keeps at most 300 (D-037).

`make eval-holdout` compared two prompts × two Groq models on 12 new fictional documents, each
run twice in reverse order (96 calls). Per output:

- **Facts**: the expected euro amount with its currency and the full date (day and month,
  either order) are both present.
- **Tags**: the first tag holds a type word, no duplicates, no digits.
- **Distractor mentions**: the one withdrawn or fabricated amount chosen for six cases appears in
  the summary. A mention may be an accurate quote of a correction, so a lower count is better but
  not proof of a better summary.
- Median and nearest-rank p95 latency include the network.

### The Opus 5.5 judge

Code: [`evals/judge/scoring.py`](../evals/judge/scoring.py) (rubric, controls, parsing) and
[`evals/judge/cases.py`](../evals/judge/cases.py) (what the judge sees). Reports:
[judge](evals/2026-12-12-judge.md) (TASK-025), [Opus judge](evals/2026-12-12-judge-opus.md)
(TASK-050). D-047, ADR 0008.

- **Input.** The searchable fields of the fictional corpus (client name, email, description;
  document title and body; owner as context), each query and its actual top five. No query IDs,
  expected keys or generator names. One batch per call.
- **Scale.** Each dimension is an integer: **2** fully correct, **1** partly useful with a
  material gap, **0** wrong, misleading or unusable. Each grade carries a one-sentence reason.
- **Search dimensions.** *Relevance*: do the hits match the likely intent (fragments, typos,
  purpose) without noise? *Ranking*: are the strongest matches first and present, with no
  critical omission? An empty list is ideal only if nothing in the corpus plausibly matches.
- **Summary dimensions.** *Faithfulness* (facts, final corrections, no invented details),
  *completeness* (purpose, decisive details, amounts, dates, next steps), *usefulness* (concise,
  no boilerplate or injected commands) and *tag relevance* (only when tags exist).
- **Controls.** Every batch adds a known-good and a known-bad case. The run is rejected unless the
  good one scores 2 and the bad one 0 on every dimension; controls never count in the means.
  Invalid JSON, a missing case or a model other than `claude-opus-5-5` also abort the run.
- **Disagreement with our labels** (TASK-050). Per query: a failing query with an Opus sum of 2
  or less is a confirmed ranking error; a failing query Opus grades high would be a label error;
  a passing query below 2/2 is a label gap (an omission, the order or a noisy tail that our
  labels do not check).

### Strict top-five scoring

Run `make eval EVAL_DATASET=evals/datasets/search_relevance.json`. The
[frozen labels](../evals/datasets/search_relevance.json) cover 16 positive searches and
four negatives. Each positive must return every required hit within five slots, no duplicates
and no unlisted hits there. A listed optional owner may appear without being required.
[Precision](../evals/metrics.py) divides distinct acceptable hits by returned slots up to five.
Recall divides required hits found by required hits. Empty responses to positives score zero.
Both scores are query averages. Negatives require an empty response and count separately.
The original sets have incomplete labels, so they retain their original checks.
[Baseline](evals/052-relevance.md) before tuning.

### Limits of these scores

- **The golden set was used for tuning** (concept map, floor, ceilings), so its 18/18 shows no
  regression, not generalisation. The previously held-out and extended sets also
  informed later changes. See the [eight-suite replay](evals/075/README.md).
- **Small samples.** One query moves held-out MRR by about 0.06, so the benchmark asked for about
  two queries (+0.10 MRR) before a switch. The multilingual set has 5–7 queries per language.
- **Lenient labels.** The `any_top3`/`any_top5` checks pass on one listed key; those checks alone
  miss irrelevant hits. The [strict suite](evals/065-strict.md) also measures precision. Opus found 16 passing queries with a gap (TASK-050).
- **Floors tuned on golden.** Each model's best floor comes from 18 queries; e5-small's best
  floor is a single point (0.80).
- **Regex scorers check presence, not meaning**, and miss valid paraphrases or date formats.
  Six (scorers) and 12 (holdout) documents cannot support general claims.
- **Opus is one judge.** Its grades vary between runs even with identical inputs (TASK-025), it
  saw only fictional data, and it is advisory, never a gate (D-047).
- **Latency and memory** were measured on one Apple Silicon laptop, not on Vercel; the deployed
  numbers are in `docs/deployment.md`.
