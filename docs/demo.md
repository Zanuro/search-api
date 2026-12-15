# Assignment demo paths

[Run locally](../README.md#quick-start) · [Watch the sixteen videos](../README.md#demos) · [API reference](api.md) · [Troubleshooting](development.md#local-troubleshooting)

[Review one client’s documents](advisor-workflows.md) explains how to distinguish
two people with the same name, follow a PDF citation and check evidence before a meeting.

## Replay the local paths

Run `make seed`, then open the [local playground](http://localhost:8000/).
Use fictional data and skip the sign-in step on the default local setup.
Clear the search box to return to the examples. The type filter and the
open detail panel stay in place. Changing the type reruns a displayed search
from page one. The reminder below the query caption marks unsent edits.
Press Enter or select **Search** to submit them, even while the previous
search is running.

The heading counts results on the current page. **More available** means
there is another page. On mobile, open a record and choose **Back to results**
to return to the same row without losing expanded match details.

| Clip | Steps and expected result |
|---|---|
| [Create and find a document](demos/local-start.mp4) | Choose **New client** and save Mina Holt with `mina.holt@example.org`. Add **March account notice** with the text `Utility bill for 12 Cedar Way. Balance due EUR 48 on 6 April 2026.` Select **Documents** and search `Mina Holt address proof`. Expand **Why this matched**. The body supplies the evidence. Use **View client** to remove your temporary client, then search her email under **Clients**. |
| [Two clients named Alex Reed](demos/namesake-search.mp4) | Choose the Cedar email, search within the profile and compare results. The Maple statement appears after **All clients**. The recording creates both namesakes. |
| [Review a new payslip](demos/evidence-update.mp4) | Check an empty client’s five follow-ups. Add an April payslip and reopen **Meeting prep**. Three categories remain. Select **EUR 3,250** to verify net pay. |
| [Check a bill for one client](demos/scoped-pdf.mp4) | Generate the PDF sample. Search Nora’s documents for `bill HARBOUR2021`. Select the hybrid result in **Compare documents**, check page 21 and return to the client’s three files. |
| [Prepare for a meeting](demos/meeting-prep.mp4) | Open María García, choose **Meeting prep** and select **EUR 12,400**. Check “Closing balance” in the highlighted source, then return to the same entry. |
| [Search one client](demos/client-search.mp4) | Select **NevisWealth**, open John Doe, check his email and choose **Search this client’s documents**. Search `proof of address`. Both comparison columns stay within John’s files. Choose **All clients** to see María’s documents too. |
| [Check a PDF citation](demos/pdf-citations.mp4) | Create the PDF sample, search for `bill HARBOUR2021` and choose **Page 21**. Verify the reference and USD 114 in the highlighted passage. Delete the temporary sample client. |
| [Generate a PDF sample](demos/pdf-samples.mp4) | Open [PDF samples](../README.md#try-sample-pdfs), download the payslip and choose **Create PDF sample**. When the electricity bills open, choose **HARBOUR2021** and expand **Why this matched**. Check **View client** for all three records and remove your own sample. |
| [Upload a 21-page PDF](demos/file-upload.mp4) | Create a fictional client, choose **Add document**, drop the [sample PDF](samples/harbour-statements.pdf) into the form and save. Look for the indexing status, then the summary. Search for `HARBOUR2021` under **Documents** and open **Why this matched**. Remove the temporary client and repeat the search. |
| [Exact names and years](demos/precise-search.mp4) | Select **Clients** and try `Doe`, then `John Doe`. Expect two clients, then one. Switch to **Documents**. Try `Maria Garcia 2024 tax filing` and change 2024 to 2023. Only the second search returns a filing. |
| [Swagger retry](demos/swagger.mp4) | Open [Swagger](http://localhost:8000/docs) → **GET /search** → **Try it out**. Keep `NevisWealth` and set `cursor` to `old-page`. **Execute** returns 422 with a field error. Clear the cursor and retry to get John Doe and a 200 response. |

[Play the videos online](https://nevis-search-api.vercel.app/walkthroughs/index.html) or open the
[offline playlist](demos/index.html) from a local checkout. The other five clips
use a temporary key to demonstrate the protected workspace, including 401 recovery.

## Meeting prep

Open a client and choose **Meeting prep** to review their name, email,
description and documents. The view uses the same four-document pages as
**Documents** and **Evidence**. It runs in the browser without another model
call. Select a document title to open it, or a date or amount to highlight the
exact text. **Back to meeting prep** restores the loaded pages and keyboard focus.

The five checks cover address, identity, income, employment and source of wealth.
A category appears for follow-up only after the last page, when no title or body
contains one of the reviewed evidence phrases. A mention can refer to a requested
document. A paraphrase may go undetected. Check the original before deciding what
to request. Pending imports appear after publication and reopening the client.

Each document shows up to three distinct date matches and three distinct
amounts, in body order then title order. These include ISO dates, English month
and year expressions, selected tax or expiry years and amounts with a leading
currency code or symbol. The preview can miss other formats. It does not
validate dates, infer currency, total balances or decide which figures are current.

## Reproduce the videos

Run `make record-demos` from the repository root with Docker Compose supporting
`!override`, Make, uv and FFmpeg with libx264. The command installs Chromium,
then records eleven keyless paths and five protected paths on separate disposable
stacks. The [Playwright script](../scripts/record_demos.py) adds a pointer and captions.
It checks the UI and HTTP responses before replacing each group of MP4 files in
[demos/](demos/). Both stacks are removed on exit. Generated names and IDs vary.
To record the first three advisor walkthroughs, run
`bash scripts/demo-local.sh record-local client-search pdf-citations meeting-prep`.
To record the namesakes, payslip and client PDF checks, run
`bash scripts/demo-local.sh record-local namesake-search evidence-update scoped-pdf`.
To reproduce the PDF generator clip, run `bash scripts/demo-local.sh record-local pdf-samples`.
For the manual PDF upload, run `bash scripts/demo-local.sh record-local file-upload`.
The recording verifies a real HTTP 202, a successful status check, the last-page
highlight and a successful deletion.

## Try the playground

Open the [playground](https://nevis-search-api.vercel.app/). Click **Connect**
and enter the private reviewer key. Choose an example or type a query and
filter by result type. Select a match to read the full record. **View JSON**
shows the last response, including its status and next cursor.

Start with the [advisor review](demos/advisor-review.mp4) for a 21-second tour.
The following paths use read-only requests.

1. Choose **address proof** and expand **Why this matched** on the electricity bill.
   The highlighted passage shows which terms matched.
2. Choose **Maria Garcia proof of address**. Open the client, switch to **Evidence**
   and expand **Proof of address**. Inspect the marked source in either document.
   Results cover only the pages loaded. A phrase match always needs review.
3. Choose **employee shares vesting**, then **Compare documents**. On a freshly
   seeded stack, the RSU grant appears only in the hybrid list. Comparison uses
   two extra reads and stays unavailable during semantic outages.

Use **Collapse generator** to hide the preview while searching.
In **Random sample** mode the generator previews a fictional client locally with a random name,
occupation and goal, an email on an invented company domain (such as
`harbourlight-capital.com` or `alder-and-finch.co.uk`) or on gmail, outlook or
proton, sometimes a social link, and one to five KYC documents (bills, bank
statements, passports, payslips, tax returns, inheritance and sale papers,
questionnaires). **Shuffle** draws a new client. **Documents** sets the count,
**Add another** adds one, and **Re-roll documents** draws new ones. The hint
says how many writes the sample uses: one for the client and one per
document, out of the default 30 per minute for a keyed server. After a first sample,
**Same company as last sample** keeps its company domain, so a domain search
returns several clients. **Create sample** saves the client and its documents
in the shared workspace, then fills the search box with the company's domain
word (or a purpose such as `proof of income` for a personal email) and lists
this sample's searches. If an upload fails, inspect the saved client before
retrying. **New client** and **Add document** let you supply fictional details
manually. When finished, delete only your own temporary client and confirm the
cascade. Disconnect to clear the page and key.

To try domain search, create a sample, then search its domain word, for example
`harbourlight-capital`. To try purposes, search `address proof`, `proof of
identity`, `proof of income`, `source of wealth` or `risk profile`. Every
generated document names its purpose and its kind, so each of these finds it.

For an isolated browser check, run `make test-playground`. It installs
Playwright Chromium through uv, creates a disposable Docker stack and runs
desktop and mobile layout checks. It also blocks third-party requests while
opening Swagger UI, checks all 11 operations, opens the authorization dialog
and executes the health request. It imports the sample generator with fixed
seeds (variety, one to five documents, no `example.org`, the write count), then
saves samples covering every document kind and checks that search finds each by
its purpose and each company client by its domain word. No hosted credentials
are used.

For the API reference start at [Swagger on Vercel](https://nevis-search-api.vercel.app/docs).
Authorize with the private reviewer key. Only enter fictional data. Anyone
with a key can search the whole workspace. Use the local walkthrough for
successful creates and deletes to keep the shared fixtures intact.

| Run | Command | Scope |
|---|---|---|
| Smoke | `make test-live` | Nine read-only checks, including the public playlist and video ranges |
| Hosted walkthrough | `make test-e2e` | 40 checks on the exact reviewer alias, including rejected POSTs |
| Full local walkthrough | `make test-e2e-local` | The same 40 plus create, read, search, pagination, deletion and recovery on disposable Docker services |

Run `make setup` first. The first two commands use [private live settings](deployment.md#try-the-reviewer-api).
The local command uses Docker Compose with support for `!override`, generates
its own key, disables Groq, publishes a random loopback port and removes its
own project and volume. The first build fetches the local model.

## 1. Find a client

In **GET /search** enter the query and leave other parameters empty unless
specified. Read the first hit, its type and matched fields.

| Query | What to look for |
|---|---|
| `NevisWealth` | John Doe first, matched by email domain |
| `maria garcia` | María García, including the accented surname |
| `vineyard` with `type=client` | Sofia Rossi from her description |
| `Jon Doe` | John Doe among the first three despite the typo |
| `Rossi` | Both client and document hits. Add `limit=1` to see just the first. |

## 2. Find evidence and verify a summary

1. Search for `address proof` with `limit=3`. Open **Electricity bill March 2024**.
   Its preview says “utility bill”. Another bill can rank first on the shared demo.
   To narrow the list, search for `electricity bill March 2024`.
2. Copy the document ID into **GET /documents/{document_id}**. Compare the
   summary, client ID and original content. The creation timestamp has a timezone.
3. Read the owner with **GET /clients/{client_id}** and the inventory with
   **GET /clients/{client_id}/documents**. The bill belongs to John Doe.
4. Search `employee shares vesting`. Find the RSU grant with empty
   `matched_terms`. The semantic hit's summary matches the stored document.
5. Search `quantum chromodynamics` or `@@@`. Expect a 200 empty array on
   the seeded workspace. Newly added records could change the first result.

The automated suite also runs every [golden query](../evals/datasets/search_golden.json)
including KYC evidence, paraphrases and combined terms. It identifies seed clients
by email and documents by fixture title. Additional results still occupy ranks.
The bill path separately verifies IDs, content, summary and ownership.

## 3. Recover from errors

Use **GET /health** after a rejection. Expect a 200 response with both
`status` and `database` set to `ok`. Run the original client search again.
Swagger can prevent submission of invalid inputs. Use the automated walkthrough
for malformed requests.

| Action | Expected outcome |
|---|---|
| Remove authorization or use an incorrect key | 401 and an API key challenge |
| Supply an unknown client UUID or a malformed document ID | 404 |
| POST to the search route | 405 |
| Verify the seeded John Doe record, then submit that same email again | 409 |
| Omit q, use whitespace or 201 characters, a bad type, limit 0 or 101 | 422 with field errors |
| Submit malformed JSON, missing names, an invalid email or blank content | 422 |
| Use a 200-character query and limit 100 | Valid request |

The hosted suite sends a duplicate only after reading the exact seeded owner.
It never requests a successful create. Every error is checked as a structured
problem. Only the local stack exercises outages and oversized bodies.

## 4. Create and page locally

For manual testing start a local stack with `make seed`. Open
[local Swagger](http://127.0.0.1:8000/docs). The automated local command uses a
fresh database each time. Manual examples leave records in your local database.

1. POST `{"first_name":"Ash","last_name":"Demo","email":"ash@example.org"}`
   to `/clients`. Expect 201 and a Location header. GET that path. An omitted
   description returns `""`. Social links accept nonblank strings, including handles.
2. POST `{"title":"Orchid receipt","content":"Orchid paid EUR 89 on 4 May 2027."}`
   under the new client. Expect 201. Follow Location and search `Orchid`.
   Confirm the same document ID and summary. A case-only duplicate email returns 409.
3. List John Doe's documents with `limit=1`. Copy the response header
   `X-Next-Cursor` into `cursor` on the next request. Repeat with `q=Rossi`
   on search. A malformed cursor returns 422. [Limits](api.md#pagination)
4. A NUL character in text returns 422. A body over 1 MiB returns 413.
   The automated test confirms the rejected uploads left no documents.
5. To see the database outage locally, stop the database in a disposable
   stack, check for 503 on health and search, restart it and verify both return
   200. Keep recovery drills away from the hosted workspace.

## 5. Clean up the local records

In local Swagger, copy the ID from the Orchid receipt you just created.
Use **DELETE /documents/{document_id}** and expect 204. Reading it again
returns 404. The client is still available. Now delete your temporary client
using **DELETE /clients/{client_id}**. This permanently deletes every remaining
document for that client. A repeat returns 404. [Curl examples](api.md#permanent-deletion-in-api-03)

The local suite creates a separate client with two receipts. It deletes one,
verifies the other still exists, then deletes the client and checks that neither
receipt remains in search. Hosted checks never issue DELETE.

## Verification on 12 December 2026

The 40 hosted checks passed three times on version 0.1.0. The Docker walkthrough
passed all 42 on 0.2.0 and SQL verified the created receipt, owner, summary
and embedding row. Separately, stopping the isolated database returned two
503 problems. Restarting only the database restored health and client search.
These runs did not promote a release or add records to the hosted workspace.

The API 0.3 rerun passed all 43 local cases including authenticated deletion
and cascade cleanup. The Vercel deployment was unchanged during this rerun.

After deployment, all eight smoke tests and 40 hosted checks passed on the
[Nevis domain](https://nevis-search-api.vercel.app/). A separate API 0.3
verification created one fictional client and two documents, deleted one
document and then the client. The database checksums matched the original
snapshot after cleanup.
