# Assignment and hosting review

## Current status

Rechecked the original PDF on 15 December 2026. All required operations and
repository deliverables are implemented. The [13 project checks](SCOPE.md#requirement-checklist)
also cover the optional summary, hosting bonus and design trade-offs.

| What the brief asks for | How to verify it |
|---|---|
| Create a client | [POST /clients](api.md#post-clients--create-a-client) returns `201` with the ID, required name and email fields, description and social links. |
| Add a document | [POST /clients/{id}/documents](api.md#post-clientsclient_iddocuments--add-a-document) returns `201` with the owner, title, content, timestamp and a stored summary. |
| Search clients and documents | [GET /search](api.md#get-search--search-clients-and-documents) requires `q` and returns a JSON array. Try [both examples](../README.md#examples) on a fresh seed. |
| Reproduce and inspect the solution | [Public repository](https://github.com/Zanuro/search-api), [Compose setup](../README.md#quick-start), [tests](../README.md#run-tests), [Swagger](https://nevis-search-api.vercel.app/docs) and [trade-offs](../README.md#design-and-trade-offs). |
| Try the hosted bonus | [Watch the demos](https://nevis-search-api.vercel.app/walkthroughs/index.html) without a key. The [shared API](deployment.md#try-the-reviewer-api) needs a key supplied privately. Verifying a key does not confirm delivery to a reviewer. |

The [advisor workflows](advisor-workflows.md) extend the brief with search by client ID,
page citations and meeting preparation. Access is shared across the workspace.
For the same-name case, verify the email and filter by the selected profile.
The API uses the standard OpenAPI spelling `requestBody` and names the path
parameter `client_id`. The [original sketch](assignment/openapi-original.yaml)
uses `request_body` and `id`. The request URLs and required fields agree.

The [search archive](evals/075/README.md) records 182/182 passing cases across
eight suites after tuning. These are known examples. Relevance on new portfolios
remains unmeasured. Use the [demo guide](demo.md) for the latest playground
controls and the [API reference](api.md) for upload and search behavior.

The reviews below describe the revisions tested at the time.

## Residence and income follow-up · TASK-075

The [recheck](evals/075-results.md) reproduced five missed paraphrases.
Both new sets now pass, and the original 157 queries kept their reported
results. On the shared deployment another bill ranked first. The [example](examples.md#find-proof-of-address)
and live smoke test request three hits so the March bill remains visible
in second place. A fresh seed still ranks it first.

## File upload and search follow-up · TASK-073

The [PDF walkthrough](demos/file-upload.mp4) shows a file drop, HTTP 202,
background indexing, a last-page match and cleanup. The [import diagram](architecture.md#file-imports)
shows what survives a restart. The worker runs in the API and saves progress
in PostgreSQL. On Vercel, keep polling for prompt recovery. The daily maintenance
request can advance one job. There is no permanent store for original files.

All six known search sets passed **157/157** checks. The [previous 21/24](evals/066-followup.md)
became [24/24](evals/073-followup.md) on the same fixtures. The remaining five
reports reproduced their previous results. These queries guided the changes,
so the scores measure regression coverage on known examples.

| Search | Before | After |
|---|---|---|
| `remuneration slips` | Two of three pay records | All three, including the two-word “pay slip” |
| `documents proving inheritance` | Empty | The grant of probate ranks first |
| `pension statement 2024` | Pension statement plus a payslip mentioning retirement | Only the pension statement |

Six extra phrasings on the same documents also passed. Try `remuneration slip November 2023`,
`Theo Snow remuneration slips 2024`, `Ada Brooks proof of inheritance`,
`evidence of inheritance`, `retirement benefit statement 2024` and
`Maya Nolan pension benefit statement 2024` against the follow-up portfolio.
These clients are separate from the default demo seed.

## PDF recheck · TASK-066

**All required features and repository deliverables are present.** The three
operations, required fields, response types and status codes match the attached
assignment. The optional summary works offline. The hosted demo accepted the
reviewer key in eight read-only checks. At the time of this check, the repository was private. This check did not send credentials or invitations.

On a fresh Docker volume, `make seed` loaded 8 clients and 18 documents.
Repeating it added zero. Both PDF examples ranked first. A new client was
searchable by name, domain and description. A document titled `April 2025`
with “utility bill” only in its body appeared for `address proof`. Both creates
returned 201 and both Location URLs returned the stored records. PostgreSQL
held the owner, original content, summary and indexed passage.

### Exact client lookups

The local changes remove clients matched solely by spelling similarity when
an email or multiword name matches exactly. All six evaluation sets were replayed.
These are regression checks on known data. The hosted checks above exercised the
existing deployment.

| Portfolio | Before | After | Change |
|---|---|---|---|
| Golden | [18/18](evals/061-hybrid-golden.md) | [18/18](evals/066-golden.md) | `Jane Doe` stopped returning John. |
| Independent | [36/38](evals/065-replay.md) | [38/38](evals/066-independent.md) | The two Vega lookups each returned the requested client. |
| Follow-up | [20/24](evals/065-followup.md) | [21/24](evals/066-followup.md) | An exact email lookup dropped four other clients sharing the domain. |

The other 77 cases returned identical rankings. Three document cases still
miss expectations. Payroll and inheritance queries each miss one record,
and a pension query includes a salary record from the same year.

## Earlier search review · TASK-065

The [new evaluation](evals/065-results.md) checks year constraints and document purposes.
The revised search passed 20/24 fresh cases and 36/38 on the earlier portfolio used for
tuning. Some same-year documents and clients with a shared domain still appear as extra
hits. The figures below describe the preceding review.

## Earlier assignment sweep · TASK-064 · 13 December 2026

**All required features and repository deliverables are present.** The main remaining
risk is relevance on unfamiliar documents. A first result can be correct while the
rest of the list includes a different year or a relative with the same surname.

This review compared the original PDF with the [API sketch](assignment/openapi-original.yaml),
[checklist](SCOPE.md) and [served OpenAPI document](https://nevis-search-api.vercel.app/openapi.json).
The sketch calls the body `request_body`. The API uses OpenAPI 3.1 `requestBody`.
The URL shape is unchanged. The brief permits richer responses, so the search array
distinguishes client and document hits and documents carry summaries.

| Area | Evidence from this sweep |
|---|---|
| R1–R3 · Python and REST operations | [43 disposable HTTP checks](../tests/e2e/test_journeys.py) passed. Client and document creation return 201. Search requires `q` and returns a mixed array. The stored document, owner, summary and index were checked directly. |
| R4–R5 · Search | `NevisWealth` ranked John Doe first and `address proof` ranked his electricity bill first on Vercel. Both [README excerpts](../README.md#examples) match the live fields. Name, description and semantic searches passed locally. The [golden run](evals/061-hybrid-golden.md) reproduced 18/18 with recall@5 of 1.00 and MRR of 0.97. |
| R6–R10 · Errors, docs and reproducibility | [Swagger tests](../tests/unit/test_openapi_docs.py), rejection and recovery journeys, Docker setup and the README cover the required operations. Playwright passed on desktop and mobile. The Docker build now caches dependencies and the model across README edits. |
| R11 · Optional summaries | Six of six offline [summary fact checks](evals/058-summaries.md) passed. The two optional Groq integration tests were skipped without a key. |
| R12 · Hosted bonus | All eight [read-only live checks](../tests/live/test_smoke.py) passed on Vercel revision `e4c563a`, including valid, missing and invalid credentials. The first semantic request took 3.52 s and the repeat took 0.115 s. This pair does not establish a cold-start distribution. The checks left shared clients and documents unchanged. Reviewer key delivery and repository access were outside this verification. |
| R13 · Decisions | The [decision log](decision-log.md) and [architecture records](adr/README.md) explain the trade-offs. The [scale report](evals/064-scale.md) measures warm reads on a disposable stack. |

### What remains

The [independent evaluation](evals/063-independent.md) passed 26 of 38 strict cases.
The default mode retrieved 69.8% of required documents in the top five. The earlier
95 cases informed development. They show regression coverage and overstate performance
on unfamiliar data. Prioritize explicit year constraints, then test more ways of asking for proof
of address and payroll records. Check any future fixes on another fresh portfolio.

The scale test found a separate problem. At 20,018 documents, the approximate index
could lose the best semantic hit. The repository now includes a bounded exact retry.
The Vercel checks above cover the earlier deployed revision.

The shared demo caps uploads at 500 documents and search exposes a ranked window of
up to 200 hits. Use the per-client document inventory for exhaustive retrieval.
See [pagination and limits](api.md#pagination). The brief specifies no scale target.

## Historical checks · TASK-048 on `main` at `def2aa7`

PRD 006 changed ranking, paging, auth and the client contract after this review, so every number
was rerun on the final code. Production served this code (0.4.0) on 2026-12-12
([deploying this version](deployment.md#deploying-this-version)).

| Check | Result |
|---|---|
| `make check` | format, lint and types pass |
| `make test` (unit, also in `make docker-test`) | 829 passed |
| `make test-db` (real Postgres) | 167 passed |
| `make test-integration` (real bge-small model; no Groq key) | 2 passed, 2 Groq checks skipped |
| `make eval`, golden set | 18/18 queries; document recall@5 1.00, MRR 0.97, client top-1 1.00 |
| `make eval`, held-out set | 15/17 queries; document recall@5 0.88, MRR 0.84 |
| Warm search latency, Compose stack, one client | p50 7.3–7.4 ms, p95 8.4–9.3 ms (3 runs of 180 golden searches) |

The eval reports were identical to the reports committed at that time apart from the label
([eval index](evals/README.md)). The golden set guided tuning; the held-out set did not. Latency
is a single local client on macOS Docker after a warm-up, not a capacity figure; the target is
p95 below 300 ms.

The sections below are the original review of commit `03cfcbd`, kept as evidence. Where a later
task changed the verdict, the row says so.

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
The private reviewer key was verified separately. That check did not verify
delivery of credentials or repository access.

## Evidence by requirement

| ID | Verdict | What was verified |
|---|---|---|
| R1 | Met (caveat resolved in API 0.4) | A minimal client returned 201 and a Location header. [Client tests](../tests/unit/test_create_client_api.py) cover optional fields. See compatibility below. |
| R2 | Met | Created a document under that client. The 201 response supplied a parseable timestamp and summary. [Tests](../tests/unit/test_create_document_api.py) |
| R3 | Met | [Live OpenAPI](https://nevis-search-api.vercel.app/openapi.json) requires `q` and returns an array. The Rossi example included both result types. |
| R4 | Met | Live searches by domain, accented name and description matched the expected fields. `NevisWealth` ranked John Doe first. |
| R5 | Met | `address proof` ranked the electricity bill first. `employee shares vesting` found the RSU grant. [Ranking evidence](evals/2026-12-12-search-no-tags.md), [latest golden replay](evals/075/golden.json) |
| R6 | Met | Local requests exercised 201, 404, 409 and 422. Live requests returned 401 without a valid key. The [unit suite](../tests/unit/) covers 503 without disrupting the hosted database. API 0.4 adds 429 for a spent key budget and 500 for a non-connection database error (D-058, D-069). |
| R7 | Met | Swagger and the keyed search scheme loaded. The two POST operations and search matched the [API reference](api.md). |
| R8 | Met | A clean keyless clone ran Compose and seeded 8 clients and 18 documents. A repeat added zero. [Interrupted imports now recover](development-history.md#task-024). [Offline build evidence](development-history.md#task-020) |
| R9 | Met | Formatting, lint and types passed. The original 483 unit tests grew to 545 locally and in Docker. The [regression](development-history.md#task-024) also passed 127 database and four integration tests. TASK-048 passed 829 unit and 167 database tests. |
| R10 | Met | All nine [search excerpts](examples.md) matched local and hosted responses, including result order, empty results and validation errors. |
| R11 | Optional, met | Stored and returned summaries agreed for a semantic hit. That run used extractive summaries. Both Groq checks skipped in the keyless run and passed in a [separate keyed run](development-history.md#task-024). |
| R12 | Bonus, met | Vercel reported the [reviewer API](https://nevis-search-api.vercel.app/docs) ready. The original five checks passed, as did all eight [API checks](../tests/live/test_smoke.py) in TASK-024. |
| R13 | Met | The [decision log](decision-log.md) and [ADRs](adr/README.md) cover search, storage, hosting, authentication and alternatives. |

At the time of the review, a fresh `make eval` passed 18/18 queries. Document recall@5 was 1.00, mean reciprocal rank
0.97 and client top-1 accuracy 1.00. These queries informed tuning. The [TASK-024 rerun](development-history.md#task-024)
matched those scores and measured warm local p95 of 131 ms over 180 requests during other
Docker checks, below the 300 ms target. Hosted timings do not establish a joint cold start.

## Compatibility

The original review found two differences. An omitted description could come back as
`null`, and social links required HTTP(S) URLs. API 0.4 resolves both ([D-068](decision-log.md)).
[Client validation](../src/search_api/domain/clients.py) now returns an empty string for a
missing description and accepts nonblank handles as well as URLs.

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
