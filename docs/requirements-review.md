# Assignment and hosting review · 12 December 2026

**The live demo meets the functional brief.** All three required operations work. Both example
searches rank their targets first. A strict client generated from the original sketch could
reject a missing description returned as `null`. The partial seed issue found here was [fixed in TASK-022](development-history.md#task-022).

Reviewed [the brief](assignment/README.md), its [original API sketch](assignment/openapi-original.yaml)
and [R1–R13](SCOPE.md) against commit `03cfcbd`.
The repo contains the paraphrased assignment and verbatim API sketch. TASK-028 subsequently checked the original PDF directly, including the final deliverables and evaluation criteria. The initial review used hosted reads. The [TASK-029 walkthrough](demo.md) added hosted rejection tests, including malformed and duplicate POSTs. The initial create and outage exercises ran on disposable local databases. A [separate hosted verification](demo.md#verification-on-12-december-2026) later checked creation, retrieval and deletion on API 0.3 and confirmed the shared data was restored.

## PDF recheck in TASK-028

Python, the three operations, fields, status codes, two search examples, optional
summary, repository, Compose, automated tests, README examples, Swagger and
decision rationale are accounted for below. The original sketch uses request_body
and an untyped result object. The generated schema uses OpenAPI requestBody
and distinguishes client and document hits. Both extensions are documented.
The PDF allows response extensions. It does not specify pagination or a scale target.
No required feature was missing. The two compatibility caveats remain below.

On the rebuilt local API a minimal client and a document returned 201, both
Location URLs read back matching objects, the timestamp was timezone-aware and
the document had an extractive summary. [All 18 queries passed](evals/2026-12-12-search-pages.md).
The private reviewer key was verified separately. Delivery of credentials and
repository access to a reviewer remains an owner action.

## Evidence by requirement

| ID | Verdict | What was verified |
|---|---|---|
| R1 | Met with a schema caveat | A minimal client returned 201 and a Location header. [Client tests](../tests/unit/test_create_client_api.py) cover optional fields. See compatibility below. |
| R2 | Met | Created a document under that client. The 201 response supplied a parseable timestamp and summary. [Tests](../tests/unit/test_create_document_api.py) |
| R3 | Met | [Live OpenAPI](https://nevis-search-api.vercel.app/openapi.json) requires `q` and returns an array. The Rossi example included both result types. |
| R4 | Met | Live searches by domain, accented name and description matched the expected fields. `NevisWealth` ranked John Doe first. |
| R5 | Met | `address proof` ranked the electricity bill first. `employee shares vesting` found the RSU grant. [Ranking evidence](evals/2026-12-12-search-no-tags.md) |
| R6 | Met | Local requests exercised 201, 404, 409 and 422. Live requests returned 401 without a valid key. The [unit suite](../tests/unit/) covers 503 without disrupting the hosted database. |
| R7 | Met | Swagger and the keyed search scheme loaded. The two POST operations and search matched the [API reference](api.md). |
| R8 | Met | A clean keyless clone ran Compose and seeded 8 clients and 18 documents. A repeat added zero. [Interrupted imports now recover](development-history.md#task-024). [Offline build evidence](development-history.md#task-020) |
| R9 | Met | Formatting, lint and types passed. The original 483 unit tests grew to 545 locally and in Docker. The [regression](development-history.md#task-024) also passed 127 database and four integration tests. |
| R10 | Met | All nine [search excerpts](examples.md) matched local and hosted responses, including result order, empty results and validation errors. |
| R11 | Optional, met | Stored and returned summaries agreed for a semantic hit. The demo uses extractive summaries. Both Groq checks skipped in the keyless run and passed in a [separate keyed run](development-history.md#task-024). |
| R12 | Bonus, met | Vercel reported the [reviewer API](https://nevis-search-api.vercel.app/docs) ready. The original five checks passed, as did all eight [current live checks](../tests/live/test_smoke.py) in TASK-024. |
| R13 | Met | The [decision log](decision-log.md) and [ADRs](adr/README.md) cover search, storage, hosting, authentication and alternatives. |

A fresh `make eval` passed 18/18 queries. Document recall@5 was 1.00, mean reciprocal rank
0.97 and client top-1 accuracy 1.00. These queries informed tuning. The [TASK-024 rerun](development-history.md#task-024)
matched those scores and measured warm local p95 of 131 ms over 180 requests during other
Docker checks, below the 300 ms target. Hosted timings do not establish a joint cold start.

## Compatibility

The sketch makes `description` optional and types it as a string when present. A minimal
POST returned `"description": null` locally. The deployed schema allows this and the
[existing test](../tests/unit/test_create_client_api.py) expects it. A strict consumer may
need an adapter. Social links also have tighter validation than the sketch's string array.
The [implemented contract](api.md) requires HTTP(S) URLs. Keep both differences visible
when reviewing compatibility. Changing the published response requires a versioning decision.
Both differences were resolved in API 0.4 ([D-068](decision-log.md)).

Path parameters are named after the resource they identify (`/clients/{client_id}/documents`)
where the sketch uses `{id}`. URLs and payloads are unchanged; only the OpenAPI parameter name
differs ([D-057](decision-log.md#d-057-name-path-parameters-after-the-resource-they-identify)).

## Hosting follow-ups

- **Interrupted seeding, fixed in TASK-022.** On `03cfcbd`, the local stack held only the
  first [golden](../evals/datasets/search_golden.json) client before the seed command ran.
  It exited successfully with 7 new clients and 15 documents. SQL confirmed 8 clients,
  15 documents and zero March electricity bills. The original seed loop
  skipped an existing client's documents after a 409. [Repeating the scenario](development-history.md#task-024)
  now restores all 18 documents and ranks the bill first. Run one importer at a time.
- **Hosted coverage, expanded in TASK-021.** The [eight checks](deployment.md#try-the-reviewer-api)
  now include the semantic paraphrase, summary and ID consistency, invalid key and no-match
  scenarios. The first and repeat semantic GETs took 7.606 s and 0.125 s in TASK-024.
- **Release recovery, rehearsed in TASK-023 and TASK-024.** [The local drill](deployment.md#rehearse-locally)
  reproduced a seed conflict and a failed smoke check after promotion. Older builds can
  retain retired credentials while newer migrations persist. [Check both](deployment.md#recover-a-release)
  before changing routes. Production routing and data stayed untouched.

These follow-ups complete the [hosting plan](../.prds/005-hosting-reliability.md).
They do not change the original acceptance criteria. Use fictional data only in the shared
demo. Each reviewer key permits reads and writes.
