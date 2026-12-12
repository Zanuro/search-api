# Search examples

These nine response excerpts come from the [deployed API](https://nevis-search-api.vercel.app/docs)
on 2026-12-12. They preserve result order and all values shown. Only the last request
returns an error. For the complete field list see the [API reference](api.md).

The bill below retains its original stored summary. New uploads prioritize the account holder
over the billing period. See the [summary checks](evals/058-summaries.md).

Run the commands as written after `make seed` on a fresh local stack with no keys.
To replay them online, enter the same query parameters in Swagger after **Authorize**.
For curl, supply the reviewer key in `SEARCH_API_LIVE_KEY` through your environment
and pass the header via standard input. For example, to find John Doe, run

```bash
printf 'X-API-Key: %s\n' "$SEARCH_API_LIVE_KEY" | \
  curl -H @- 'https://nevis-search-api.vercel.app/search?q=NevisWealth'
```

## Find a client by company

```bash
curl 'http://localhost:8000/search?q=NevisWealth'
```
```json
[{
  "type": "client", "score": 0.8, "matched_fields": ["email"],
  "client": {"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}
}]
```

## Find proof of address

The top result shows which evidence matched the request. Remove `limit=1` to see all four.

```bash
curl 'http://localhost:8000/search?q=address+proof&limit=1'
```
```json
[{
  "type": "document", "matched_terms": ["utility bill", "electricity bill"],
  "document": {
    "title": "Electricity bill March 2024",
    "summary": "Con Edison electricity utility bill for the service address 12 Main Street, New York, NY. Billing period 1 March 2024 to 31 March 2024. Amount due $84.20 by 20 April 2024."
  }
}]
```

## Try a typo

```bash
curl 'http://localhost:8000/search?q=Jon+Doe&limit=1'
```
```json
[{"type": "client", "score": 0.609090912, "client": {"first_name": "John", "last_name": "Doe"}}]
```

## Omit accents

```bash
curl 'http://localhost:8000/search?q=maria+garcia'
```
```json
[{"type": "client", "score": 1.0, "client": {"first_name": "María", "last_name": "García"}}]
```

## Paraphrase a document

Semantic search finds the grant even though the document never says “employee”.
A semantic match alone leaves `matched_terms` empty.

```bash
curl 'http://localhost:8000/search?q=employee+shares+vesting'
```
```json
[{"type": "document", "matched_terms": [], "document": {"title": "RSU grant letter"}}]
```

## See clients and documents together

```bash
curl 'http://localhost:8000/search?q=Rossi'
```
```json
[
  {"type": "client", "score": 1.0, "client": {"first_name": "Sofia", "last_name": "Rossi"}},
  {"type": "document", "score": 0.4, "document": {"title": "Certificate of inheritance"}}
]
```

## Filter the same search to documents

```bash
curl 'http://localhost:8000/search?q=Rossi&type=document'
```
```json
[{"type": "document", "score": 0.4, "document": {"title": "Certificate of inheritance"}}]
```

## Search for something unrelated

```bash
curl 'http://localhost:8000/search?q=quantum+chromodynamics'
```
```json
[]
```

## Send a blank query

An empty `q` returns `422` with `Content-Type: application/problem+json`.

```bash
curl -i 'http://localhost:8000/search?q='
```
```json
{
  "type": "about:blank",
  "title": "Invalid request",
  "status": 422,
  "detail": "The request has invalid or missing fields.",
  "errors": [{"field": "q", "message": "Must not be blank"}]
}
```
