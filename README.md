# Nevis Search API

Find clients by name, email or company, and documents by purpose. For example, searching
for `address proof` finds a utility bill even when the document never uses that phrase.

**[Open the playground](https://nevis-search-api.vercel.app/)** · [Swagger UI](https://nevis-search-api.vercel.app/docs) · [Watch the demos](#demos)

Select **Connect** and enter your private reviewer key. Choose **NevisWealth**, open
**John Doe**, then select a document and **View JSON** to inspect the response.
**Shuffle** previews fictional data. **Create sample** saves one client and two documents.

**The hosted workspace is shared.** Use fictional data only. Every key can read and
delete records. Delete only your own samples. Deleting a client removes all their documents.
Each key may send 60 reads a minute and 30 writes an hour, and the workspace holds at
most 500 documents ([limits](docs/api.md#rate-limits-and-the-document-cap)).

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
  "document": {"title": "Electricity bill March 2024"}
}]
```

For more results, pass the `X-Next-Cursor` response header as the next request’s `cursor`.
See [pagination and limits](docs/api.md#pagination) and [nine search examples](docs/examples.md).

## Demos

| Playwright recording | What to look for |
|---|---|
| [Find a client and a document](docs/demos/search.mp4) · 18s | Search by company, inspect the bill and its JSON, then find it by purpose. |
| [Generate and remove sample data](docs/demos/sample-data.mp4) · 22s | Create a client with two documents, retrieve one and verify cleanup. |
| [Search edge cases](docs/demos/edge-cases.mp4) · 19s | Try accents, filters, pagination, an empty result and a paraphrase. |
| [Recover from errors](docs/demos/error-recovery.mp4) · 31s | See 401, 422 and 409 errors, retry with valid data, then add and delete a receipt. |

[Run the walkthroughs](docs/demo.md) or use `make record-demos` to reproduce the videos
on a disposable local stack with Docker Compose, uv and FFmpeg.

## Project guide

- [API reference](docs/api.md) · [Development and testing](docs/development.md) · [Vercel and Neon setup](docs/deployment.md)
- [Assignment](docs/assignment/README.md) · [Requirements review](docs/requirements-review.md) · [Evaluation results](docs/evals/)
- [Project walkthrough](docs/walkthrough.md) · [Architecture](docs/architecture.md) · [Decisions](docs/decision-log.md) · [Architecture records](docs/adr/README.md)
- [PRDs](.prds/) · [Tasks](.tasks/) · [Development history](docs/development-history.md) · [Agent workflow](AGENTS.md)
