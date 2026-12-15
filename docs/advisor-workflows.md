# Review one client’s documents

An advisor has a meeting with Alex Reed. Two clients share that name, and both
have a utility bill. How do you find the right bill, check the amount and see
what else to ask about?

[Watch online](https://nevis-search-api.vercel.app/walkthroughs/index.html) · [Offline playlist](demos/index.html) · [Run locally](../README.md#quick-start) · [Search API](api.md#get-search--search-clients-and-documents)

## Choose the right Alex Reed

[Watch the two Alex Reeds](demos/namesake-search.mp4) · [Try it with John Doe](demos/client-search.mp4)

1. Search for `Alex Reed`. Open the profile with `Cedar@example.org` and
   check the email against the meeting invitation.
2. Choose **Search this client’s documents**. Check the name and email above
   the results. The type filter stays on documents while this client is selected.
3. Enter `proof of address`. Only **Cedar statement** appears. Select
   **Compare documents** and check that both columns exclude **Maple statement**.
4. Close the comparison and choose **All clients**. The same query now includes
   **Maple statement**, which belongs to the other Alex.

The recording creates these two profiles on a disposable stack. With the
standard seed, open John Doe via **NevisWealth**, check
`john.doe@neviswealth.com` and repeat steps 2–4. Look for **Electricity bill
March 2024**. María García’s documents can appear again after you clear the filter.

### Why the profile matters

| Action | Which records can match? |
|---|---|
| Search for `Alex Reed proof of address` across the workspace | Documents owned by either Alex Reed. The name alone cannot distinguish them. |
| Select the Cedar profile and search for `proof of address` | Documents whose owner ID matches the selected profile. Both keyword and hybrid search apply that filter before ranking. |
| Open **Documents** on the profile | The client’s inventory in newest-first order, including files that would not match the query. |

The filter persists across searches, comparisons and result pages. Inside
a profile search, every word in the query is document text. Leave the client’s
name out unless you want to find those words in a document. **All clients**
clears the selection. Anyone with workspace access can do this. The filter
does not grant or restrict permissions.

### Make the same request over HTTP

Use the local seed and `jq`. The first request finds John by email and selects
his exact record. The second uses its UUID. You can compare the returned
`client_id` values with the selected ID.

```sh
CLIENT_ID=$(curl -fsSG http://localhost:8000/search -d type=client \
  --data-urlencode 'q=john.doe@neviswealth.com' |
  jq -er '.[] | .client | select(.email == "john.doe@neviswealth.com") | .id') &&
curl -fsSG http://localhost:8000/search -d "client_id=$CLIENT_ID" \
  --data-urlencode 'q=proof of address' -d mode=hybrid |
  jq '.[] | .document | {client_id, title}'
```

Switch to `mode=keyword` to skip semantic retrieval. With `client_id`, omit
`type` or use `type=document`. A malformed UUID or `type=client` returns
`422`. An unknown UUID or a search with no matches returns `[]`. Restart
[at page one](api.md#pagination) when changing the client, query, mode or type.

## Check the supporting PDF

[Watch the page jump](demos/pdf-citations.mp4) · [Compare results within Nora’s files](demos/scoped-pdf.mp4)

Create the [fictional PDF sample](../README.md#try-sample-pdfs). Once the bills
open, choose **View client**, verify Nora Reed’s generated email and select
**Search this client’s documents**. Enter `bill HARBOUR2021`.

- Choose **Page 21** or select the bill in **Compare documents**. Both routes
  open the highlighted passage in the extracted text. Check the reference and
  the USD 114 due alongside it.
- Return via **View client** and choose **Meeting prep**. The 21 bills are
  pages of one file. Nora has three documents in total.
- For an API check, compare `source.excerpt` with the slice of the document
  body at `source.start` through `source.end` (exclusive). The
  [offset examples](api.md#get-search--search-clients-and-documents) explain how to count Unicode characters.

On the shared deployment, another client can have the same sample PDF.
Check the email above the results. A name inside the PDF describes its
contents and can differ from the profile that owns the upload. After cleanup,
another client’s copy can still appear in a workspace search.

A page link needs a verifiable passage. A title-only match, another file
format or an older PDF without page data may have no link. The playground
displays the extracted text. Original uploads are discarded after parsing.

## Prepare for the meeting

[Review María’s balance](demos/meeting-prep.mp4) · [See what changes after a payslip arrives](demos/evidence-update.mp4)

1. Find `Maria Garcia`, verify the profile and open **Meeting prep**.
   Read the overview and the list of documents. If you see **Partial review**,
   choose **Load more** until all pages are loaded. Each page holds up to four files.
2. Check **Evidence to follow up**. It lists categories with no matching phrase
   in any loaded title or body. The five checks cover address, identity, income,
   employment and source of wealth. Use **Evidence** to inspect possible matches.
3. Select **EUR 12,400** on the June statement. The source identifies the figure
   as a closing balance. Choose **Back to meeting prep** to continue at that entry.
   Select **June 2024** to check the date in the title.
4. To see the list change, create a fictional client locally. Start with an
   empty profile, then add **April payslip** with the text
   `Monthly payslip. Net pay EUR 3,250 on 2026-04-06.` Reopen the profile.
   Income and employment now have possible matches. Three categories remain.

A phrase can mention a requested document, and different wording can go
undetected. Confirm the source before requesting more evidence. The view
shows up to three distinct dates and three amounts per file. It does not
calculate a current balance or validate expiry dates. See the [matching
rules](demo.md#meeting-prep) for supported formats.

## Run the checks yourself

Run `make test-playground` for desktop and mobile checks. To recreate the three
additional recordings on a disposable database, run the following command
with the [recording prerequisites](demo.md#reproduce-the-videos).

```sh
bash scripts/demo-local.sh record-local namesake-search evidence-update scoped-pdf
```

For manual tests, use fictional data. The hosted workspace is shared and may
send document text to the summary provider. Check the email before deleting
a sample you created. Deleting the client removes all their documents.
