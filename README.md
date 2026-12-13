# Nevis Search API

Find a client by name, email or description, or find a document by what it proves.
For example, `Maria Garcia proof of address` finds María García’s bank statement and
water invoice even though neither document mentions her name.

[Live playground](https://nevis-search-api.vercel.app/) · [Swagger UI](https://nevis-search-api.vercel.app/docs) · [Watch the advisor walkthrough](docs/demos/advisor-review.mp4) · [Run locally](#quick-start)

## Reviewer access

Open the playground, select **Connect** and enter the reviewer key supplied privately.
In Swagger, use **Authorize**. The first request after inactivity may take a few seconds.

| Try this search | What to check |
|---|---|
| `NevisWealth` | Open **John Doe** and check the company domain in his email. |
| `address proof` | Expand **Why this matched** on the electricity bill to see the highlighted evidence. |
| `Maria Garcia proof of address` | Open **María García** → **Evidence** → **Proof of address**. Open a match to review the original. |
| `employee shares vesting` | Choose **Compare documents**. On the seeded data, only hybrid search finds the RSU grant letter. |

These searches are read-only. Evidence matches are suggestions for review.
The hosted workspace is shared. Use fictional data and delete only your own samples.
Each key allows 60 reads per minute and 30 writes per hour. See [limits and recovery](docs/api.md#rate-limits-and-the-document-cap).

## Demos

All five captioned Playwright videos use the real API and a disposable local database.

| Watch | What it covers |
|---|---|
| [Advisor review](docs/demos/advisor-review.mp4) · 21s | Follow an address match to its source, then compare keyword and hybrid search. |
| [Assignment examples](docs/demos/search.mp4) · 18s | Find a client by email domain, inspect a bill and its JSON, and explain the purpose match. |
| [Generate sample data](docs/demos/sample-data.mp4) · 25s | Create a fictional client with three documents, retrieve one and verify cleanup. |
| [Search edge cases](docs/demos/edge-cases.mp4) · 18s | Try a misspelling, a description match, filters, pagination and an empty result. |
| [Error recovery](docs/demos/error-recovery.mp4) · 31s | Recover from an invalid key, a blank query and a duplicate email, then add and remove a receipt. |

[Follow the demo steps or reproduce the recordings](docs/demo.md).

## Quick start

With Docker Compose and Make installed, run this from the repository root.
The first build downloads the embedding model.

```sh
make seed   # Start the API and PostgreSQL, then add 8 fictional clients and 18 documents
```

Open the [local playground](http://localhost:8000/) or [local Swagger UI](http://localhost:8000/docs).
The default local setup needs no API key. Run `make up` to skip seeding or `make docker-test` for checks and unit tests.
Use `make down` to stop the services and retain the data.

To try your own data, use **New client** and **Add document**, or call
[`POST /clients`](docs/api.md#post-clients--create-a-client) followed by
[`POST /clients/{client_id}/documents`](docs/api.md#post-clientsclient_iddocuments--add-a-document).
The saved document is searchable immediately.

## Examples

These local requests return JSON arrays. The responses below are abbreviated.
In local Swagger, open **GET /search** → **Try it out** and choose either example under `q`.

```sh
curl 'http://localhost:8000/search?q=NevisWealth'
```

```json
[{
  "type": "client", "matched_fields": ["email"],
  "client": {"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}
}]
```

```sh
curl 'http://localhost:8000/search?q=address+proof&limit=1'
```

```json
[{
  "type": "document", "matched_terms": ["utility bill", "electricity bill"],
  "document": {"title": "Electricity bill March 2024", "owner_name": "John Doe"}
}]
```

Each document hit includes a short `summary` generated at upload, even without an LLM key.
Use `curl -i` to see the response headers. If `X-Next-Cursor` is present, pass its value as
the `cursor` query parameter for the next page.
See [more examples, including hosted curl](docs/examples.md) and [the API reference](docs/api.md).

## Design and trade-offs

PostgreSQL stores records, full-text indexes and vectors in one transaction. Hybrid search
combines keywords, curated evidence phrases and similar passages. The [mode benchmark](docs/evals/061-modes.md)
shows which queries embeddings recovered and where ranking slipped across 95 regression cases.

Try `Maria Garcia 2023 tax filing`. Document matches must contain the requested year.
On a [fictional portfolio used for tuning](docs/evals/066-followup.md), hybrid search passed 21 of
24 strict checks. Review the owner and period on the original. The [scale benchmark](docs/evals/065-results.md#scale-check)
covers warm searches and pagination across 20,018 documents.

## Project guide

- [Assignment](docs/assignment/README.md) · [Requirements review](docs/requirements-review.md) · [Walkthrough](docs/walkthrough.md)
- [Architecture](docs/architecture.md) · [Decisions](docs/decision-log.md) · [Architecture records](docs/adr/README.md)
- [Models and scorers](docs/models.md) · [Evaluation reports](docs/evals/README.md) · [Development and testing](docs/development.md) · [Deployment](docs/deployment.md)
- [PRDs](.prds/) · [Tasks](.tasks/) · [Development history](docs/development-history.md) · [Agent workflow](AGENTS.md)
