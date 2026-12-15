# Development history

Newest first. One section per completed task or PRD: what now works and how to verify it.

## TASK-083

**2026-12-15 · Review one client’s documents.** The
[advisor guide](advisor-workflows.md) connects client selection, PDF citations
and meeting prep. Three new Playwright recordings check two clients with
the same name, a new payslip and a PDF opened from a comparison.
Run `make test-readme` for links, diagrams and all sixteen playlist entries.
The release also publishes the player and videos at `/walkthroughs/index.html`.
Run `make test-live` to check public playback requests alongside the protected API.
See [recording instructions](demo.md#reproduce-the-videos) for the browser checks.

## TASK-082

**2026-12-15 · Prepare for an advisor meeting.** Open María García and
choose **Meeting prep**. Check possible evidence gaps, select a date or
amount to read the source, then return to the same entry. The
[demo guide](demo.md#meeting-prep) explains the extraction limits.
Run `make test-playground` for client isolation, PDF citations and meeting
prep. Run `make test-readme` for diagram rendering, links and the offline
playlist. Three new [walkthroughs](../README.md#demos) show these flows.

## TASK-081

**2026-12-15 · Jump to a PDF passage.** New PDF imports retain page offsets
through both immediate and queued indexing. Search for `bill HARBOUR2021`
in the [sample](samples/harbour-statements.pdf) and select **Page 21**.
The playground highlights the exact excerpt in the extracted text.
Run `make test-db` and `make test-playground` for the two import paths
and the jump to the last page.

## TASK-080

**2026-12-15 · Search one client’s documents.** Check the email in a client
profile and select **Search this client’s documents**. Both comparison columns
and later pages keep the same UUID. Run `make test-db` for the two Alex Reed
records and `make test-playground` for the desktop and mobile flows.
The [golden evaluation](evals/080-client-search.md) covers global search.

## TASK-079

**2026-12-15 · Review the documentation and task records.** The
[README diagram](../README.md#architecture) links to the upload, worker and
search flows. The [API reference](api.md#endpoints) and [deployment guide](deployment.md#deploying-this-version)
reflect the 0.5.0 schema. The [walkthrough](walkthrough.md) distinguishes current
behavior from earlier measurements. Nine completed tasks had conflicting status
boxes and six had unchecked dependencies. The [progress log](../.tasks/progress.txt)
now includes the missing TASK-035 through TASK-051 entries. Run `make next-task`
to check the queue and `make test` to validate documentation links. Both README
examples and all nine [search examples](examples.md) matched a fresh local seed.
The HTTP, browser and [release recovery](deployment.md#rehearse-locally) checks passed.

## TASK-078

**2026-12-14 · Improve search feedback and mobile navigation.** Submitting
a search while “Searching…” is visible replaces the pending request.
The results heading reports the current page size and flags more hits.
Editing a submitted query shows a reminder. On mobile, **Back to results**
restores the selected row, expanded evidence and scroll position.
Run `make test-playground` to exercise these paths in Chromium.

## TASK-077

**2026-12-14 · Reset search results on clear.** Clearing the playground query
restores the examples and cancels pending search and comparison requests.
Submitting an empty field no longer opens a validation prompt. Run
`make test-playground` to check misses, pagination, validation errors and
a delayed response that arrives after typing resumes. The same browser
checks cover retrying a failed request, returning to Examples, changing
filters without submitting drafts and keeping paged results visible at
320 pixels wide.

## TASK-076

**2026-12-14 · Publish the evaluation and benchmark evidence.** The
[README](../README.md#evaluations-and-benchmarks) links search, scale, file
import and model results. The [archive](evals/075/README.md) preserves the
28 search runs, including intermediate thresholds, and records the hosted
comparison. The [offline check](evals/075/README.md#verify-the-archive-offline)
verifies the original report checksums without a database or credentials.

## TASK-075

**2026-12-14 · Improve residence and income search.** The
[benchmark](evals/075-results.md) checks missed paraphrases, competing records,
owner restrictions and years. Search now asks for stronger similarity to add
a new document alongside keyword matches. The [reviewer example](examples.md#find-proof-of-address)
and live check both use three results to allow for other bills.

## TASK-074

**2026-12-13 · Try three fictional PDFs from the playground.** [PDF samples](../README.md#try-sample-pdfs)
offers public previews and downloads. Creating a sample uses the real file
importer for two short records and the 21-page bill collection. The
[walkthrough](demos/pdf-samples.mp4) shows retrieval and cleanup.
The playground uses the Nevis wordmark, favicon and colors and identifies
the project as an assignment demo.

## TASK-073

**2026-12-13 · Check financial search and demonstrate file imports.**
[All six regression sets](requirements-review.md#file-upload-and-search-follow-up--task-073)
passed after expanding the salary, inheritance and pension vocabulary.
The [ninth walkthrough](demos/file-upload.mp4) verifies drag-and-drop through
last-page retrieval and deletion. The tracker now recognizes the five completed
follow-ups and `make next-task` accepts the end of the task list.

## TASK-072

**2026-12-13 · Benchmark upload latency and indexing.** The
[matched comparison](evals/072-imports.md) covers three formats, three text
lengths, both processing paths and two embedding models. The deployed API
also handled seven fictional imports and an isolated retry. The benchmark
leaves the production model and routing rules unchanged.

## TASK-071

**2026-12-13 · Import files on the existing deployment.** API 0.5 adds
[PDF, DOCX and TXT imports](api.md#file-imports), a drop zone and progress
for queued files. The [sample](samples/harbour-statements.pdf) has a unique
reference on page 21. Local checks covered the final page, a 24 MiB DOCX in
seven parts, 319 passages of text, and cleanup. The original JSON endpoint
continues to return a searchable document with 201.

## TASK-070

**2026-12-13 · Local Qwen, hosted GPT-OSS and query reuse.** The
[local setup](development.md#local-qwen-summaries) can use Qwen3 4B through
Ollama. Hosted generation uses GPT-OSS 20B through Groq. On a fresh local seed,
all 18 documents stored generated summaries and all 18 search cases passed,
matching the default setup. A [query cache](architecture.md#what-runs-on-each-search)
let the first page, next page and repeat of `address proof` share one BGE call.
An upload and a subsequent deletion were visible immediately on a repeated query.

## TASK-069

**2026-12-13 · Compare local document summarizers.** The
[Ollama replay](evals/069-local-summaries.md) tests Qwen3 4B and Granite 3.3 8B
on the same fictional inputs and prompts as the GPT-OSS benchmark, plus the 18
seed documents. Results include timings and separate checks for unsupported
income tags and an omitted sale price. The API still selects sentences locally
by default. The [search diagram](architecture.md#what-runs-on-each-search)
explains when a query incurs another embedding call.

## TASK-068

**2026-12-13 · Use minute limits and illustrate upload and search.**
Each key has separate allowances of 60 reads and 30 writes per clock minute.
The [API guide](api.md#rate-limits-and-the-document-cap) covers retries.
The [diagrams](architecture.md#upload-and-search-diagrams) trace summary inputs,
indexing, ranking and model failures. Keyless local runs still skip rate limiting.

## TASK-067

**2026-12-13 · Make local review easy to run and replay.** The [README](../README.md)
starts with a keyless Docker walkthrough and links eight [Playwright videos](../README.md#demos).
The new paths cover a manual upload, exact names and tax years, and a Swagger
cursor error followed by a successful retry. The [offline playlist](demos/index.html)
works from the checkout. See the [reproduction steps](demo.md#reproduce-the-videos).

## TASK-066

**2026-12-13 · Recheck the assignment and tighten exact client lookups.**
The [PDF review](requirements-review.md) covers the API contract, fresh Docker
setup, hosted checks and remaining document misses. Swagger offers both brief
queries. Exact client lookups drop spelling-only suggestions. The six search
sets passed 154 of 157 cases, up from 151.

## TASK-065

**2026-12-13 · Match explicit years and document purposes.** Search requires every
requested year in the title or body before ranking documents. Extended the evidence
map for residence, pay, tax, identity, inheritance and share disposal. On a
[fresh portfolio](evals/065-results.md), 20/24 cases passed, up from 9/24.
The original 95 regressions passed. The previous independent set improved to 36/38.

Checkpoint — 900 unit tests locally and in Docker, 181 database tests, two real-model
integrations, 43 disposable HTTP checks, desktop and mobile Playwright and all 1,600
scale probes passed. Two optional Groq tests skipped without a key.

## TASK-064

**2026-12-13 · Benchmark larger portfolios and verify the assignment.** The [assignment review](requirements-review.md) found all required deliverables. The [scale benchmark](evals/064-scale.md) exposed an isolated grant letter missing from approximate search. A bounded exact retry recovered the grant without changing the five ranking reports. Editing the README no longer invalidates the Docker model layer.

Checkpoint — 882 unit tests locally and in Docker, 177 database tests, two real-model integrations, 43 end-to-end checks and desktop and mobile Playwright passed. All 1,360 timed searches passed after the fix. Five evaluation reports reproduced, including the 12 known independent misses. Eight live checks passed on deployed revision e4c563a.

## TASK-063

**2026-12-13 · Check search against a fresh fictional portfolio.** Froze a [new portfolio](evals/063-independent.md) before running either retrieval mode. All 12 client queries ranked a correct client first. Document recall was lower than on the regression sets.

Checkpoint — 873 unit tests locally and in Docker. Two runs each of hybrid and keyword produced identical reports per mode. Hybrid met 26/38 strict cases and keyword met 27/38.

## TASK-062

**2026-12-13 · Refresh reviewer demos and quick start.** Start with the 21-second [advisor review](demos/advisor-review.mp4). It follows an owner-scoped query to a highlighted source and compares the same request across retrieval modes. The [README](../README.md) links all five journeys, local setup, example responses and design records.

Checkpoint — All five Playwright recordings passed on disposable data and decoded fully in FFmpeg. All 872 unit tests passed locally and in Docker, including documentation link checks.

## TASK-061

**2026-12-13 · Compare keyword and hybrid search.** Compare the first five document results for the same query. The playground explains hybrid-only hits, reports degraded search, and supports a collapsible sample generator. Updated all four videos. See the [reproducible benchmark](evals/061-modes.md).

Checkpoint — 872 local and container unit tests, 176 PostgreSQL tests, 43 local end-to-end checks, desktop/mobile Playwright and all four recordings passed. Two runs per mode agreed on 95/95 hybrid and 91/95 keyword cases.

## TASK-060

**2026-12-12 · Review client evidence by purpose.** Open a client and select **Evidence** to see potential address, identity, income, wealth and employment documents. Each match opens the original with its phrase highlighted. A partial list keeps unchecked categories pending.

Checkpoint — 870 unit tests locally and in Docker. Playwright forced María’s three documents onto three pages, checked the partial state, then found both address records and opened the highlighted statement.

## TASK-059

**2026-12-12 · Explain search results and show document owners.** Document results identify the owner. Open **Why this matched** for matched fields, phrases, highlighted text or the closest semantic passage. Only explicit marker pairs get styling. All other content stays text.

Checkpoint — 869 unit tests locally and in Docker, 176 PostgreSQL tests, plus desktop and mobile Playwright passed. The browser checks include the owner, matched phrases and literal HTML in a snippet.

## TASK-058

**2026-12-12 · Improve long document summaries.** The offline extractor now scans the whole upload, favors explicit corrections, amounts and deadlines, and skips common embedded instructions. All six fact cases pass, up from three, with zero diagnostic flags. Stored summaries are unchanged.

## TASK-057

**2026-12-12 · Run Playwright in CI.** CI runs the Chromium walkthrough on pull requests and main. Added the owner search journey. The local browser suite passed against a fresh seeded stack.

## TASK-056

**2026-12-12 · Recover stale connections on checkout.** After terminating an idle PostgreSQL backend the next GET /health changed from 503 to 200. In a local 200-borrow SELECT 1 sample after 10 warmups, median/p95 were 0.448/0.575 ms without the check and 0.452/0.529 ms with it. These local timings do not estimate Neon network cost.

## TASK-055

**2026-12-12 · Match common occupation and verb forms.** Matching role nouns against verbs raised [extended](evals/055-extended.md) from 39 to 40/40 and [strict](evals/055-relevance.md) from 18 to 20/20. [Golden](evals/055-golden.md) stayed 18/18 and [held-out](evals/055-heldout.md) stayed 17/17.

## TASK-054

**2026-12-12 · Recognize employment, wealth and property evidence.** Added employment and property evidence, wealth synonyms, identity plurals and employee equity phrases. [Strict](evals/054-relevance.md) rose from 13 to 18/20, [extended](evals/054-extended.md) from 36 to 39/40, [held-out](evals/054-heldout.md) from 15 to 17/17 and [golden](evals/054-golden.md) stayed 18/18.

## TASK-053

**2026-12-12 · Search documents by owner and purpose.** Exact client names can narrow both document channels. [Extended](evals/053-extended.md) passed 36/40 from 33, [strict](evals/053-relevance.md) 13/20 from 10. [Golden](evals/053-golden.md) stayed 18/18 and [held-out](evals/053-heldout.md) 15/17.

## TASK-052

**2026-12-12 · Score irrelevant and missing hits.** The [20 frozen queries](evals/052-relevance.md) passed 10/20 before tuning. Mean precision on returned top-five hits was 0.479 and required recall was 0.438. Historical sets passed 18/18, 15/17 and 33/40. Excluded ignored local agent worktrees from Docker builds after measuring a 4.6 GB context.

## TASK-051

**2026-12-12 · A richer playground sample generator (owner request).** The **Sample generator**
now combines pools of fictional names, occupations, goals, cities and amounts instead of four fixed
personas, and draws one to five documents (random by default) from 21 KYC kinds the concept map
understands: bills, bank and council tax statements and tenancy agreements (proof of address),
passport, driving licence and national ID card (identity), payslips, salary slips, contracts and
tax returns (income), inheritance, property sale, RSU, share sale and pension papers (source of
wealth), and investment and KYC questionnaires (risk profile). Each body names its kind and its
purpose. Emails use one of 16 invented company domains across six TLDs, or gmail, outlook or
proton, and keep a random tag; **Same company as last sample** reuses the last firm, so a
domain search returns several clients. A count control, **Add another** and **Re-roll documents**
change the documents before saving, and the hint names the writes (1 + N of 30 an hour). After
saving, the search box holds the domain word (or a purpose) and the results list the sample's
searches. The generator is a pure ES module (`web/assets/sample.js`, seeded mulberry32); `app.js`
loads as a module under the same CSP (D-081, D-082). `make test-playground` checks 300 seeds,
saves samples covering every kind on the disposable stack and finds each by its purpose and each
company client by its domain word, then drives the new controls on desktop and at 390 px. The
`sample-data` demo video was re-recorded with a three-document sample and a domain search.

## TASK-050

**2026-12-12 · Extended evals, an Opus 5.5 judgement and English-only language guidance.** A new
fictional query set, `evals/datasets/search_extended.json` (40 queries: client names, typos,
email fragments, domains and description topics; KYC purposes, paraphrases and exact titles;
a client plus a purpose; five negatives), was committed before any measurement (`3536f79`) and a
unit test keeps it on the golden seed. On v0.4.0, `make eval` gives golden 18/18 and held-out
15/17 (both identical to the TASK-041 reports) and extended 33/40 (recall@5 0.66, MRR 0.79, client
top-1 0.87, negatives 5/5) ([report](evals/2026-12-12-search-v040-extended.md)). No ranking or
matching code changed; the failures (description words, missing purposes, a client name plus a
purpose) are follow-ups in the report and `.agents/refactor-backlog.md`. `make eval-judge` now
takes `EVAL_DATASET`; the judge sends only files whose SHA-256 is allowlisted (D-080). Opus 5.5
judged all three sets in six calls with extractive summaries and no Groq call: relevance 1.94 /
1.71 / 1.70, ranking 1.72 / 1.65 / 1.50; it agreed with all nine failures and found 16 passing
queries with a label gap ([report](evals/2026-12-12-judge-opus.md)). D-079 keeps search
English-only and gives per-language switch criteria for int8 `multilingual-e5-small`. A new
[Models tested](models.md) page lists every model and every scorer, linked from the README and
the walkthrough (questions 34 and 35); the link check covers it. `docs/deployment.md` records that
production has served 0.4.0 since 2026-12-12 (migration `0010`, live smoke 8/8).
Verify: `make eval EVAL_DATASET=evals/datasets/search_extended.json EVAL_OUT_DIR=/tmp/x`, then
`make eval-judge EVAL_DATASET=evals/datasets/search_extended.json` (two Claude calls).

## TASK-048

**2026-12-12 · Submission docs; PRD 006 complete.** The README's first screen now says what the
service is, how to try it and why it is built this way, then gives a **Reviewer access** note
(the key is sent privately; Connect in the playground, Authorize in Swagger, `X-API-Key` in curl;
one shared fictional workspace; 60 reads a minute, 30 writes an hour, 500 documents; open
`/health` first for the cold start) and a **Design and trade-offs** section with the recall
progression and its tuning caveat. A new unit test checks every relative link and heading anchor
in the README and `docs/` (D-077); it first failed on a link to the not-yet-written eval index.
`docs/evals/README.md` names the current report for each evaluation and marks
`2026-12-12-search.md` as the original lexical-only baseline (D-078). D-075 records the status of
the entries still marked `proposed` and D-029's supersession by D-045 without editing them;
D-076 reconciles D-022 with D-027 on email storage. The requirements review and the walkthrough
carry the numbers of the final `main` (`def2aa7`): 829 unit, 167 database and 43 local end-to-end
tests pass; golden 18/18 (recall@5 1.00, MRR 0.97), held-out 15/17; warm Compose p95 8.4–9.3 ms.
`docs/design-notes.md` no longer claims pooled connections are checked on checkout (they are
not; follow-up in `.agents/refactor-backlog.md`). `docs/deployment.md` explains what the next
`make deploy` changes: production serves 0.3.0, and the release applies `0010_rate_limit_windows`.
Nothing was deployed.
Verify: `make test` (`tests/unit/test_doc_links.py`), then read `README.md` and
`docs/evals/README.md`.

## TASK-045

**2026-12-12 · Search runs its three channels at once.** A mixed or document search runs the
client lookup, the keyword lookup and the semantic channel (embed, then nearest passages)
together, each on its own pooled connection, so it costs the slowest channel instead of the sum
(D-066). Results are unchanged: any order in which the channels finish ranks like the old
sequential order, and the eval report is identical. A failure in one channel cancels the other
two, also in Postgres: a lost connection is still a `503`, any other database error a `500`, and
a failed embedding still degrades the page to keywords with `X-Search-Degraded: semantic`.
Client-only search still skips documents and the model. The pool keeps 10 connections per
process; its wait queue grows from 40 to 140 borrowers because a search now holds up to three,
so 50 simultaneous searches still all answer `200`. Mixed golden queries through local uvicorn
and Postgres with the real model (one worker):

| Data | p50 before → after | p95 before → after |
|---|---|---|
| golden seed | 11.0–11.8 → 8.3–8.4 ms | 12.4–16.0 → 10.3–11.0 ms |
| plus 5,000 clients, 20,000 documents | 32.8–35.4 → 12.8–13.9 ms | 51.9–58.8 → 27.9–28.4 ms |

Verify: `make test` (`tests/unit/test_concurrent_search.py`), `make test-db`
(`tests/db/test_concurrent_search.py`), or `make up && make seed` and
`curl -G localhost:8000/search -d q=NevisWealth`.

## TASK-042

**2026-12-12 · Search keeps working when the embedding model fails.** A failing query
embedding no longer turns `GET /search` into a `503`: the response is `200` with the client and
keyword document hits, concept map included, and `X-Search-Degraded: semantic` (D-065). With the
model down, `NevisWealth` still lists John Doe first and `address proof` still finds the utility
bill. A healthy search and client-only search never carry the header. Database errors keep
their status: a lost connection is a `503`, any other error a `500` (D-058). The degraded
search logs `search degraded to keywords: embeddings unavailable: <cause type>` without the
query. A page cursor is bound to the degraded state, so a walk that started degraded restarts
with `422` once the model is back, and the other way round. Document creation still fails with
`503` and stores nothing: a document without vectors would never be found by meaning. The header
is in `/openapi.json` and `docs/api.md`. The API sends no CORS headers, so none needed exposing.
Verify: `make test`, or run the API with a broken model (see the commit's `Verified:` block)
and `curl -iG localhost:8000/search -d q=NevisWealth`.

## TASK-047

**2026-12-12 · Faster document ingest.** `SEARCH_API_EMBEDDING_THREADS` sets the ONNX threads
of the embedding model (1–64). Unset, it is the CPU count capped at 8, and the Vercel entry point
keeps 2 because a function's 1 or 2 vCPUs do not show in the CPU count (D-071). Any other value
stops startup with `Invalid configuration. Check SEARCH_API_EMBEDDING_THREADS.`
`DocumentService.create` runs the summary and the embedding together in a `TaskGroup` after the
client and cap checks. A failed embedding cancels the summary and stays a `503`; a failed Groq
summary still falls back to the extractive one; the write is still one transaction. Ingest through
the local API (macOS, 12 CPUs, extractive summaries, median of 5):

| Document | Before (2 threads, one after the other) | After (8 threads, together) | After, 2 threads |
|---|---:|---:|---:|
| 1,000 words (6 chunks) | 405 ms | 164 ms | 417 ms |
| 5,000 words (31 chunks) | 2207 ms | 901 ms | 2233 ms |

Verify: `SEARCH_API_EMBEDDING_THREADS=0 make serve` stops with the labelled message;
`make up`, then post a long document and time it with `SEARCH_API_EMBEDDING_THREADS` unset and
set to 2.

## TASK-041

**2026-12-12 · A document never outranks a client name or email match.** When the keyword and
semantic channels agree on a document, the best document now scores 0.7, the top of the client
typo band, instead of 1.0 (`DOCUMENT_CEILING` in `search/ranker.py`, D-064). A client whose
name or email matches `q` (exact `1.0`, substring `0.8`) therefore always lists above
documents: `NevisWealth` lists John Doe before a memo titled "NevisWealth onboarding memo",
which used to come first (audit N1). Order among documents is unchanged; without agreement
documents still top out at 0.4. New tests script that memo with both channels agreeing in the
unit lane and store a matching passage vector in the DB lane over the golden seed. `make eval`
before and after gave identical reports on the golden set (18/18, MRR 0.97) and the held-out
set (15/17, MRR 0.84) ([report](evals/2026-12-12-search-document-ceiling.md)). `docs/api.md`
explains how client and document scores compare.
Verify: `make test-db`, or `make serve` over a seeded database and
`curl -G --data-urlencode "q=cap table" localhost:8000/search` (top document score `0.7`).

## TASK-049

**2026-12-12 · Embedding model benchmark: keep bge-small; int8 multilingual-e5-small if
multilingual becomes a requirement.** `make eval-embeddings` (opt-in, not in CI) plans candidates
from fastembed 0.9.1's `list_supported_models()` and lists every model it does not run with the
reason. It downloads weights to `~/.cache/fastembed` and runs each model in its own worker
process. Each worker uses one fresh database per dataset, migrated in memory with the model's
`vector(N)`, and sends the seed and every query through the production pipeline with the model's
own prefixes. It sweeps the semantic floor 0.30-0.90 on golden only (D-074). New fictional
multilingual set `evals/datasets/search_multilingual.json`: 32 queries in es/fr/de/ro/en, six
non-English documents and one negative per language. The search lab's adversarial set is not committed, so it is not part of the run. [Report](evals/2026-12-12-embeddings.md),
21 runs, about 3 minutes with weights cached. Baseline: golden 18/18, held-out MRR 0.84,
multilingual MRR 0.32, 266 MB Vercel bundle. No English candidate that fits Vercel beats it by
two held-out queries without new false positives, so production is unchanged (D-073). The int8
`multilingual-e5-small` (custom registration, 384 dimensions, 334 MB bundle) reaches
multilingual MRR 0.63 and held-out 0.94 at floor 0.80. Its migration sketch is in the report.
`evals/runner.py` now exposes `seed_fixtures` and `score_queries`, so one seed can be scored at
many floors. Production code, migrations and settings are untouched.
Verify: `make eval-embeddings EMBED_MODELS="BAAI/bge-small-en-v1.5 (production),Xenova/multilingual-e5-small"
EVAL_OUT_DIR=/tmp/emb`, then read `/tmp/emb/<date>-embeddings.md`.

## TASK-044

**2026-12-12 · Per-key rate limits in Postgres and a document cap.** With keys configured, each
key may send `SEARCH_API_READS_PER_MINUTE` (60) `GET` requests per clock minute and
`SEARCH_API_WRITES_PER_HOUR` (30) other requests per clock hour (D-069). The next request gets a
`429` problem with `Retry-After` and the wait in `detail`, before the route runs. Counts live in
the new `rate_limit_windows` table (migration `0010`): one upsert per keyed request, keyed by the
key's SHA-256 fingerprint, which also deletes that key's older windows. A second key keeps its
own budget, and two app instances share one count. A lost database connection during the check
is a `503`, any other database error a `500`; the route never runs and the key check stays
first. Keyless local mode and public paths are not counted. Uploads beyond
`SEARCH_API_MAX_DOCUMENTS` (500) stored documents get `409 Document limit reached` before any
summary or embedding work; deleting a document makes room (D-070). `/openapi.json` lists the
`429` on every keyed operation and the `409` on uploads. The disposable demo stack and the
recovery drill raise both budgets, because they seed and test with one key in seconds. Runtime
check (uvicorn on Postgres, two throwaway keys, budgets 3 reads and 4 writes, cap 1): the fourth
search got `429` with `Retry-After: 9`, the other key `200`, a wrong key `401`; the second
upload `409`, a delete `204`, the fifth write `429`. The table held one row per key and bucket.
With the database stopped a keyed search got `503`. Neither key nor fingerprint appeared in the
server log.
Verify: `make test-db`; `SEARCH_API_API_KEYS=k SEARCH_API_READS_PER_MINUTE=2 make serve`, then
three `curl -H 'X-API-Key: k' localhost:8000/search?q=ada` → `200`, `200`, `429`.

## TASK-040

**2026-12-12 · Search matching is tested in Postgres only; the search Fakes are scripted.** The
in-memory candidate Fakes return what a test scripts for a query (`script(query, *candidates)`),
ordered and capped like the SQL (D-063). `search/trigram.py`, its unit tests and the db parity
test are gone, and so are the Fakes' word-start, FTS, rank and snippet imitations (276 → 149
lines across the two modules). An unscripted query is a plain case-insensitive substring match,
so fakes mode still works for a demo. The shared contract suites keep only what a scripted Fake
can honour (blank query, pool order and cap, semantic best chunk); every matching case moved into
the Postgres classes in `tests/db`, and the app-level matching cases of the unit search tests
moved to `tests/db/test_search_api.py` (trimmed and case-insensitive `VINEYARD`, names above
descriptions, an unrelated query, `John`/`Rossi address proof`, seven more odd inputs, and the
Noah Wealthy near miss). The unit search tests now script their candidates; the brief's two
examples stay pinned at unit (scripted, with the concept-map phrases asserted), db and e2e level.
Runtime check (uvicorn in fakes mode, golden seed through the API): `NevisWealth` → John Doe at
0.8 by email; `address proof` → the utility bill first with `utility bill`, `electricity bill`;
`Rossi` → Sofia, then her certificate; `Jon Doe` → `[]` (typos are Postgres-only).
Verify: `make test && make test-db`; `SEARCH_API_USE_FAKES=true make serve`, then
`uv run python -m search_api.seed` and `curl "localhost:8000/search?q=NevisWealth"`.

## TASK-043

**2026-12-12 · Client fields take the brief's shapes (API 0.4).** A social link is now any
non-blank string, trimmed, ≤ 2,048 chars: `linkedin.com/in/jd`, `@jd` and `https://x.com/jd` are
all `201` and returned as sent. `null` or an omitted list is `[]`. Blank and over-long links are
still `422` naming `social_links.N`. `/openapi.json` shows `format: email` on `email`. A client
without a description is returned with `"description": ""` on create, read and search, where 0.3
returned `null`. That is a contract change, so the version is 0.4.0 (D-068). Rows stored with a
NULL description read as `""` through the same domain type, so no migration was needed. The
request schema documents `null` as accepted; the response schema types `description` as a
string. Runtime check (uvicorn on Postgres, fake embeddings): the three link shapes were stored
verbatim in `clients.social_links`. A null-only POST stored `''` and `{}`. A row set back to
NULL by hand read as `""` from `GET /clients/{id}` and `/search`. The golden data uses only
URLs, and the playground and seed need no change: the playground never shows links and treats
an empty description like a missing one.

## TASK-046

**2026-12-12 · Concept-map gaps filled, checked on held-out queries.** Concept map
`2026-12-12.2` (D-072) adds the purposes `ID`/`identification`, `evidence of address`, `lease`, US
`driving license` spellings, `PEP`, `IPO`/`stock options`/`share options` and `wealth source`.
Words such as `docs`, `documents`, `copy` and `scan` no longer count as required context. Words
that already name evidence (`id card`, `lease agreement`) still never expand. A new held-out set
(`evals/datasets/search_heldout.json`, 17 fictional queries over the golden seed) was committed
before the change. `make eval` now takes `EVAL_DATASET=<json>`. [Report](evals/2026-12-12-search-concept-map-gaps.md):
held-out 5/17 → 15/17 (recall@5 0.25 → 0.88, MRR 0.25 → 0.84). Golden is identical (18/18).
The lab's adversarial set went 25/40 → 33/40. `identity documents` (plural) and `employee stock
options` (required context the grant letter lacks) still miss; they were not tuned on the
held-out set.
Verify: `make eval EVAL_DATASET=evals/datasets/search_heldout.json`;
`curl -G --data-urlencode "q=ID docs" localhost:8000/search` → the driving licence and passport.

## TASK-039

**2026-12-12 · One cursor rule for every search.** `type=client` search now pages the same ranked
window as mixed and document search (D-062): up to 200 hits, an offset cursor bound to the query,
type and ordered hit ids, `422` when the window changed, and `X-Search-Window: 200` on every
search response. A client cursor is therefore rejected once a new matching client enters the
window, as a mixed cursor already was, and client-only search stops after 200 hits instead of
walking every match. The client channel takes up to 200 candidates in every search (was 120).
`ClientPosition`, the row-comparison SQL with its sentinel start key and the `after` parameter of
both client adapters are deleted; document lists keep their keyset cursor. `docs/api.md` states
the rule once. `make eval` is identical to the TASK-038 report (18/18, MRR 0.97, recall@5 1.00),
so no new report was committed.

## TASK-038

**2026-12-12 · Client substrings match at word starts.** A query term now counts toward the
`0.8` substring tier only when it starts a word of the first name, last name or email, and the
email's top-level domain is not a word to start (D-061). `q=ann` finds Ann (exact) and Annabel,
no longer Joanna or Hannah. `q=a` on the seed data returns the two clients with a word starting
with `a` (Akira Tanaka, Liam O'Connor's `architects`), where before it returned all eight. `q=com`
returns nothing, where before it returned every `.com` client. `NevisWealth`, `neviswealth.com`,
`@neviswealth.com`, `john doe`, `jo` and `a.tanaka` match as before. Both adapters build the same
patterns; Postgres keeps the GIN-served `LIKE` anchor and rechecks with bound regexes.
[`make eval`](evals/2026-12-12-search-word-starts.md) is identical before and after (18/18,
MRR 0.97, recall@5 1.00). On 20k synthetic clients, substring rows dropped: `a` 20,012 → 2,671,
`ann` 4,005 → 1,335, `com` 2,863 → 0. EXPLAIN still shows the Bitmap Index Scan on
`clients_search_identity_trgm_idx` for terms of three or more characters. The playground browser
check and demo recording page over `q=income` (six mixed hits), because `q=a` no longer fills
two pages of clients. The committed demo videos still show the old `q=a` page.

## TASK-037

**2026-12-12 · Reviewer keys checked once, in one middleware.** `RequestGuard`
([`web/auth.py`](../src/search_api/web/auth.py)) replaces the custom `APIRoute` class. It checks
`X-API-Key` once per request, before any body is read, and caps bodies at 1 MiB (D-060). A POST
now compares the key against each configured key once instead of twice. With keys configured,
every path except the docs, health check and playground needs a key, so an unknown path without
one is a `401`. An accepted key leaves its SHA-256 fingerprint on `request.state` for a later
per-key stage. Runtime check (uvicorn, Fakes, throwaway key): no, wrong or repeated key → `401`
with `WWW-Authenticate: ApiKey`; right key → `201`/`200`; 1 MiB + 1 byte with the key → `413`
(plain and chunked), without it → `401`; malformed JSON without a key → `401`, with it → `422`;
`/health`, `/docs`, Swagger assets and the playground open; `/openapi.json` keeps the `ApiKey`
scheme on all eight data operations. Passed 721 unit tests locally and in Docker.

## TASK-036

**2026-12-12 · Eval tooling out of the runtime package.** The golden runner, metrics, report,
scorers, Groq holdout and Opus judge moved from `src/search_api/evals/` to the top-level
[`evals/`](../evals/) package beside its datasets (D-059). The runtime image, the wheel and the
Vercel stage no longer carry them. `make eval`, `make eval-scorers`, `make eval-holdout` and
`make eval-judge` keep their commands. `make eval` reproduced the committed report (18/18,
MRR 0.97, document recall@5 1.00) and `make eval-scorers` scored 3/6 extractive cases as before.
A unit test pins the boundary in both directions.

## TASK-035

**2026-12-12 · Database errors: 503 only for a lost connection.** A connection failure on
create, read or search still answers `503`. A SQL, schema or data error now answers the generic
`500` and logs its type, e.g. `unexpected UndefinedColumn during GET /search`. Before, it was a
retryable `503`. [`pooled_connection`](../src/search_api/db/pool.py) is the one mapping (D-058).
Runtime check against Postgres: a dropped `search_tsv` column gave `500` on `/search`, and a
stopped database gave `503` on search, list and create. Passed 708 unit and 137 database tests
locally and in Docker.

## TASK-034

**2026-12-12 · Self-hosted Swagger UI.** The API serves the Swagger scripts and stylesheet on the same origin.
The hosted checks verify all three assets. Chromium rendered all nine operations
with external requests blocked, opened Authorize and executed GET /health.
Passed 705 tests locally and in Docker.

## TASK-033

**2026-12-12 · Playwright demos and README.** [Four captioned videos](../README.md#demos) show search, sample data,
edge cases and recovery. Recreate them with `make record-demos` on a disposable
stack. All four passed browser assertions and full video decoding. The two
README excerpts and [nine search examples](examples.md) matched the live API.
Passed 704 tests locally and in Docker.

## TASK-032

**2026-12-12 · Nevis Search API identity.** The page and documentation use the Nevis name and
a dedicated reviewer alias. Checked the public title, asset loading, exact origin
protection and Chromium flows. Passed 703 tests locally and in Docker.

## TASK-031

**2026-12-12 · Browser playground.** Use the root page to run searches, inspect responses,
create fictional records or delete them with confirmation. Keys stay in memory.
The disposable Chromium suite exercised success and error paths and the narrow
layout. Passed 702 unit tests locally and in Docker and 43 HTTP checks.

## TASK-030

**2026-12-12 · Permanent client and document deletion.** [API 0.3](api.md#permanent-deletion-in-api-03)
returns empty 204 on deletion. Both operations use the existing shared access
policy. Postgres cascades remove owned rows and chunks. Reindex skips records
removed during inference. The [local walkthrough](demo.md) passed 43 checks.
All 700 unit tests passed locally and in Docker, 132 database tests passed and
two real embedding integrations passed. Two optional Groq tests skipped without
a key. No deployment or changes to hosted records.

## TASK-029

**2026-12-12 · Hosted assignment walkthrough and error recovery.** [Demo paths](demo.md) cover 40 cases on Vercel 0.1.0 and 42 on isolated Docker
0.2.0. Local SQL confirmed the new record and index. Health and client search
returned 503 during the local outage and 200 after reconnecting. Passed 686 unit
tests locally and in Docker, 130 database tests and four keyed integrations.

## TASK-028

**2026-12-12 · Bounded paging and assignment recheck.** The [original brief review](requirements-review.md) and [load check](evals/2026-12-12-search-pages.md#scale-check)
cover 3,000 matching clients and 1,000 tied documents. API 0.2 requires inventory
consumers to follow X-Next-Cursor. Seed and reindex handle bounded batches.
Passed 661 unit tests locally and in Docker, 130 database tests, four keyed
integrations, 18 golden queries and eight read-only checks on the existing deployment.

## TASK-027

**2026-12-12 · Held-out prompt and model comparison.** All 96 calls completed on 12 unseen fictional documents.
All variants passed the amount and date checks. The revision reduced distractor
mentions on both models. See the [benchmark](evals/2026-12-12-holdout.md) for
limits. Kept the current prompt and model. All 646 unit tests passed locally
and in Docker, and all four keyed integrations passed.

## TASK-026

**2026-12-12 · Deterministic scorer audit.** [Results and rerun commands](evals/2026-12-12-scorers.md)
cover typed labels, no-match denominators, duplicate hits, mixed expectations and
six summary and tag cases. One baseline and four corrected runs agreed on the
recorded rankings. Both brief examples ranked first. Replayed four saved Groq
generations and tested both prompts on fresh output without Opus. The revision
kept all required details but still quoted the superseded amount. No app changes.
639 unit tests passed locally and in Docker, 127 database tests and all four
keyed integrations passed.

## TASK-025

**2026-12-12 · Advisory quality checks.** Run `make eval-judge` with a signed-in Claude CLI.
Compare with `make eval-judge EVAL_GROQ=1 EVAL_LABEL=groq` when a Groq key is configured.
[The results](evals/2026-12-12-judge.md) show how the extractor missed a correction and
how the model handled the same notice. Identical search results received different grades.
The deterministic `make eval` still passed all 18 queries. Local and Docker checks passed
with 594 unit tests, and all four keyed integration tests passed.

## TASK-024

**2026-12-12 · Reviewer demo regression.** All [scope targets](SCOPE.md#quality-targets)
passed on `30187ea`. The [interrupted seed](requirements-review.md#hosting-follow-ups)
now recovers the three missing documents. The client schema caveats still apply.

### Clean clone and interrupted imports

In a clean local clone without a `.env` file, run `make seed` with no keys in a disposable
Compose project. For each partial case, start with an empty database and POST the
indicated [fixtures](../evals/datasets/search_golden.json) before running the command.

| Starting fixtures | Clients added | Documents added |
|---|---:|---:|
| Empty | 8 | 18 |
| Complete | 0 | 0 |
| First client only | 7 | 18 |
| First client and one of three documents | 7 | 17 |
| Repeat after repair | 0 | 0 |

SQL matched all 26 reported IDs to the expected fields and owners, with no duplicates.
Each fixture document had a nonempty extractive summary and one nonzero 384-dimensional
vector. The last two runs included another client with a document and an extra document
under the first client, bringing totals to 9 clients, 20 documents and 20 chunks.
All pre-existing rows, including their Postgres `xmin` values, stayed identical.
The electricity bill ranked first after each run.

### Recovery and hosted access

- [Local drill](deployment.md#rehearse-locally) via `bash scripts/rehearse.sh` kept
  `r1` active through a seed conflict on `0009_search_tags`. The retry added 6 clients
  and 15 documents, then zero. A semantic request to `r2` returned 401. The drill
  rejected both the retired key generation and an incompatible schema. Corrected
  `r3` returned 200 with the current key and 401 with both unwanted keys. All eight
  checks passed. The migration ledger and completed row hashes stayed unchanged.
- [Hosted checks](deployment.md#try-the-reviewer-api) via `make test-live` passed
  8/8 on the verified production alias using GET only. Health and Swagger were
  public. Missing and invalid keys each produced a 401 problem with the `ApiKey`
  challenge. The expected client ranked first and the bill and semantic grant
  ranked in the top three. Both paraphrase results matched the stored grant ID
  and summary. The unrelated query returned an empty list. First and repeat
  semantic requests took 7.606 s and 0.125 s including network time. Worker
  and database idle times were unknown.

### Tests and search quality

- `make check`, `make test`, `make docker-test` and `make test-db` passed with
  545 unit tests per platform and 127 database tests. The keyless `make test-integration`
  run passed both local tests and skipped two Groq tests. A separate keyed run
  on the same revision passed all four, including both fictional uploads.
- `make eval EVAL_OUT_DIR="$(mktemp -d)"` passed 18/18 without tags. Both brief
  targets ranked first. Document recall@5 was 1.00, MRR 0.97 and client top-1
  accuracy 1.00. These queries informed tuning.
- On the clean 8-client, 18-document stack, warm up with all 18 queries once.
  Then run ten sequential passes of `GET /search` through one local HTTP client.
  The 171st fastest of 180 responses took **131 ms** (p95, target <300 ms).
  Other Docker checks were running concurrently. All 180 returned 200.

Reviewed the full diff from `03cfcbd` against the [rubric](../.agents/docs/review.md)
and the design checklist. No blocking findings or new refactor deferrals.
Decisions D-044–D-046 still apply. Use one importer at a time.

## TASK-023

**2026-12-12 · Release recovery.** Ran [the disposable drill](deployment.md#rehearse-locally)
with `bash scripts/rehearse.sh`. Before writing the procedure, reproduced a
`SeedError` on a changed input and a first semantic HTTP 401 after promotion.
A fresh run also passed with invalid inherited Compose, Docker and API targets.

- The ledger matched all nine migrations through `0009_search_tags`. The
  conflict left `r1` serving and 2 fixture clients with 3 documents committed.
  Restoring the input added 6 clients and 15 documents. A repeat added zero.
- `r2` accepted an unintended generation. Previous `r1` still accepted the
  retired key. The drill rejected `r1` and a simulated stale migration list
  independently. Neither refusal moved the alias.
- Corrected `r3` returned 401 for both unwanted keys and 200 for the current
  key. Public readiness, Swagger, both challenges, the client in first place,
  the utility bill and semantic grant in the top three, matching summaries and
  an empty unrelated search passed. First and repeat semantic requests took
  253 ms and 8 ms locally. These are individual samples after access probes.
- Hashes of the unrelated client, document and vector survived the conflict and
  retry. All 9 clients, 19 documents and 19 chunks stayed identical through
  the repeat and routing changes. The ledger stayed fixed.

`make check`, `make test`, `make docker-test` and `make test-db` passed with
545 unit tests per platform and 127 database tests. No production changes,
hosted calls or external adapter changes.

## TASK-022

**2026-12-12 · Interrupted demo seed.** Reproduced the [original failure](requirements-review.md#hosting-follow-ups)
in disposable Compose before changing the seed. Starting with only John, the old
command exited successfully with 8 clients, 15 documents and none for John.
Both the keyless Compose seed and the protected in-process command now verify
the same [fixtures](../evals/datasets/search_golden.json) through the public API.
No schema or API changes.

| Starting state | Clients created | Documents created | Already present (clients, documents) |
|---|---:|---:|---:|
| Empty | 8 | 18 | 0, 0 |
| John only | 7 | 18 | 1, 0 |
| John and his passport | 7 | 17 | 1, 1 |
| Complete | 0 | 0 | 8, 18 |

To replay, use an isolated Compose project and create the starting records from
the fixture file through the API. Run `make seed` twice, or set `SEED_MODEL_DIR`
to the pinned model and `SEARCH_API_DATABASE_URL` to that project's local Postgres
for the in-process command. Leave Groq disabled. Both runs produced the table above.
SQL checks found all 18 documents with matching owners and content, nonempty
summaries and 18 nonzero 384-dimensional chunks. Existing row hashes stayed
unchanged. The utility bill ranked first for `address proof`.

Both commands failed safely on a conflicting passport. The release script stopped
at the real in-process seed against local Postgres before calling a stand-in for
Vercel. No hosted writes. The [seed tests](../tests/unit/test_seed.py) cover
ambiguity, malformed responses, transport failures and redirects. Evaluation
continues to reject an existing client even when it has no documents.

`make check`, `make test` and `make docker-test` passed with 545 unit tests on
each platform. All 127 database tests and both local integration tests passed.
Two Groq tests were skipped with no key configured. `make eval` passed 18/18
with document recall@5 of 1.00, MRR of 0.97 and client top-1 accuracy of 1.00.

## TASK-021

**2026-12-12 · Reviewer checks.** All eight [live checks](../tests/live/test_smoke.py)
passed on a [disposable stack](deployment.md#repeat-the-checks-on-a-disposable-stack)
with 8 clients and 18 documents and on the verified production alias. Public health
and Swagger worked. Missing and invalid keys each received a 401 problem and an
`ApiKey` challenge. The original examples passed, both paraphrase searches found the grant
in the top three with matching stored summaries, and the unrelated search returned
an empty list.

| Semantic search | First | Repeat |
|---|---:|---:|
| Disposable Compose | 26 ms | 7 ms |
| Production, `make test-live` | 163 ms | 105 ms |

These are single observations. The hosted checks sent only GET requests.
`make check && make test` and `make docker-test` passed with 503 unit tests on
each platform. Controlled failures included a redirect, timeout, missing target,
stale summary and malformed response under verbose pytest output.

## Hosting review and planning · 12 December 2026

[Rechecked the assignment](requirements-review.md) against `03cfcbd`. A clean seed
worked. A retry after creating only the first client omitted three documents.
[PRD 005](../.prds/005-hosting-reliability.md) adds four planned tasks, 021–024.
The review changed no application code, hosted data or deployment settings.

## TASK-020

**2026-12-12 · Submission and regression.** The [scope checklist](SCOPE.md)
links all 13 requirements to tests, results and documentation. The [reference](api.md)
matches the seven operations and response codes in the live schema.

| Verification | Observed |
|---|---|
| `make check && make test`, `make docker-test` | Formatting, lint and types passed. 483 unit tests passed on each platform. |
| `make test-db` | 127 passed against disposable Postgres. |
| `make test-integration` | 4 passed, including two fictional uploads with real Groq summaries and tags. |
| `make eval` | 18/18 passed. All ranks and metrics matched the [extractive run](evals/2026-12-12-search-no-tags.md). Recall@5 1.00, MRR 0.97, client top-1 1.00. |
| `make test-live` | 5 passed. After rotation the previous key returned 401 and the replacement returned 200. Reviewer materials stayed outside git. |
| [Nine example searches](examples.md) | The live and keyless local APIs matched all shown fields and result order, including eight 200 responses and one 422. |

A fresh local clone of main at `19d44d4` ran `docker compose up -d --build --wait`
and `make seed` with isolated ports, an empty volume, no `.env` and no API keys.
Postgres held 8 clients and 18 documents with extractive summaries and 384-dimensional
vectors. A second seed added zero rows. John Doe and the March electricity bill
ranked first for `NevisWealth` and `address proof`, respectively.

The [review](../.agents/docs/review.md) since scaffold `e30d79f` found a local
Uvicorn access log containing a fictional email query. A regression test failed
before the fix. After rebuilding with D-043, the same search returned 200 and
the marker was absent from both Compose and `make serve` logs. The keyless
rebuild also passed all nine examples. A single host HTTPX client issued the
18 golden queries ten times sequentially after warm-up. The 171st of 180 sorted
HTTP response times was **23.0 ms**. This measures warm local requests only.

No blocking findings remain. Keep migrations serial and check for missing
documents if a seed is interrupted, as described in the [release guide](deployment.md#release-and-rotate).

## 2026-12-12 — TASK-019 Protected Vercel and Neon deployment

[`make deploy`](deployment.md) applied nine migrations and loaded 8 clients and
18 documents. A second seed created zero rows. Neon contained all three extensions
and 18 distinct documents with 384-dimensional vectors and extractive summaries.
All five `make test-live` checks passed. Anonymous search returned 401. In Chromium,
Swagger **Authorize** enabled a 200 search for `NevisWealth` with John Doe first.

`git grep -IlE` found no tracked Neon connection strings, Groq token patterns,
long literal reviewer key assignments or private key headers. Only `.env.example`
matched the tracked environment file check.

## 2026-12-12 — TASK-017 Vercel embedding preview

[Two protected previews](deployment.md#vercel-embedding-measurements) returned
384-dimensional unit vectors for `address proof`. The bundled model loaded in
0.34 s. The first HTTP request took 3.36 s. D-041 records the choice for TASK-019.
[Repeat the measurements](deployment.md#repeat-the-comparison) with a disposable
probe. All temporary deployments and the automation credential were removed.

## 2026-12-12 — TASK-018 Optional reviewer API keys

Follow the [local demo](development.md#optional-api-keys) to enable authentication and
run `make seed`. All six data operations returned 401 with the same problem body and
`WWW-Authenticate: ApiKey` for missing and incorrect credentials. The two POSTs rejected
malformed JSON before validation. A valid key restored the normal 422 for the same body.
The Compose logs contained none of the keys. Health and docs stayed public.

Swagger UI in Chrome sent the second configured key after **Authorize**. Searching for
`NevisWealth` returned John Doe first. The first key found the electricity bill for
`address proof`. The database held 8 clients and 18 documents after two seed runs.
Clearing the keys restored open access. The protected `make eval` run passed 18/18 queries.

## 2026-12-12 — TASK-016 Summary regression

On an isolated Compose stack, upload the fictional `jd_utility` bill from the
[golden dataset](../evals/datasets/search_golden.json) once per configuration.
All three uploads returned 201.

| Configuration | `summary_source` | Summary check | Tags |
|---|---|---|---|
| No key | `extractive` | First three sentences, ending with the due date | `[]` |
| Live Groq | `llm` | Correct address, $84.20 and 20 April 2024 due date | `utility bill`, `proof of address` |
| [Groq unreachable](design-notes.md#task-016--simulating-a-groq-outage) | `extractive` | Identical to the no-key summary | `[]` |

Postgres and `GET /documents/{id}` matched the returned summary, source and tags in
all three cases. Searching for `address proof` returned each stored summary. Only the
Groq result included `tags` in `matched_fields`.

Repeat with `make check && make test && make docker-test && make test-db` and
`make test-integration` with `SEARCH_API_GROQ_API_KEY` set.

## 2026-12-12 — TASK-015 Search document tags

[ADR 0004](adr/0004-search-tags.md) records the decision. A live Groq upload returned
201 with `utility bill` and `proof of address`. Postgres stored both at weight B and
`address proof` reported title, content and tags. A no-key upload returned 201 with
empty tags. Migration 0009 preserved the search vectors of all 18 unkeyed documents.

Compare `make eval` with `make eval EVAL_WITH_TAGS=1` using a Groq key. Both
[runs](evals/2026-12-12-search-tags.md) passed 18/18. Repeat checks with
`make check && make test && make docker-test && make test-db && make test-integration`.

## 2026-12-12 — TASK-014 Optional Groq summaries

Run `make test-integration` with `SEARCH_API_GROQ_API_KEY` to verify two fictional documents.
Without a key the Groq tests skip. A live upload of the utility bill returned 201 with source
`llm`, $84.20 and the correct due date. A 1 ms deadline on the grant returned 201 with source
`extractive`. Reads and Postgres matched both responses. The unkeyed Compose API also stored
the expected local extraction. [ADR 0003](adr/0003-groq-summaries.md) covers the trade-offs.

Repeat with `make check && make test && make test-db && make test-integration && make docker-test`.

## 2026-12-12 — TASK-013 Offline document summaries

Run `make up` on an existing volume or `make seed` on a fresh one. Compare the summary in
`GET /documents/{id}` with the electricity bill for `address proof` and the RSU grant for
`employee shares vesting`. Upgrading from migration 0007 preserved all 18 seeded documents.
Every summary matched the local extractor, with lengths from 88 to 204 characters. A scripted
timeout still returned a 201 with an extractive summary. See [ADR 0002](adr/0002-summaries-at-ingest.md).

Repeat with `make check && make test && make test-db && make test-integration && make docker-test`.

## 2026-12-12 — TASK-012 Hybrid search regression

Run `make seed` on a fresh Compose stack and replay the nine [search examples](examples.md).
Both assignment examples rank first. A blank query returns a field error with status 422.
All 18 queries in the [final evaluation](evals/2026-12-12-search-prd-002.md) retained their
TASK-011 ranks. Warm HTTP p95 was 18.5 ms for 180 searches. [ADR 0001](adr/0001-hybrid-document-search.md)
records the shipped fusion rules. No ranking or API changes.

Repeat with `make check && make test && make test-db && make test-integration && make docker-test && make eval`.

## 2026-12-12 — TASK-011 Hybrid search with local embeddings

New documents and their vectors commit together. For an existing Compose volume, run
`make up && make reindex`. For a new one, run `make seed`. Search for
`employee shares vesting` to see the RSU grant letter, or `quantum chromodynamics` to get
an empty list. `make test-integration` exercises the real model over throwaway Postgres.
The [golden evaluation](evals/2026-12-12-search-hybrid.md) passed 18/18 with recall@5 1.00,
MRR 0.97 and client top-1 1.00. D-036 records the relevance floor and ranking trade-offs.

## 2026-12-12 — TASK-010 Concept-map query expansion: `address proof` finds the utility bill

Documents can now be found by what they are *for* (D-035). `search/concept_map.py` (pure,
versioned `2026-12-12.1`) maps purpose phrases of 6 wealth/KYC concepts (proof of address,
identity, income, source of wealth, risk profile, estate planning) to evidence phrases;
`expand(q)` is directional, matches whole words in order and keeps the other query words as
required context. The document port takes `expansions`: Postgres matches evidence with
`phraseto_tsquery` && `plainto_tsquery(context)`, OR-ed by the new `tsquery_or_agg` aggregate
(migration `0006`) so the GIN index still serves; rank adds half the summed evidence `ts_rank`.
Hits report the evidence that matched in `matched_terms` (`["utility bill", "electricity
bill"]`) and mark it in the snippet. `fold()` moved to the pure normalizer (refactor commit).
Eval [`docs/evals/2026-12-12-search-concept-map.md`](evals/2026-12-12-search-concept-map.md):
recall@5 0.17 → 0.89, MRR 0.56 → 0.91, 17/18 pass (paraphrase left for TASK-011). Verify:
`make up && make seed`, then `curl -G --data-urlencode "q=address proof" localhost:8000/search`
→ the electricity bill first; `q=proof of income 2023` → only the 2023 tax return;
`q=utility bill` → the bill only. Gates: `make check && make test && make test-db && make
docker-test`; `make eval`.

## 2026-12-12 — TASK-009 Search eval harness: `make eval`, baseline report

`make eval` recreates a throwaway Postgres (compose `evaldb`, port 55434, tmpfs), then
`python -m search_api.evals` migrates it, seeds the golden dataset through the API and runs every
golden query through `GET /search` in process with the real adapters (D-034). It writes
`docs/evals/<date>-search.md` (SCOPE targets, per-query ranks and top results, failing
expectations) and `.json` (same data, for diffs). New package `search_api/evals/`: `golden.py`
(typed queries; unknown keys, misspelt or conflicting expectations and duplicate ids refused),
`metrics.py` (pure: recall@k, reciprocal rank, expectation checks incl. `expect_empty`, summary),
`report.py` (targets, markdown, writing), `runner.py` (seed + search via httpx; refuses a
non-empty database), `__main__.py` (CLI, labelled `eval failed: …` exits). Baseline committed:
`docs/evals/2026-12-12-search.md` — document recall@5 0.17, MRR 0.56, client top-1 0.86 (all
below target), 11/18 queries pass; failing: `address proof`, `proof of residence`, `identity
document`, `proof of income`, `source of wealth`, `employee shares vesting`, `risk appetite`.
Verify: `make eval` (prints the three metrics and the two file paths; the container is removed
after). Gates: `make check && make test && make test-db && make docker-test`.

## 2026-12-12 — TASK-008 Document keyword search: FTS, highlights, mixed results, type and limit

`GET /search` now returns documents too, in one list with clients (D-033). Migration
`0005_document_search` adds the `search_english` text search configuration (English stemming,
accents ignored) and a generated, GIN-indexed `documents.search_tsv` (title weight A, content C),
so a document is searchable as soon as `POST` returns. New: `DocumentCandidateRepository` port
with a Postgres adapter (`search/postgres_documents.py`: `plainto_tsquery`, `ts_rank`, per-field
`ts_filter`, `ts_headline` on the 50-pool) and an in-memory Fake, held to one contract suite;
`rank_documents` (scores normalised to the best document) and `merge` (score, ties → clients,
newest; `limit`) in the pure ranker; `type` and `limit` query params (`422` problem when invalid);
the response is a discriminated union `ClientHit | DocumentHit`. Document hits carry `client_id`,
`content_preview` (≤ 300 chars), `matched_fields` and a `<mark>`ed `highlight`, never the content.
Verify: `make up && make seed`, then `curl -G --data-urlencode "q=cap table" localhost:8000/search`
(cap-table document first, `highlight` marks `cap table`), `q=Rossi` (Sofia Rossi `1.0`, then
"Certificate of inheritance"), `&type=document`, `&limit=1`, `&limit=101` (→ `422`). Gates:
`make check && make test && make test-db && make docker-test`.

## 2026-12-12 — TASK-007 Client ranking: typos, accents, tiers, description FTS

`GET /search` ranks clients by their strongest match (D-032): exact email / name / full name in
either order `1.0` > every query term in a name or the email `0.8` > trigram typo on the full name
or email words `0.5–0.7` (`Jon Doe` → John Doe 0.61, Jane Doe 0.58) > description words via English
FTS `0.4`. Accents and case are folded (`search_fold` = `lower(unaccent())`). Migration
`0004_client_search` adds generated folded columns and four GIN indexes. New pure modules:
`search/matching.py` (tier rules from measured signals), `search/trigram.py` (pg_trgm
`similarity` for the Fake, parity-tested against Postgres). Every golden client query is a hard
assertion in the db lane. Verify: `make up && make seed`, then
`curl -G --data-urlencode "q=Jon Doe" localhost:8000/search` (John Doe first, `fuzzy` score
0.61), `q=maria garcia` (`1.0`), `q=vineyard` (Sofia Rossi, `0.4`). Gates: `make check && make test
&& make test-db && make docker-test`.

## 2026-12-12 — TASK-006 Client search tracer: `GET /search` finds NevisWealth

`GET /search?q=` returns a JSON array of typed client hits `{type: "client", score,
matched_fields, matched_terms, client}`. Matching (D-031): the whole query as a case-insensitive
literal substring of first/last/full name, email (also its local part and domain as words) and
description; name/email hits (`0.8`) rank above description-only hits (`0.5`), ties newest first,
20 max. `q` missing, blank or over 200 characters after trimming → `422` problem+json; symbols-only,
SQL-ish, `%`/`_`, emoji or NUL input never fails and never matches everything; database down →
`503`. New: `search/` (normalizer and ranker pure; candidate port with in-memory and Postgres
adapters held to one contract suite; service), `web/search.py`, OpenAPI `search` tag + hit schema.
Brief example asserted in the db lane over the seeded golden data.
Verify: `make up && make seed`, then `curl -G --data-urlencode q=NevisWealth localhost:8000/search`
→ John Doe, `matched_fields: ["email"]`. Gates: `make check && make test && make test-db && make docker-test`.

## 2026-12-12 — TASK-005 Regression gate for PRD 001 (core API and storage)

No new features. Full gate green (`make check`, `make test` 101, `make test-db` 26, `make docker-test`;
ruff/ty clean at the PRD base commit and now). On a fresh compose project: client `201` (names
trimmed, email kept as submitted), duplicate in other case `409`, bad body `422` with three field
errors; document `201` + `Location`, unknown and malformed client `404`, list newest first;
`/health` `200`, `503` problem+json with the db stopped (after the 5 s pool timeout, no stack trace,
log names only the cause class), `200` again once it restarts; `make seed` twice → 8 clients and
18 documents, second run creates nothing; `schema_migrations` = 0001–0003. Review walk over
`7978f8a..HEAD` found one material item, fixed test-first: `make migrate` logged Postgres's DETAIL
line, which quotes row values (the duplicated email when a unique index fails) — it now logs the
primary message and SQLSTATE only. Deferrals in the TASK-005 commit body.
Verify: the gate commands above; `make up && make seed` twice.

## 2026-12-11 — TASK-004 API docs, seed data, README Quick start

`/docs` (Swagger UI) and `/openapi.json` (valid OpenAPI 3.1) now show the service title and
description, tag descriptions, a summary and examples (the brief's `john_doe` / utility bill) for
every endpoint, and each endpoint's real error responses as `application/problem+json` with
example bodies; FastAPI's unused `HTTPValidationError` is gone. `docs/api.md` is the Markdown
reference (fields, rules, status codes, problem+json shape, curl examples). `make seed` brings the
stack up and posts the golden dataset (8 clients, 18 documents) through the API, printing fixture
key → id; a re-run skips existing clients (`409`) with their documents and creates nothing.
Verify: `make up && make seed` (twice: second run prints `0 clients and 0 documents created; 8
existing clients skipped.`), open `http://localhost:8000/docs`. Gates: `make check && make test &&
make docker-test`.

## 2026-12-11 — TASK-003 documents: create, read, list

`POST /clients/{id}/documents` → `201` with `id, client_id, title, content, created_at` (UTC) and
`Location: /documents/{id}`; unknown or malformed client → `404` problem; blank/missing title or
content, title > 300 or content > 100,000 chars → `422` with the field named. `GET
/documents/{id}` → `200`/`404`; `GET /clients/{id}/documents` → newest first, `404` for an unknown
client; database down → `503` on all three. Migration `0003_documents` adds the table with a
cascading FK to `clients` and a `(client_id, created_at DESC, id DESC)` index.
Verify: `make up`; create a client (`curl --json '{"first_name":"John","last_name":"Doe","email":"john@example.com"}' localhost:8000/clients`),
then `curl -i --json '{"title":"Utility bill","content":"Electricity bill for 12 Harbour Road."}' localhost:8000/clients/<id>/documents`
and `curl localhost:8000/clients/<id>/documents`; `make db-psql` → `select * from documents;`.
Gates: `make check && make test && make test-db && make docker-test`.

## 2026-12-11 — TASK-002 client validation, problem+json errors, `GET /clients/{id}`, `/health`

`POST /clients` enforces the field rules (trimmed non-blank names ≤ 100, valid email ≤ 254,
description ≤ 2,000, ≤ 10 http(s) links) and reports every bad field in one `422` `errors[]`.
Emails are unique ignoring case (migration `0002`, `409` problem) and returned as submitted.
`GET /clients/{id}` → `200` or `404` (unknown or malformed id). `/health` → `200
{"status":"ok","database":"ok"}` or `503` problem; compose's api healthcheck now uses it.
Unexpected errors → generic `500` problem; unknown routes/methods → `404`/`405` problem+json.
Verify: `make up`; `curl --json '{"first_name":"Maria","last_name":"Garcia","email":"Maria.Garcia@Example.com"}' localhost:8000/clients`
twice (→ `201`, then `409`); `curl localhost:8000/clients/abc` (→ `404`); `curl localhost:8000/health`;
`docker compose stop db && curl -i localhost:8000/health` (→ `503`). Gates: `make check && make test
&& make test-db && make docker-test`.

## 2026-12-11 — TASK-001 tracer: `POST /clients` persists to Postgres

`make up` builds and starts `db` + `api` (runtime image; migrates on start). `POST /clients`
returns `201`, a UUIDv4 `id`, the submitted fields, `created_at` and `Location: /clients/{id}`;
the row lands in `clients`. Invalid body → `422` problem+json with `errors[]`; database down →
`503` problem+json. New: `Settings`, composition root, async psycopg pool, SQL migration runner
(`make migrate`, `0001_init` enables `vector`/`pg_trgm`/`unaccent`), in-memory + Postgres client
repositories held to one contract suite, `make test-db` (throwaway Postgres on 55433), CI `db` job.
Verify: `make up && curl -i --json '{"first_name":"John","last_name":"Doe","email":"john.doe@neviswealth.com"}' localhost:8000/clients`,
then `make db-psql` → `select * from clients;`. Gates: `make check && make test && make test-db && make docker-test`.

## 2026-12-11 — Plan for the Nevis search API

Brief, scope (R1–R13), decision log (D-001…D-024), embedding and search-engine spikes, architecture
sketch, PRDs 001–004, tasks TASK-001…020, golden seed/eval dataset, local Postgres (`make db-up`).
Verify: `make next-task` shows TASK-001; `make db-up` starts Postgres with `vector`, `pg_trgm`,
`unaccent` available.

## 2026-12-10 — Scaffold

Agentic layer (AGENTS.md, `.agents/` skills, docs and scripts, `.claude/` symlinks and Stop hook)
and an empty Python 3.12 skeleton with a green gate (`make check && make test`, `make docker-test`,
CI).
