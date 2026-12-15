# Nevis Search API

Find clients by name, email or description, and find documents by what they prove.
For example, `address proof` finds a utility bill even when those words never appear together.

[Run locally](#quick-start) · [Review one client](docs/advisor-workflows.md) · [Prepare for a meeting](#prepare-for-a-meeting) · [Try sample PDFs](#try-sample-pdfs) · [Upload a file](#upload-a-file) · [Watch the demos](#demos) · [Try the hosted API](#reviewer-access) · [See JSON examples](#examples) · [Architecture](#architecture) · [Run tests](#run-tests) · [Evaluations and benchmarks](#evaluations-and-benchmarks) · [Explore the code](#project-guide)

## Architecture

```mermaid
flowchart TD
    caller["Playground · Swagger UI<br/>or API clients"] --> api["FastAPI"]
    api --> clients["Client records<br/>Read and write"]
    api --> ingest["Index documents<br/>JSON and small files"]
    api --> worker["Import large files<br/>Background worker"]
    api --> search["Hybrid search<br/>Keywords and vectors"]
    clients <--> db[("PostgreSQL<br/>pg_trgm · full-text search<br/>pgvector")]
    ingest --> db
    worker <--> db
    search <--> db
```

FastAPI runs locally in Docker or on Vercel with Neon Postgres. Search combines
client matches with documents found by keywords and similar passages. The same
local BGE model embeds passages and queries. At upload, the API
selects sentences for the summary by default. You can enable local Qwen or
hosted GPT-OSS on Groq instead.

For large files, a worker in the API saves progress in PostgreSQL. Search sees
the document only after the worker publishes it with all its passages.

[Follow a text upload](docs/architecture.md#what-gets-summarized-and-stored) · [Trace a file import](docs/architecture.md#file-imports) · [See how search works](docs/architecture.md#what-runs-on-each-search)

## Quick start

Start Docker and check that Docker Compose v2 and Make are installed.
Run this command from the repository root.

```sh
make seed
```

This builds the API, starts PostgreSQL, applies migrations and loads **8 fictional clients and
18 documents**. The first build downloads the embedding model. No local Python, API key
or `.env` file is needed. You can repeat the command safely.

1. Open the [local playground](http://localhost:8000/). Look for **API online**.
2. Select **NevisWealth**. Open **John Doe** and check the domain in his email.
3. Choose **Examples** → **address proof**. Expand **Why this matched** on the
   electricity bill, then open it to compare the summary with the original text.

**Searching for one client?** Open John Doe, check his email and choose
**Search this client’s documents**. Enter `proof of address`. Both keyword
and hybrid search limit results to the selected profile’s unique ID, even
when [two clients share a name](docs/demos/namesake-search.mp4). **All clients**
repeats the search across the workspace. This filter leaves permissions unchanged.
[See how to choose a profile, pass `client_id` and check a source](docs/advisor-workflows.md).

Prefer HTTP? In [local Swagger](http://localhost:8000/docs), expand **GET /search** →
**Try it out**, choose either example under `q` and select **Execute**.
Or [run the curl examples](#examples).

Check [local health](http://localhost:8000/health) for `{"status":"ok","database":"ok"}`.
When finished, `make down` stops the services and keeps your data. Use `make up` to
restart without seeding. See [local troubleshooting](docs/development.md#local-troubleshooting)
if a port is busy or the build fails.

### Local summaries with Qwen

The standard setup selects sentences locally. To generate summaries and tags with
**Qwen3 4B Instruct 2507**, start Ollama on the host and run the following with
Docker Desktop. The first command downloads and verifies about 2.5 GB of weights.

```sh
make qwen
SEARCH_API_LOCAL_QWEN=true make seed
```

For future restarts, set `SEARCH_API_LOCAL_QWEN=true` in your local `.env`.
Upload a **new** document and check for `"summary_source": "llm"`. Reseeding keeps
existing summaries. See [setup, fallback and troubleshooting](docs/development.md#local-qwen-summaries).

## Prepare for a meeting

In the [local playground](http://localhost:8000/), search for `Maria Garcia`,
open **María García** and check the email and client overview. Choose **Meeting prep**.

- Review the documents on file. Select **EUR 12,400** to see the closing balance
  in the bank statement. **Back to meeting prep** returns to the same entry.
- Select **June 2024** to check the statement date in the title.
- Check **Evidence to follow up**. If the list is incomplete, choose **Load more**
  until you have checked all pages. Switch to **Evidence** to see the supporting phrases.

The browser looks for phrases in stored titles and text. A category without a
match is a question for the meeting. It does not establish that a document
is missing. [See the matching rules and limits](docs/demo.md#meeting-prep).

## Try sample PDFs

Open **Sample generator → PDF samples** [locally](http://localhost:8000/#pdf-samples)
or [on Vercel](https://nevis-search-api.vercel.app/#pdf-samples). Click a title to
preview a fictional file or the arrow to download it. Both work without a key.

**Create PDF sample** saves Nora Reed with a unique email and uploads all three
files. On Vercel, use the reviewer key. This uses four writes and sends extracted
text to Groq when hosted generation is enabled. Try the suggested searches.

| File | Search for | What to check |
|---|---|---|
| [Bank statement](src/search_api/web/assets/samples/bank-statement.pdf) | `CEDAR2841` | The salary credit matches the payslip. |
| [Payslip](src/search_api/web/assets/samples/payslip.pdf) | `LARK6732` | Net pay is USD 4,200. |
| [Electricity bills](docs/samples/harbour-statements.pdf) | `HARBOUR2021` | Background indexing finds the last of 21 pages. |

Open **View client**, verify your sample email and delete that client to clean up.
The public PDFs are fixed demo assets. Uploaded originals are discarded after parsing.

## Upload a file

[Watch the 26-second PDF upload](docs/demos/file-upload.mp4) or follow these steps.

1. Open a client in the [local playground](http://localhost:8000/) or
   [hosted playground](https://nevis-search-api.vercel.app/). Choose **Add document**.
2. Drop in the [21-page sample PDF](docs/samples/harbour-statements.pdf) and select
   **Save document**. You can continue searching as the worker indexes the file.
3. Once ready, search for `HARBOUR2021`. That reference appears only on the final page.
   Choose **Page 21** to jump to the highlighted passage in the extracted text.
   This works for PDFs imported with page tracking. Older uploads need to be
   imported again for page citations. Delete your sample when done.

You can also paste text or upload a text PDF, DOCX or UTF-8 TXT up to **25 MiB**.
Scanned pages need OCR first. The API keeps extracted text and discards the original
file after assembly and parsing. Use fictional records. Hosted summaries send text to Groq.
See [limits and curl examples](docs/api.md#file-imports) and
[how the worker resumes](docs/architecture.md#file-imports). Compare
[synchronous and queued uploads](docs/evals/072-imports.md) or run
`make benchmark-imports` to reproduce the local measurements.

## Demos

**[Play all 16 demos in your browser](https://nevis-search-api.vercel.app/walkthroughs/index.html)** without an API key.
Start with [Create and find a document](docs/demos/local-start.mp4) for the local workflow.
All sixteen captioned MP4s show Playwright driving Chromium against a real local API and
PostgreSQL. Earlier clips may show a previous version of the interface.
The recordings use disposable data. No hosted credentials are needed to watch.

After cloning, open [docs/demos/index.html](docs/demos/index.html) in a browser to play
the whole collection offline. On GitHub, use the individual links below and choose
**Download raw file** if playback is unavailable.

| Watch | Time | What to check |
|---|---:|---|
| [Two clients named Alex Reed](docs/demos/namesake-search.mp4) | 16s | Choose by email and check which statement appears when you clear the filter. |
| [Review a new payslip](docs/demos/evidence-update.mp4) | 24s | Watch five follow-ups become three and verify net pay in the source. |
| [Check a bill for one client](docs/demos/scoped-pdf.mp4) | 21s | Compare both modes within Nora’s files, open page 21 and review her three documents. |
| [Meeting prep](docs/demos/meeting-prep.mp4) | 17s | Check María’s evidence gaps and verify the closing balance in her statement. |
| [Search one client](docs/demos/client-search.mp4) | 17s | Compare both modes within John’s profile and clear the client filter. |
| [PDF citations](docs/demos/pdf-citations.mp4) | 18s | Jump to page 21 and check the reference and amount due. |
| [Local happy path](docs/demos/local-start.mp4) | 29s | Create Mina Holt, add a bill, find it by purpose and remove the sample. |
| [Generate a PDF sample](docs/demos/pdf-samples.mp4) | 20s | Download a payslip, import three files and check the last bill. |
| [Upload a 21-page PDF](docs/demos/file-upload.mp4) | 26s | Drop a statement into the form, watch indexing, find the page 21 reference and clean up. |
| [Assignment examples](docs/demos/search.mp4) | 18s | Find John by email domain, inspect the bill’s JSON and see the evidence for `address proof`. |
| [Exact names and years](docs/demos/precise-search.mp4) | 19s | Search for `Doe`, then `John Doe`. Check María’s missing 2024 filing and open the 2023 return. |
| [Advisor review](docs/demos/advisor-review.mp4) | 21s | Check an address against its source and compare keyword and hybrid results. |
| [Search edge cases](docs/demos/edge-cases.mp4) | 18s | Try a misspelling, a description, filters, pagination and no matches. |
| [Error recovery](docs/demos/error-recovery.mp4) | 31s | Recover from a bad key (401), blank query (422) and duplicate email (409). |
| [Swagger retry](docs/demos/swagger.mp4) | 17s | Read a 422 error for a stale cursor, clear it and inspect the successful JSON response. |
| [Generate sample data](docs/demos/sample-data.mp4) | 25s | Save a fictional client with three documents and verify cleanup. |

[Follow the steps yourself](docs/demo.md) · [Reproduce the videos](docs/demo.md#reproduce-the-videos)

## Reviewer access

Open the [live playground](https://nevis-search-api.vercel.app/), select **Connect**
and enter the reviewer key supplied privately. In [hosted Swagger](https://nevis-search-api.vercel.app/docs),
use **Authorize**. The first request after inactivity may take a few seconds.

Search for `address proof` in the playground. In Swagger, set `limit=3`. Look for
**Electricity bill March 2024** in the first three results. Other bills can appear first.
To narrow the search, enter `electricity bill March 2024`.

Try `Maria Garcia proof of address` and open **María García** → **Evidence** →
**Proof of address**. Or search `employee shares vesting` and select **Compare documents**.
On the seeded data, only hybrid search finds the RSU grant letter.

These searches are read-only. The hosted workspace is shared. Use fictional data and
delete only your own samples. With hosted summaries enabled, new uploads send up to
12,000 characters of document text to **GPT-OSS 20B on Groq**. Each key allows 60 reads and 30 writes per minute.
See [limits and recovery](docs/api.md#rate-limits-and-the-document-cap).

## Examples

These local requests return JSON arrays. The responses below are abbreviated.

```sh
curl 'http://localhost:8000/search?q=NevisWealth'
```

```json
[{
  "type": "client", "matched_fields": ["email"],
  "client": {"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}
}]
```

This query returns up to three hits. The excerpt shows John’s bill.

```sh
curl 'http://localhost:8000/search?q=address+proof&limit=3'
```

```json
[{
  "type": "document", "matched_terms": ["utility bill", "electricity bill"],
  "document": {"title": "Electricity bill March 2024", "owner_name": "John Doe"}
}]
```

Each document hit includes a short `summary` generated at upload, even without an LLM key.
See the [summary benchmark](docs/evals/069-local-summaries.md) for examples of
details the local extractor, Qwen and Granite can miss.
Use `curl -i` to see the response headers. If `X-Next-Cursor` is present, pass its value as
the `cursor` query parameter for the next page.
See [more examples, including hosted curl](docs/examples.md) and [the API reference](docs/api.md).

## Run tests

| Command | What it verifies | Requirements |
|---|---|---|
| `make test-readme` | Playwright checks the diagrams, offline playlist and documentation links | Make, npm and uv |
| `make docker-test` | Formatting, lint, types and unit tests | Docker Compose and Make |
| `make test-e2e-local` | HTTP requests, expected errors, stored data, search and cleanup | Docker Compose, Make and uv |
| `make test-playground` | Playwright in Chromium, including Swagger, desktop and mobile layouts | Docker Compose, Make and uv |

The last two commands create their own stacks on temporary ports and remove them on exit.
They work with the main stack stopped. See [development and testing](docs/development.md)
for database tests, real embeddings, browser dependencies and evaluation commands.

## Evaluations and benchmarks

| Measurement | Result | Evidence |
|---|---|---|
| Search relevance | 168/182 before and 182/182 after tuning on eight fictional suites | [Per-query results and hosted checks](docs/evals/075/README.md) |
| Warm local search | 1,600 successful requests. At 20,018 documents, p95 was 86 ms serial and 123 ms with eight concurrent requests. | [Latency by query](docs/evals/075-scale.json) · [Method](docs/evals/075-results.md#warm-search-latency) |
| File imports | 108 local imports and seven hosted uploads across PDF, DOCX and TXT | [Synchronous and queued timings](docs/evals/072-imports.md) |
| Embeddings | 21 configurations compared on English and multilingual cases | [Model comparison](docs/evals/2026-12-12-embeddings.md) |
| Summaries | Six offline fact checks passed. Model comparisons cover accuracy, latency and misleading text. | [Offline checks](docs/evals/058-summaries.md) · [Model results](docs/evals/069-local-summaries.md) |

These search cases measure regressions on known data. The local timings exclude
network latency and hosted cold starts. [Replay the search benchmarks](docs/evals/075-results.md#reproduce)
or [browse all evaluation reports](docs/evals/README.md).

## Design and trade-offs

By default, each running API instance keeps the last 128
distinct query embeddings in memory. Repeated searches and subsequent pages can
skip inference while still reading current data from PostgreSQL.

PostgreSQL stores records, full-text indexes and vectors in one transaction. Hybrid search
combines keywords, curated evidence phrases and similar passages. The [mode benchmark](docs/evals/061-modes.md)
shows which queries embeddings recovered and where ranking slipped across 95 regression cases.

Try `evidence of residence` to find utility bills or `Maria Garcia 2023 tax filing`
to search by owner and year. Documents must contain the requested year.
Check the original to confirm which period it covers.

## Project guide

The [assignment review](docs/requirements-review.md#current-status) maps the three required
operations, optional summary and hosting bonus to [13 project checks](docs/SCOPE.md#requirement-checklist).
See the [completed work](docs/development-history.md) or run `make next-task` for the
current task count and any open work.

| Follow a request | Start here |
|---|---|
| Create a client or add a document | [Client routes](src/search_api/web/clients.py) · [Document routes](src/search_api/web/documents.py) · [File imports](src/search_api/web/uploads.py) · [Storage](migrations/) |
| Understand a search result | [Search route](src/search_api/web/search.py) · [Retrieval](src/search_api/search/service.py) · [Ranking](src/search_api/search/ranker.py) |
| Check behavior | [HTTP journeys](tests/e2e/test_journeys.py) · [Playwright checks](scripts/playground.py) · [Video scenarios](scripts/record_demos.py) · [Seed data](evals/datasets/search_golden.json) |

- [Assignment](docs/assignment/README.md) · [Requirements review](docs/requirements-review.md) · [Walkthrough](docs/walkthrough.md)
- [Architecture](docs/architecture.md) · [Decisions](docs/decision-log.md) · [Architecture records](docs/adr/README.md)
- [Models and scorers](docs/models.md) · [Evaluation reports](docs/evals/README.md) · [Development and testing](docs/development.md) · [Deployment](docs/deployment.md)
- [PRDs](.prds/) · [Tasks](.tasks/) · [Development history](docs/development-history.md) · [Agent workflow](AGENTS.md)
