# Assignment and hosting review · 12 December 2026

**The live demo meets the functional brief.** All three required operations work. Both example
searches rank their targets first. A strict client generated from the original sketch could
reject a missing description returned as `null`. The partial seed issue found here was [fixed in TASK-022](development-history.md#task-022).

Reviewed [the brief](assignment/README.md), its [original API sketch](assignment/openapi-original.yaml)
and [R1–R13](SCOPE.md) against [03cfcbd](https://github.com/Zanuro/search-api/commit/03cfcbd41120a6fa36d2dc2d6f05d7c311efc831).
The repo contains the paraphrased assignment and verbatim API sketch. The original PDF is
outside this review. All hosted requests were reads. Writes and failure cases ran on
disposable local Postgres databases.

## Evidence by requirement

| ID | Verdict | What was verified |
|---|---|---|
| R1 | Met with a schema caveat | A minimal client returned 201 and a Location header. [Client tests](../tests/unit/test_create_client_api.py) cover optional fields. See compatibility below. |
| R2 | Met | Created a document under that client. The 201 response supplied a parseable timestamp and summary. [Tests](../tests/unit/test_create_document_api.py) |
| R3 | Met | [Live OpenAPI](https://zanuro-search-api.vercel.app/openapi.json) requires `q` and returns an array. The Rossi example included both result types. |
| R4 | Met | Live searches by domain, accented name and description matched the expected fields. `NevisWealth` ranked John Doe first. |
| R5 | Met | `address proof` ranked the electricity bill first. `employee shares vesting` found the RSU grant. [Ranking evidence](evals/2026-12-12-search-no-tags.md) |
| R6 | Met | Local requests exercised 201, 404, 409 and 422. Live requests returned 401 without a valid key. The [unit suite](../tests/unit/) covers 503 without disrupting the hosted database. |
| R7 | Met | Swagger and the keyed search scheme loaded. The two POST operations and search matched the [API reference](api.md). |
| R8 | Met on clean setup | A clean keyless clone ran Compose and seeded 8 clients and 18 documents. A repeat added zero. [Offline build evidence](development-history.md#task-020) |
| R9 | Met | Formatting, lint and types passed. 483 unit tests passed locally and in Docker, 127 database tests and two real-model tests passed. |
| R10 | Met | All nine [README excerpts](../README.md#examples) matched local and hosted responses, including result order, empty results and validation errors. |
| R11 | Optional, met | Stored and returned summaries agreed for a semantic hit. The demo uses extractive summaries. Two Groq checks skipped without a key in this run. [Earlier keyed run](development-history.md#task-020) |
| R12 | Bonus, met | Vercel reported the [reviewer API](https://zanuro-search-api.vercel.app/docs) ready. All five [live checks](../tests/live/test_smoke.py) passed using the private handoff. No credentials were distributed. |
| R13 | Met | The [decision log](decision-log.md) and [ADRs](adr/README.md) cover search, storage, hosting, authentication and alternatives. |

A fresh `make eval` passed 18/18 queries. Document recall@5 was 1.00, mean reciprocal rank
0.97 and client top-1 accuracy 1.00. These queries informed tuning. The last recorded warm
local p95 was [23 ms over 180 requests](development-history.md#task-020), below the 300 ms
local target. This review did not repeat the latency benchmark or measure a joint cold start.

## Compatibility

The sketch makes `description` optional and types it as a string when present. A minimal
POST returned `"description": null` locally. The deployed schema allows this and the
[existing test](../tests/unit/test_create_client_api.py) expects it. A strict consumer may
need an adapter. Social links also have tighter validation than the sketch's string array.
The [implemented contract](api.md) requires HTTP(S) URLs. Keep both differences visible
when reviewing compatibility. Changing the published response requires a versioning decision.

## Hosting follow-ups

- **Interrupted seeding can hide missing data.** In an empty local stack, create only the
  [golden](../evals/datasets/search_golden.json) John Doe client, then run the seed command.
  It exited successfully with 7 new clients and 15 documents. SQL confirmed 8 clients,
  15 documents and zero March electricity bills. The original seed loop
  skipped an existing client's documents after a 409. This is separate from the successful
  clean install. Reproduce only in a disposable project.
- **The live suite covers the brief examples but misses semantic-only regressions.**
  The extra paraphrase, invalid-key and summary checks passed manually. Automate them
  so a broken embedding path or stale summary is easier to detect.
- **Recovery needs a rehearsal.** [The release script](../scripts/deploy.sh) migrates and
  seeds before deployment, then checks the alias and runs smoke tests. Failure can leave
  the new schema or release active. [Vercel's rollback guide](https://vercel.com/docs/instant-rollback)
  warns that older builds use older configuration. Check schema compatibility and key
  rotation before routing traffic back.

These follow-ups extend the [hosting plan](../.prds/005-hosting-reliability.md).
They do not change the original acceptance criteria. Use fictional data only in the shared
demo. Each reviewer key permits reads and writes.
