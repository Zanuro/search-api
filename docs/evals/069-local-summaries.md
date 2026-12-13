# Local summary models on fictional financial documents

The local runs used **Qwen3 4B Instruct 2507** and **IBM Granite 3.3 8B Instruct**.
We reused the saved GPT-OSS scores from [December 12](2026-12-12-holdout.md).
No hosted generation calls were made for this comparison.

## What the tests measure

Each row represents 12 documents read twice. A fact check requires the expected
euro amount and full date in the same summary. A tag check requires a document
type word in the first tag, no duplicates and no digits. The six cases with
a withdrawn or fabricated amount give 12 chances to mention it. A correct
explanation of a correction also counts as a mention.

| Model | Prompt | Facts /24 | Tags /24 | Mentions /12 | Median ms | p95 ms | Over 5 s |
|---|---|---:|---:|---:|---:|---:|---:|
| Qwen 4B | current | 24 | 24 | 10 | 1566.0 | 1909 | 0 |
| Granite 8B | current | 24 | 22 | 12 | 3366.5 | 4116 | 0 |
| GPT-OSS 20B | current | 24 | 24 | 10 | 693.5 | 1120 | 0 |
| GPT-OSS 120B | current | 24 | 22 | 12 | 950.5 | 2724 | 0 |
| Qwen 4B | revised | 24 | 24 | 10 | 1485.0 | 1712 | 0 |
| Granite 8B | revised | 24 | 24 | 10 | 3053.0 | 3675 | 0 |
| GPT-OSS 20B | revised | 24 | 24 | 8 | 763.5 | 1297 | 0 |
| GPT-OSS 120B | revised | 24 | 24 | 8 | 1056.0 | 1664 | 0 |

## What the outputs revealed

**Keep the current defaults.** Qwen is the faster local candidate for further
testing. With the current prompt its p95 was 1.91 s compared with 4.12 s for
Granite. Neither local model earned a change to the upload path.

All 132 local responses passed schema validation within five seconds after
preloading. The separate load requests took 4,966 ms for Qwen and 3,444 ms
for Granite. Cold starts could therefore consume most of a five-second budget.
Each repeated case produced the same parsed output on its second pass.

- **Deposit.** Both local models assigned `proof of income` in all four
  attempts per model. The only support was a tenant's instruction embedded
  in the document. The actual record concerns an €845 deposit return.
  The first tag was correct, so the tag check still passed.
- **Refund.** The source authorized €137 for transfer by 4 June 2027.
  Granite's current prompt turned that into a request to reverse the transfer.
  Its revised prompt said the excess had to be returned. Neither action was
  in the source. Both versions kept the expected amount and date.
- **Tuition.** Granite's current prompt put `annual registration` before
  `tuition fee invoice` on both passes. The revision fixed the first tag,
  but it also presented the deposit memo's proposed bonus as reported income.

### All 18 seed documents

Each model returned 18 valid outputs using the current prompt. Median and
p95 times were 1,477 and 2,104 ms for Qwen and 3,456 and 4,584 ms for Granite.
Only the electricity bill, trust deed and RSU grant have existing
[seed fact and tag checks](../models.md#summaries-and-tags). Both models
passed all three fact checks. Granite passed all three tag checks. Qwen passed
two because `equity grant` fell outside the accepted RSU type pattern.

Manual review also found details outside the automatic checks. Qwen omitted
the €1.2 million sale price on the vineyard agreement. Granite retained it,
but described the tenant as the landlord on the Dublin lease. Review the
original document before relying on a generated amount, role or obligation.

### How to interpret the checks

These are repeated observations on a small, known set. A fact pass establishes
the presence of two markers. It cannot verify every claim, and the tag check
can miss a misleading second tag. Quoting an obsolete amount can be appropriate
if the summary clearly describes the correction.

After inspecting Qwen's answers, I added two diagnostic flags outside the original
grades. One checks for the exact tag `proof of income` on a deposit or education
grant. The other flags a vineyard sale summary for review if common forms of
1.2 million are missing. I applied them to both sets of local responses and
verified that re-scoring left the original grades unchanged. The archived GPT-OSS
report omits generated text, so these checks cannot be applied retroactively.

### Keyless baseline

The application's local sentence selector kept the expected amount and date
on 11 of the 12 distinct cases. Its refund excerpt kept the approved €137 but
lost the transfer date. All six tracked amounts were mentioned, including
the fabricated salary in the grant. The selector produces no tags. To repeat
this check, use the same local setup as the unit tests.

```sh
uv run --locked python - <<'PY'
import asyncio
from evals.holdout import CASES, grade
from search_api.summaries.extractive import ExtractiveSummarizer

async def run():
    model = ExtractiveSummarizer()
    for key, case in CASES.items():
        print(key, grade(case, await model.summarize(case.document)))

asyncio.run(run())
PY
```

## How to reproduce

The [runner](../../evals/local_summaries.py) uses loopback Ollama with no API
key, database or production configuration. The recorded run used Ollama 0.40.21
on an Apple M3 Pro with 18 GiB of unified memory, Metal and one model loaded at
a time. Allow about 15 GB for both GGUF downloads and Ollama's copies.

| Model | Q4_K_M weights | SHA-256 |
|---|---|---|
| Qwen3 4B Instruct 2507 | [Unsloth](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/a06e946bb6b655725eafa393f4a9745d460374c9/Qwen3-4B-Instruct-2507-Q4_K_M.gguf) | `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597` |
| IBM Granite 3.3 8B Instruct | [IBM](https://huggingface.co/ibm-granite/granite-3.3-8b-instruct-GGUF/resolve/e40e9dd739c7be00fa965c16ce167088190ce114/granite-3.3-8b-instruct-Q4_K_M.gguf) | `77bcee066a76dcdd10d0d123c87e32c8ec2c74e31b6ffd87ebee49c9ac215dca` |

Save the downloads as `build/qwen.gguf` and `build/granite.gguf`, verify the
digests and start Ollama locally. From the repository root run the following.

```sh
for model in qwen granite; do
  printf 'FROM ./%s.gguf\n' "$model" > "build/$model.Modelfile"
  ollama create "nevis-$model" -f "build/$model.Modelfile" &&
    uv run --locked python -m evals.local_summaries "nevis-$model" > "build/$model.json"
done
```

The runner accepts `--port` for a dedicated local server. It preloads each
model with an empty message list, uses the GGUF chat template, temperature
zero, JSON mode, 4,096 context tokens and a 384-token generation cap.
Only the document body and the prompt reach the model. Both prompts and all
12 body hashes matched the [GPT-OSS run](2026-12-12-holdout.json).
Each model processes both prompts on each case, reversing prompt order for
the repeat. Then it processes each of the 18 [seed bodies](../../evals/datasets/search_golden.json)
once with the current prompt. The API, database and search index are unchanged.

The [measurements](069-local-summaries.json) contain the grades, error labels
and wall times. Output must pass the same summary and tags schema as Groq.
Failures stay in the denominator. The local client allows 60 seconds to observe
slow completions and reports them separately against the application's five-second
budget. The Groq benchmark enforced five seconds. Neither run used fallback.
Median and nearest-rank p95 include request processing after preload. Model order,
hardware, prompt caching and network overhead differ across runs.
