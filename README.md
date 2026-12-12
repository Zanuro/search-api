# Nevis Search API

A search API for wealth advisors. One search box finds a **client** from a fragment of a name,
email or company, and a **document** by what it is for. `NevisWealth` finds John Doe
(`john.doe@neviswealth.com`). `address proof` finds an electricity bill that never uses the
phrase.

**Try it:** [playground](https://nevis-search-api.vercel.app/) · [Swagger UI](https://nevis-search-api.vercel.app/docs)
with the [reviewer key](#reviewer-access) · [four short demo videos](#demos) · or
[run it locally](#quick-start) with two commands and no keys.

**Why it is built this way:** one Postgres holds the records and every search index, so there
is one service to run, test and host. Names and emails are identifiers, so clients are matched
character by character. Documents are found by keywords expanded with a small, reviewed KYC
concept map, plus local embeddings, merged by rank. Every ranking change is measured on a golden
query set. The [design and its trade-offs](#design-and-trade-offs) are summarised below.

## Reviewer access

The hosted API needs a key. **The key is sent to you privately with the submission; it is not
in this repository.** Use it in any of three places:

- **Playground:** select **Connect** and paste the key. Choose **NevisWealth**, open **John Doe**,
  or try **address proof** and expand **Why this matched** to see the words behind a result.
- **Client review** — search `Maria Garcia`, open **María García** and select **Evidence**.
  Expand **Proof of address** to inspect both original documents.
- **Compare documents** — search `employee shares vesting` and compare the keyword and hybrid lists.
  On the seeded data, only hybrid finds the RSU grant letter.
- **Swagger UI:** select **Authorize**, paste the key, then **Try it out** on any operation.
- **curl:** keep the key in a variable, then send it as the `X-API-Key` header:
  `curl -H "X-API-Key: $NEVIS_KEY" 'https://nevis-search-api.vercel.app/search?q=NevisWealth'`

Before you start, know these four things:

- **Cold start.** Open [/health](https://nevis-search-api.vercel.app/health) first. After an idle
  period the first search has taken about 8 seconds while the function loads the model and the
  database wakes up. Later searches take about a tenth of a second.
- **One shared workspace.** Every key reads and writes the same fictional clients. Use fictional
  data only. Delete only the samples you created; deleting a client removes all their documents.
- **Limits** ([details](docs/api.md#rate-limits-and-the-document-cap)). Each key may send 60
  reads a minute and 30 writes an hour; the workspace holds at most 500 documents. An answer of
  `429` says how many seconds to wait.
- **Version.** This repository describes API 0.4.0, which adds the limits above.
  [`/openapi.json`](https://nevis-search-api.vercel.app/openapi.json) shows the deployed version.

## Quick start

From the repository root, run these commands with Docker Compose and Make installed.

```sh
make up     # Build the API, download the embedding model and start PostgreSQL
make seed   # Add 8 fictional clients and 18 documents
```

Open [localhost:8000](http://localhost:8000/) without a key. Run `make down` to stop
the services and keep your data. Use `make docker-test` to run the checks and unit tests.

## Examples

Try these searches after seeding. Responses are abbreviated.

```sh
curl 'http://localhost:8000/search?q=NevisWealth'
```
```json
[{
  "type": "client", "score": 0.8, "matched_fields": ["email"],
  "client": {"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}
}]
```

```sh
curl 'http://localhost:8000/search?q=address+proof&limit=1'
```
```json
[{
  "type": "document", "score": 0.4, "matched_terms": ["utility bill", "electricity bill"],
  "document": {"title": "Electricity bill March 2024"}
}]
```

The response is a JSON array, as the brief asks. For more results, pass the `X-Next-Cursor`
response header as the next request's `cursor`. See [pagination](docs/api.md#pagination) and
[nine search examples](docs/examples.md).

To search one client's documents, try `Maria Garcia proof of address`.
It finds her bank statement and utility invoice even when her name is absent from the text.

## Design and trade-offs

Each choice links to its decision record, which lists the alternatives and when to revisit it.

- **Postgres instead of Elasticsearch.** Elasticsearch has better keyword relevance (BM25,
  synonyms, highlighting). But it is a second system: Postgres would still store the records,
  every write would go to both, and it needs a 1–2 GB JVM in Compose and a paid host next to
  Vercel. Postgres provides typo matching (`pg_trgm`), full-text search and vectors (`pgvector`).
  A document and its vectors commit in one transaction, so it is searchable as soon as the POST
  returns. Retrieval sits behind ports, so a search engine can replace one channel later
  ([D-024](docs/decision-log.md#d-024-re-check-keep-postgres-over-elasticsearchopensearch-even-with-vercel)).
- **Clients by tiers.** An exact name or email scores 1.0. Every query word starting a word of
  the name or email scores 0.8, so `ann` finds Ann but not Joanna (D-061). A typo scores 0.5–0.7
  by trigram similarity, and a description match 0.4. The bands never overlap
  ([D-032](docs/decision-log.md#d-032-client-matching-tiers-exact--every-term--trigram-typo--description-words),
  [D-061](docs/decision-log.md#d-061-client-substring-terms-must-start-a-word-the-emails-top-level-domain-is-not-one)).
- **Documents by hybrid search.** An embedding spike showed that no small local model links
  "address proof" to "utility bill", so a reviewed concept map expands the keyword query and
  `matched_terms` shows why a document matched. Local `BAAI/bge-small-en-v1.5` embeddings catch
  paraphrases such as `employee shares vesting` → an RSU grant letter. The two lists are merged by
  reciprocal rank fusion (k = 60). Passages below cosine 0.67 are dropped, so nonsense returns
  `[]`. A document scores at most 0.4 unless both channels agree, and at most 0.7 when they do,
  so a name or email match always lists first
  ([ADR 0001](docs/adr/0001-hybrid-document-search.md), [D-064](docs/decision-log.md#d-064-documents-top-out-at-07-below-every-client-name-or-email-match)).
- **Measured, with a caveat.** `make eval` runs 18 golden queries through the real API on a fresh
  database. Across four sets, [comparing modes](docs/evals/061-modes.md) yielded 91/95 with
  keywords and purpose expansion, and 95/95 with embeddings. All four sets guided tuning.
  Extended document recall@5 is 0.97. For example, `utility bill` finds the electricity bill
  but misses the water invoice. The [strict set](docs/evals/README.md) requires every listed document.
- **Embedding model, benchmarked.** 21 configurations ran through the same pipeline. bge-small
  stays: none of the models that fit Vercel did clearly better in English. If multilingual
  search becomes a requirement, int8 `multilingual-e5-small` doubles the multilingual score in
  the same vector size ([D-073](docs/decision-log.md#d-073-keep-baaibge-small-en-v15-with-a-multilingual-requirement-switch-to-int8-multilingual-e5-small),
  [report](docs/evals/2026-12-12-embeddings.md)).
- **Every model tried and how it was scored:** [Models tested](docs/models.md).
- **Resilient and fast search.** The client, keyword and semantic queries run at once (D-066).
  If the embedding model fails, search still answers from names and keywords and sets
  `X-Search-Degraded: semantic` (D-065). Warm local p95 is 9 ms over the golden queries.
- **Summaries at upload.** Each upload stores a summary: from Groq's open `gpt-oss-20b` when a key
  is set, otherwise selected sentences that prioritize amounts, deadlines and corrections.
  Groq has a 5-second deadline. If it fails, local extraction keeps uploads working.
  Uploads compute the summary before responding ([ADR 0002](docs/adr/0002-summaries-at-ingest.md)).
  The hosted demo has no Groq key, so no document text leaves it.
- **API key and per-key limits.** A static `X-API-Key` works in curl, Swagger and the playground.
  Budgets are counted in Postgres, so they hold across serverless instances (D-069, D-070).
- **Array and cursor.** Search returns the brief's plain array. Paging goes in the
  `X-Next-Cursor` header: a position in a fixed ranked window of 200 hits that is rejected with
  `422` if the data changes, so pages never skip or repeat a hit
  ([D-062](docs/decision-log.md#d-062-every-search-pages-one-ranked-window-only-document-lists-use-a-keyset-cursor)).

**Limitations.** One shared workspace with no per-advisor permissions. Keyword
ranking uses `ts_rank`, not BM25. The concept map covers twelve groups, including
employment, wealth and property evidence. Unlisted phrasing can still miss a match. Search pages stop at 200 hits. The full list is in the
[walkthrough](docs/walkthrough.md#11-limitations-and-roadmap).

**Languages.** English only: full-text search, the concept map and the embedding model are
English. Spanish, French, German or Romanian data would need int8 `multilingual-e5-small` plus
per-language full-text configurations and a translated concept map ([D-079](docs/decision-log.md#d-079-search-stays-english-only-switch-criteria-by-language)).

## Demos

| Playwright recording | What to look for |
|---|---|
| [Find a client and a document](docs/demos/search.mp4) · 18s | Search by company, inspect the bill and its JSON, then see why it matched. |
| [Generate and remove sample data](docs/demos/sample-data.mp4) · 25s | Create a fictional client with three KYC documents, find it by its company domain, retrieve a document and verify cleanup. |
| [Search edge cases](docs/demos/edge-cases.mp4) · 23s | Review a client’s evidence, page through results, try an empty search result and compare keyword and hybrid search. |
| [Recover from errors](docs/demos/error-recovery.mp4) · 31s | See 401, 422 and 409 errors, retry with valid data, then add and delete a receipt. |

[Run the walkthroughs](docs/demo.md) or use `make record-demos` to reproduce the videos
on a disposable local stack with Docker Compose, uv and FFmpeg.

## Project guide

- [API reference](docs/api.md) · [Development and testing](docs/development.md) · [Vercel and Neon setup](docs/deployment.md)
- [Assignment](docs/assignment/README.md) · [Requirements review](docs/requirements-review.md) · [Evaluation results](docs/evals/README.md)
- [Project walkthrough](docs/walkthrough.md) · [Architecture](docs/architecture.md) · [Decisions](docs/decision-log.md) · [Architecture records](docs/adr/README.md)
- [PRDs](.prds/) · [Tasks](.tasks/) · [Development history](docs/development-history.md) · [Agent workflow](AGENTS.md)
