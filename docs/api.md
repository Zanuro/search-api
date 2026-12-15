# API reference

The service stores **clients** and their **documents** for wealth advisors. Interactive docs with
the same information: `http://localhost:8000/docs` (Swagger UI) and `/openapi.json` (OpenAPI 3.1)
once the stack runs. The brief's original sketch is in
[`assignment/openapi-original.yaml`](assignment/openapi-original.yaml); field names and required
fields match it.

This reference describes API 0.5. Check the [live OpenAPI 3.1.0 schema](https://nevis-search-api.vercel.app/openapi.json)
for the deployed version. [Try it in Swagger](https://nevis-search-api.vercel.app/docs)
using the key supplied privately. Hosted summaries can send document text to Groq.
Use fictional records and search terms only.

The API serves Swagger UI directly at [`/docs`](https://nevis-search-api.vercel.app/docs).
It needs no external CDN. Select **Authorize** to enter a reviewer key, or try
**GET /health** without one. The [JSON schema](https://nevis-search-api.vercel.app/openapi.json)
and [playground](https://nevis-search-api.vercel.app/) are available independently.

## Pagination

API 0.2 changes the previously unlimited document list. Both list routes return
arrays and default to 20 items. Use `limit=1…50` for documents under a client and
`limit=1…100` for search. Responses may end earlier at a 3 MB JSON budget.
Read `X-Next-Cursor` and pass its value as `cursor` on the same route with the
same owner or the same query, type, client ID and mode. Omit the cursor on the first request. Stop when
the header is absent. A 422 on the cursor means restart from page one.

```bash
curl -iG localhost:8000/search -d q=Rossi -d limit=1
# Copy the X-Next-Cursor value into CURSOR, then request the next page.
curl -iG localhost:8000/search -d q=Rossi -d limit=1 --data-urlencode "cursor=$CURSOR"
```

**Search, one rule for every `type` (D-062):** each request ranks the same
window of at most `X-Search-Window: 200` hits, and the cursor is a position in
that window. If a write adds, removes or reorders a hit in the window, the
cursor is rejected with 422; restart from page one. A cursor from another
query, `type`, `client_id` or `mode` is rejected the same way. Narrow the query to look past 200 hits.
A window ranked without the embedding model (`X-Search-Degraded: semantic`) is
another window: its cursor is rejected once the model is back, and the other
way round (D-065).

**Document lists** under a client walk every document, newest first, by the last
document's sort key. A document added later does not invalidate the cursor; it
appears on a fresh walk. [Design](adr/0009-pagination.md)

## Conventions

The client and text document POST routes accept up to 1 MiB of JSON, including whitespace
and escapes. Stored text may not contain NUL. Authentication runs before body
validation. A full database wait queue returns the same 503 as a timeout. Only a lost
or unobtainable database connection is a 503; a SQL, schema or data error is a 500 (D-058).

- **Base URL**: `http://localhost:8000` after `make up`.
- **Bodies** outside [file imports](#file-imports) are JSON sent with `Content-Type: application/json` (`curl --json …`). A form-encoded
  body (`curl -d`) is a `422` (D-026). Unknown fields are ignored.
- **Ids** are UUIDv4 strings. Malformed and unknown path IDs return `404`.
  The optional search filter `client_id` returns `422` for malformed UUIDs and
  an empty array for unknown UUIDs.
- **Timestamps** (`created_at`) are UTC ISO-8601, e.g. `2026-12-11T09:30:00.123456Z`.
- **Errors** are always `application/problem+json` (see [Errors](#errors)); never a stack trace.

## Authentication

Local and Compose servers run without authentication when `SEARCH_API_API_KEYS` is empty or unset.
The production entry point requires a key configuration.
For protected data requests supply one `X-API-Key` header as in the [curl example](examples.md),
or use **Authorize** at `/docs`. A missing, incorrect or repeated header adds
a possible `401` response to every operation below except `GET /health`. The docs at
`/docs`, `/redoc` and `/openapi.json` and the playground at `/` remain public, including assets under
`/docs/assets/` and `/playground/`. The internal import maintenance route
uses a separate [cron secret](deployment.md#set-up-a-deployment). Other paths,
including unknown ones, require the reviewer key when authentication is enabled (D-060).

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: ApiKey
Content-Type: application/problem+json

{"type":"about:blank","title":"Unauthorized","status":401,"detail":"Missing or invalid X-API-Key."}
```

### Rate limits and the document cap

With keys configured, each key has two budgets in fixed windows aligned to the clock
([D-069](decision-log.md#d-069-each-reviewer-key-has-a-request-budget-counted-in-postgres)).
`GET` requests (reads and searches) spend the read budget; `POST` and `DELETE` spend the write
budget. Every app instance counts in the same Postgres table, so the budgets hold across
serverless instances. Public paths are not counted, and keyless local servers have no budget.

| Setting | Default | Budget |
|---|---|---|
| `SEARCH_API_READS_PER_MINUTE` | `60` | `GET` requests per key per clock minute |
| `SEARCH_API_WRITES_PER_MINUTE` | `30` | `POST`/`DELETE` requests per key per clock minute |
| `SEARCH_API_MAX_DOCUMENTS` | `500` | Documents stored in the whole workspace, keys or not |

The two counters reset at the start of each clock minute. For example, after
30 writes at 10:07:45 the next write must wait 15 seconds. Reads still have their
own budget. See [D-099](decision-log.md#d-099-minute-windows-for-reads-and-writes).

The request over a budget gets a `429` before the route runs, and nothing is stored. `Retry-After`
and `detail` give the seconds until the window ends. Authenticated data requests count even when validation returns `422`.

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 42
Content-Type: application/problem+json

{"type":"about:blank","title":"Too many requests","status":429,
 "detail":"This API key has used its read budget for this minute. Retry in 42 s."}
```

An upload when the workspace already holds `SEARCH_API_MAX_DOCUMENTS` documents is a `409`
`Document limit reached`; deleting a document makes room
([D-070](decision-log.md#d-070-a-full-document-store-answers-409-before-any-model-work)). The
check runs before any summary or embedding work. Two uploads at the same moment can both pass a
nearly full store, so the cap can be exceeded by the uploads in flight.

## Endpoints

With authentication enabled, every operation below except `GET /health` uses
the `ApiKey` scheme and can return `401` or `429`. Keyless local servers omit those responses.

| Method | Path | Success | Errors |
|---|---|---|---|
| `POST` | `/clients` | `201` Client, `Location: /clients/{id}` | `400`, `401`, `409`, `413`, `422`, `429`, `503`, `500` |
| `GET` | `/clients/{client_id}` | `200` Client | `401`, `404`, `429`, `503`, `500` |
| `POST` | `/clients/{client_id}/documents` | `201` Document, `Location: /documents/{id}` | `400`, `401`, `404`, `409`, `413`, `422`, `429`, `503`, `500` |
| `POST` | `/clients/{client_id}/documents/upload` | `201` Document or `202` Progress | `400`, `401`, `404`, `409`, `413`, `415`, `422`, `429`, `500`, `503` |
| `GET` | `/documents/{document_id}/status` | `200` Progress | `401`, `404`, `429`, `500`, `503` |
| `GET` | `/clients/{client_id}/documents` | `200` Document[] (newest first) | `401`, `404`, `422`, `429`, `503`, `500` |
| `GET` | `/documents/{document_id}` | `200` Document | `401`, `404`, `429`, `503`, `500` |
| `DELETE` | `/documents/{document_id}` | `204` empty body | `401`, `404`, `429`, `503`, `500` |
| `DELETE` | `/clients/{client_id}` | `204` empty body | `401`, `404`, `429`, `503`, `500` |
| `GET` | `/health` | `200` `{"status":"ok","database":"ok"}` | `503`, `500` |
| `GET` | `/search?q=&type=&client_id=&limit=&mode=` | `200` Hit[] (best first, `[]` when none) | `401`, `422`, `429`, `503`, `500` |

An unknown path is a `404` problem; a wrong method a `405` problem with an `Allow` header.

Path parameters are named `client_id` and `document_id`; the brief's sketch calls the first one
`id`. The URLs are the same ([D-057](decision-log.md#d-057-name-path-parameters-after-the-resource-they-identify)).
In the `Location` column, `{id}` is the `id` field of the created resource.

### `POST /clients` — create a client

| Field | Type | Rules |
|---|---|---|
| `first_name` | string, **required** | trimmed; 1–100 chars |
| `last_name` | string, **required** | trimmed; 1–100 chars |
| `email` | string (`format: email`), **required** | trimmed, valid address (syntax only, no DNS), ≤ 254 chars; unique **ignoring case**; stored and returned as submitted |
| `description` | string | ≤ 2,000 chars; omitted or `null` → `""` |
| `social_links` | string[] | ≤ 10 links; each any non-blank text (a URL, `linkedin.com/in/jd`, `@jd`), trimmed, ≤ 2,048 chars; omitted or `null` → `[]` |

Response: the Client — the fields above plus `id` (UUID) and `created_at`. `description` is always
a string and `social_links` always an array, as in the brief's sketch.

**Changed in API 0.4 (D-068).** A client without a description is returned with
`"description": ""` (0.3 returned `null`) on create, read and search. Clients stored before 0.4
with no description read the same way. `social_links` no longer has to be an http(s) URL, and
`null` is accepted for both fields.

```bash
curl -i --json '{
  "first_name": "John",
  "last_name": "Doe",
  "email": "john.doe@neviswealth.com",
  "description": "Senior partner at Nevis Wealth.",
  "social_links": ["https://www.linkedin.com/in/john-doe-example"]
}' localhost:8000/clients
```

```http
HTTP/1.1 201 Created
location: /clients/3f6c2a8e-6d1b-4f0a-9c4e-2b7d5e8a1c90
content-type: application/json

{"first_name":"John","last_name":"Doe","email":"john.doe@neviswealth.com",
 "description":"Senior partner at Nevis Wealth.",
 "social_links":["https://www.linkedin.com/in/john-doe-example"],
 "id":"3f6c2a8e-6d1b-4f0a-9c4e-2b7d5e8a1c90","created_at":"2026-12-11T09:30:00.123456Z"}
```

The same email again, in any letter case → `409 Duplicate email`. After `make seed` the address
above already exists, so this call answers `409`; change the email to try it.

### `GET /clients/{client_id}` — get a client

```bash
curl -i localhost:8000/clients/$CLIENT_ID   # 200 Client
curl -i localhost:8000/clients/abc          # 404 Client not found (malformed id)
```

### `POST /clients/{client_id}/documents` — add a document

| Field | Type | Rules |
|---|---|---|
| `title` | string, **required** | trimmed; 1–300 chars |
| `content` | string, **required** | not blank; ≤ 100,000 chars; stored exactly as sent (no trim) |

A successful response includes `id`, `client_id`, `title`, `content`, `created_at`, `summary`,
`summary_source` and `tags`. The offline extractor scans the full upload and selects up to
three sentences within 300 characters. It favors amounts, deadlines and named holders, and
recognizes explicit English revisions such as “Corrected rent” or “Updated deadline”.
If no sentence fits, it clips the first. Check the original for context, especially when
a correction concerns only part of the document. Existing summaries stay as stored.
Its source is `extractive`. With [local Qwen](development.md#local-qwen-summaries) or
[hosted GPT-OSS](development.md#optional-groq-summaries) enabled, the API sends
a bounded prefix of `content` to the selected model. It returns a validated summary of up to
600 characters with source `llm` and 1–8 lowercase tags of 1–40 characters each. These
describe the document type and possible purposes, for example `["utility bill", "proof of address"]`.
Tags are suggestions. In a local test Qwen tagged a bill showing an amount due
as proof of payment. Verify the original before accepting a document as evidence.
A timeout, request failure or invalid summary or tag still returns 201 with the extractive
summary. Extractive summaries always have `tags: []`.
An unknown or malformed `client_id` returns `404 Client not found` before any call to the summarizer.
A full workspace returns `409 Document limit reached`, also before any call to the summarizer or the
embedding model (see [the document cap](#rate-limits-and-the-document-cap)).

```bash
CLIENT_ID=$(curl -s --json '{"first_name":"Ada","last_name":"Lovelace","email":"ada@example.org"}' \
  localhost:8000/clients | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')

curl -i --json '{"title":"Electricity bill March 2024","content":"Utility bill for 12 Main Street."}' \
  localhost:8000/clients/$CLIENT_ID/documents
```

```http
HTTP/1.1 201 Created
location: /documents/8b1e4d2c-0f3a-4c6e-9a7b-5d2f1e0c3b48
content-type: application/json

{"title":"Electricity bill March 2024","content":"Utility bill for 12 Main Street.",
 "id":"8b1e4d2c-0f3a-4c6e-9a7b-5d2f1e0c3b48","client_id":"<CLIENT_ID>",
 "summary":"Utility bill for 12 Main Street.","summary_source":"extractive","tags":[],
 "created_at":"2026-12-11T09:31:00.654321Z"}
```

### File imports

Use `POST /clients/{client_id}/documents/upload` with `multipart/form-data`.
The original JSON route still accepts a title and up to 100,000 characters of text.
The file route accepts one `file` and an optional `title` of 1–300 characters.
The filename without its extension supplies the default title.

With the local client id from the preceding example, run this from the repository root.

```sh
curl -i -F file=@docs/samples/harbour-statements.pdf \
  "localhost:8000/clients/$CLIENT_ID/documents/upload"
```

Small imports return the searchable document and `201`. The 21-page example
returns `202` with `Location: /documents/{id}/status` and `Retry-After: 2`.

```json
{"id":"8b1e4d2c-0f3a-4c6e-9a7b-5d2f1e0c3b48","status":"pending","completed":0,"total":10}
```

Poll the returned path every few seconds with the same credentials.
The counts measure indexed passages. Once all passages are embedded the worker
still needs to finish the summary and transaction.

```sh
DOC_ID='replace-with-the-id-from-the-upload'
curl "localhost:8000/documents/$DOC_ID/status"
curl "localhost:8000/documents/$DOC_ID"  # after ready
curl "localhost:8000/search?q=HARBOUR2021"
curl -X DELETE "localhost:8000/documents/$DOC_ID"  # remove your own sample
```

| State | Meaning |
|---|---|
| `receiving` | More upload parts needed. Counts refer to parts at this stage. |
| `pending` | Text saved for indexing. Checking status can restart unclaimed work. |
| `processing` | A worker holds the job. Continue polling. |
| `ready` | Document, summary and passages published together. |
| `failed` | Three embedding attempts failed. Delete this import and upload again after recovery. |

Active jobs count toward the document cap. Document reads, lists and search only
show ready documents. `DELETE /documents/{id}` cancels a queued job or removes a
ready document. Deleting the owner also removes staged parts and checkpoints.

**Limits.** Text PDFs, DOCX main body and UTF-8 TXT only. No OCR, decryption,
image extraction or layout preservation. PDF pages and explicit DOCX page breaks
are counted. DOCX pagination is approximate. TXT has no page count. A file goes
to the worker at 2 MiB or more, over 20 pages, over 20,000 characters or over
4,000 words. Parsing happens before acceptance. Maximums are 25 MiB, 250 pages,
400,000 extracted characters and 80,000 words. DOCX main XML is limited to 8 MiB
and the archive to 4,096 entries. Unsupported formats get `415`, unreadable or
empty text gets `422` and size violations get `413`.

**Files above 4 MiB.** The playground handles splitting automatically. API clients
send consecutive 4 MiB slices to the same endpoint, with a shorter final slice
allowed. Use the same filename, `parts` count (2–7), and `part` starting at 1.
Send the first response's `id` as `upload_id` on all later requests. Each part
spends one write. The last response supplies the document id. Use its Location
for status. The transfer id only identifies unassembled bytes. The workspace
allows three partial transfers at once. A missing, expired or out-of-order part
returns `409`. Restart after resolving the conflict. Abandoned parts expire after
30 minutes and are removed on the next transfer or maintenance run.

### `GET /clients/{client_id}/documents` — list a client's documents

Newest first (`created_at` descending, ties by id); `[]` when the client has none; `404` when the
client does not exist.

```bash
curl localhost:8000/clients/$CLIENT_ID/documents
```

### `GET /documents/{document_id}` — get a document

```bash
curl -i localhost:8000/documents/$DOCUMENT_ID   # 200 Document; 404 Document not found
```

### Permanent deletion in API 0.3

**Every configured workspace key can delete any record.** Local servers without
configured keys allow deletion without authentication. Use only disposable records
that you created for testing. There is no undo operation.

- `DELETE /documents/{document_id}` removes that document and its search chunks.
  The owner and all other documents remain.
- `DELETE /clients/{client_id}` removes the client and **all** their documents
  and chunks atomically, including those beyond the first inventory page.
  The email becomes available for reuse.

Use the hyphenated UUID returned by the API. Send no request body. A successful
delete returns `204 No Content`. A malformed, unknown or previously deleted ID
returns the same `404` problem as GET. A failed authentication returns `401`.
After a timeout, check the resource with GET before deciding whether to retry.

```bash
# Use only the IDs from your own local create responses.
curl -i -X DELETE "http://127.0.0.1:8000/documents/${DOCUMENT_ID:?}"
curl -i -X DELETE "http://127.0.0.1:8000/clients/${CLIENT_ID:?}"
```

### `GET /health` — readiness

`200 {"status":"ok","database":"ok"}` when the database answers; `503` problem when it does not.
Compose's `api` healthcheck uses it.

```bash
curl -i localhost:8000/health
```

### `GET /search` — search clients and documents

| Param | Rules |
|---|---|
| `q` | **required**; trimmed, whitespace collapsed, then 1–200 characters (else `422`, `field: "q"`) |
| `type` | optional: `client` or `document` — only that kind of hit (else `422`, `field: "type"`) |
| `client_id` | Optional client UUID. Returns only that client’s documents. Omit `type` or set it to `document`. Invalid UUIDs and `type=client` with this filter return `422`. |
| `mode` | Optional. `hybrid` (default) includes semantic search. `keyword` skips the embedding model and keeps purpose expansion. Other values return `422`. |
| `limit` | optional: 1–100, default 20 — most hits returned (else `422`, `field: "limit"`) |
| `cursor` | Optional. Pass the previous page’s `X-Next-Cursor` with the same `q`, `type`, `client_id` and `mode`. |

When two clients have the same name, check their emails and use the selected
client’s ID. The [worked example](advisor-workflows.md#make-the-same-request-over-http)
selects an exact email before querying documents. An unknown ID returns `[]`. Both modes filter before ranking and
treat the entire query as document text, including any names.

```sh
curl -G localhost:8000/search --data-urlencode "q=proof of address" -d "client_id=$CLIENT_ID"
```

Without a client ID, try `Maria Garcia proof of address`, `Jane pension` or
`proof of address for María García`. The longest exact first, last or full name
(up to four words at either end) narrows document matches to all owners sharing
that name. Name-only and client-only searches keep their usual behavior.
This is a search filter. Access remains shared.

The response is one array of `ClientHit` or `DocumentHit` objects, best first.
Use the `type` field to distinguish the two schemas. Every hit has `type` (`client` or `document`), `score`
(0–1), `matched_fields` and `matched_terms`, plus `client`, or `document` and `highlight`.
Letter case and accents never matter (`maria garcia` finds María García).

See [pagination](#pagination) for continuation and ranking depth.

**Clients** get the score of their strongest match (D-032):

| Score | Match | Example |
|---|---|---|
| `1.0` | `q` equals the email, the first or last name, or the full name in either order | `Rossi Sofia`, `JOHN.DOE@neviswealth.com` |
| `0.8` | every word of `q` starts a word of the first name, last name or email (D-061) | `NevisWealth`, `tanaka-family-office`, `tanak akir` |
| `0.5`–`0.7` | small typo: the full name or the email's words look alike (trigrams), closer is higher | `Jon Doe` → John Doe |
| `0.4` | every (non-stop) word of `q` is a word of the description, plurals included | `vineyard`, `vineyards` |

A word starts at the beginning of a field or after a character that is not a letter or digit:
`ann` finds Ann and Annabel but not Joanna, and `q=a` no longer matches every client. The
email's top-level domain is not a word to start, so `com` matches no `.com` address on its own,
while `neviswealth.com` still does.

An exact email or multiword name match excludes clients whose only evidence is a
similar spelling. For example, `John Doe` keeps John's documents and other clients
named John Doe. `Jon Doe` still offers spelling suggestions, and `Doe` finds both
John and Jane. A match in a description still counts.

`matched_fields` lists the fields that matched (`description` is added whenever the description
matched too). In substring matching, `%`, `_` and quotes are just characters. A query
with no letter or digit returns `[]`.

**Keyword matches** require every non-stop word of `q` in the title, content or stored tags.
English stemming lets `tables` find `table`. Operators (`&`, `|`, `!`, quotes) are plain text.
Title words carry the most weight, followed by tags and content (D-039). Each field holding
a query word or matching evidence phrase appears in `matched_fields` as `title`, `content`
or `tags`. A document hit carries `document` = `{id, client_id, owner_name, title,
summary, content_preview, created_at}`. Use `owner_name` for display and `client_id` for identity. Both search channels reuse the stored summary.
The `content_preview` shows the first 300 characters verbatim. The hit's `highlight`
shows up to two passages from the title, content and matching tags with the matched words in
`<mark>…</mark>`. The highlight is plain text, not HTML: escape it before rendering as HTML.

**Semantic matches** can find a passage even without matching keywords. For example,
`employee shares vesting` finds the RSU grant letter. A semantic-only hit has empty
`matched_terms`, `matched_fields` of `["content"]` and an unmarked excerpt of the closest
passage, including its title. The excerpt is limited to 35 words and 300 characters.
A purpose narrowed by extra words still requires lexical evidence for that context.

**PDF citations.** A document hit can include a `source` object. After uploading
the [21-page sample](samples/harbour-statements.pdf), search for `HARBOUR2021`.
The hit has `source.page` equal to 21 and the reference appears in `source.excerpt`.
Page numbers start at 1 and count physical pages, including blank pages.
The excerpt is plain text from a single page, up to 300 characters. The offsets
count Unicode code points from zero in `GET /documents/{id}` → `content`.
In Python, `content[source["start"]:source["end"]]` equals `source["excerpt"]`.
In JavaScript, use `Array.from(content).slice(start, end).join("")`.

Keyword hits cite a matching passage. Semantic-only hits cite the start of the
closest passage, which may span several pages. The playground opens the
extracted text at that excerpt. The API omits `source` for title-only and
tag-only matches, other file types and hits without a verifiable passage.
PDFs imported before page tracking require a new upload to include citations.

**Ranking** uses reciprocal rank fusion (k=60) over the keyword and semantic lists.
With no keyword results, semantic matches need a cosine similarity of at least 0.67.
When keywords match, that threshold still applies to the same records. A passage
must reach 0.75 to add a different document ([benchmark](evals/075-results.md)).
The strongest document scores 0.7
when a document appears in both lists and 0.4 otherwise. Other documents score in proportion
to their fused rank (D-036, D-064). Equal scores list clients first, then the newest. A new document is searchable as soon as its
`POST` returns.

**Compare retrieval modes.** Search `employee shares vesting` in the playground and
choose **Compare documents**. This sends two reads with the same query, `type=document`
and `limit=5`. Keyword search uses the same client scoping, stemming and purpose
expansion as hybrid search. Only hybrid adds semantic passages. Compare the returned
documents and their ranks. Scores are relative to each list. The requests can observe
different data if someone edits the shared workspace between reads.

**When the embedding model is unavailable** search still answers `200` from the client channel
and the keyword channel, concept map included (`address proof` still finds the utility bill), and
adds the response header `X-Search-Degraded: semantic`. Without semantic matches no document
appears in both lists, so documents score at most 0.4. The header is absent on a healthy
search and for `type=client` or `mode=keyword`, which skip the model. JSON and small file uploads
return `503` if embedding fails. [Queued imports](#file-imports) retry and enter
`failed` after three embedding failures. Neither path publishes a document without
vectors (D-065). A lost database connection is still a `503` and any
other database error a `500` (D-058).

```bash
curl -iG localhost:8000/search -d q=NevisWealth
# HTTP/1.1 200 OK
# x-search-window: 200
# x-search-degraded: semantic      (only while the model is down)
```

**How client and document scores compare.** Both lie on one 0–1 scale, so the mixed list is
simply sorted by score. Documents top out at 0.7 (0.4 without agreement), the top of the
client typo band, so a client whose name or email matches `q` (`0.8` or `1.0`) always lists
above every document: `NevisWealth` lists John Doe before a memo titled "NevisWealth onboarding
memo". A typo match (`0.5`–`0.7`) or a description match (`0.4`) can sit below or between
documents (D-064).

```bash
curl -G --data-urlencode "q=cap table" localhost:8000/search
```

```json
[
  {
    "type": "document",
    "score": 0.7,
    "matched_fields": ["title", "content"],
    "matched_terms": ["cap table"],
    "highlight": "Angel investment <mark>cap</mark> <mark>table</mark> — Capitalization <mark>table</mark> of a seed-stage fintech startup …",
    "document": {"id": "…", "client_id": "…", "title": "Angel investment cap table",
                 "owner_name": "Noah Wealthy", "summary": "Capitalization table of a seed-stage fintech startup showing the client's 4 percent stake after a convertible note conversion.",
                 "content_preview": "Capitalization table of a seed-stage fintech startup …",
                 "created_at": "…"}
  }
]
```

`q=Rossi` → Sofia Rossi (`client`, `1.0`, `matched_fields: ["last_name", "email"]`), then her
"Certificate of inheritance" (`document`, `0.4`, `content`); `&type=document` keeps only the
certificate, `&limit=1` only the client.

**Years in document searches.** Standalone years from 1900 through 2099 must all
occur as indexed terms in the title or body of the same document. This also applies
to semantic hits. A tag or upload date alone cannot supply a year. For example,
`Maria Garcia 2023 tax filing` finds her 2023 return. A year is a text constraint.
A comparison document mentioning two years can match either. Check which year the
document covers before relying on it. Client search is unchanged. Set `type=document`
to exclude a matching owner when no document exists for that year.

**Documents by purpose** (concept map, D-035, D-072): a purpose phrase in `q` — `address proof`,
`proof of residence`, `identity document`, `ID`, `proof of income`, `source of wealth`, `risk
appetite`, `estate planning`, `lease`, `PEP`, `IPO`, … — also finds the documents that serve it (`utility bill`, `bank
statement`, `tenancy agreement`, `passport`, `payslip`, `tax return`, `certificate of
inheritance`, `trust deed`, …), at half the weight of the query's own words. The other words of
`q` stay required (`proof of income 2023` → only the 2023 tax return), except words that only say
"a document" (`docs`, `documents`, `copy`, `scan`, …: `ID docs` finds the passport and licence).
Payroll queries such as `pay slips` include common spellings such as `payslip`
and `salary slip`. A `pay stub` or `paystub` also matches `proof of income`.
Searches for `proof of domicile` and `evidence of residence` can find utility bills.
Home address phrases include residential leases. A generic lease
alone no longer qualifies through that expansion. Direct lease searches still work.
Words that already name the evidence (`id card`, `lease agreement`) stay precise. For example,
`utility bill` finds utility bills, not every proof of address. `matched_terms` lists `q` when the
document holds its words, then each evidence phrase that matched:

```bash
curl -G --data-urlencode "q=address proof" localhost:8000/search
```

```json
[
  {
    "type": "document",
    "score": 0.4,
    "matched_fields": ["title", "content"],
    "matched_terms": ["utility bill", "electricity bill"],
    "highlight": "<mark>Electricity</mark> <mark>bill</mark> March 2024 — Con Edison <mark>electricity</mark> <mark>utility</mark> <mark>bill</mark> for the service <mark>address</mark> …",
    "document": {"id": "…", "client_id": "…", "title": "Electricity bill March 2024",
                 "owner_name": "John Doe", "summary": "Con Edison electricity utility bill for the service address 12 Main Street, New York, NY. Amount due $84.20 by 20 April 2024. Account holder: John Doe.",
                 "content_preview": "Con Edison electricity utility bill for the service address …",
                 "created_at": "…"}
  }
]
```

followed by the bank statement, the tenancy agreement and the water and gas invoice.

## Errors

Every error is an RFC 9457 problem with `Content-Type: application/problem+json` (D-012):

| Field | Meaning |
|---|---|
| `type` | Always `about:blank` (the status code says it all) |
| `title` | Short, stable summary — safe to match on |
| `status` | The HTTP status, repeated |
| `detail` | Human-readable explanation |
| `errors` | `422` only: one `{field, message}` per invalid field |

| Status | `title` | When |
|---|---|---|
| `400` | `Bad Request` | Body decoding failed, for example invalid byte encoding |
| `401` | `Unauthorized` | Missing or invalid API key when [authentication](#authentication) is enabled |
| `404` | `Client not found` / `Document not found` / `Not Found` | Unknown or malformed path ID, unknown path |
| `405` | `Method Not Allowed` | Wrong method (`Allow` header lists the right ones) |
| `409` | `Duplicate email` / `Document limit reached` | `POST /clients` with an email that exists, ignoring case; a document upload when the workspace is [full](#rate-limits-and-the-document-cap) |
| `413` | `Request Entity Too Large` | JSON body exceeds 1 MiB or file limits exceeded |
| `415` | `Unsupported Media Type` | Unsupported upload extension |
| `422` | `Invalid request` | Missing/invalid fields, unparseable JSON, or a non-JSON content type |
| `429` | `Too many requests` | The key's [read or write budget](#rate-limits-and-the-document-cap) is spent; `Retry-After` gives the seconds to wait |
| `500` | `Internal server error` | Anything unexpected, including a SQL, schema or data error in the database (logged server-side with its type; generic body) |
| `503` | `Service unavailable` | Database connection lost, refused or timed out (including during the rate limit check), or the embedding model failed during document creation. Search degrades to keywords instead (`X-Search-Degraded: semantic`). |

`422` lists every bad field at once. `field` is a dotted path into the body (`social_links.0`), or
`body` when the body as a whole is unusable:

```bash
curl -i --json '{"first_name":" ","email":"not-an-email"}' localhost:8000/clients
```

```http
HTTP/1.1 422 Unprocessable Entity
content-type: application/problem+json

{"type":"about:blank","title":"Invalid request","status":422,
 "detail":"The request has invalid or missing fields.",
 "errors":[
   {"field":"first_name","message":"String should have at least 1 character"},
   {"field":"last_name","message":"Field required"},
   {"field":"email","message":"Not a valid email address: An email address must have an @-sign."}]}
```

```bash
curl -i -d 'first_name=x' localhost:8000/clients   # 422, field "body": not a JSON object
curl -i localhost:8000/clients/abc                  # 404 Client not found
curl -i -X DELETE localhost:8000/clients            # 405, Allow: POST
```

## Demo data

`make seed` posts the golden dataset (`evals/datasets/search_golden.json`: 8 clients, 18
documents, fictional) through this API and prints each fixture key with its new id. Re-running it
verifies existing fixtures and recreates missing clients or documents, including
intentionally deleted seed data. Conflicts stop the import.
