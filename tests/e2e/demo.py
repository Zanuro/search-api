"""Assignment walkthrough. Static scenario labels keep failures free of keys and payloads."""

import httpx
import pytest
from pydantic import SecretStr, TypeAdapter

from search_api.domain.clients import Client
from search_api.domain.documents import Document
from search_api.domain.search import SearchHit
from search_api.evals.golden import GoldenQuery, load_eval_dataset
from search_api.evals.metrics import evaluate_query
from search_api.seed import DEFAULT_DATASET
from search_api.web.problems import PROBLEM_JSON, Problem
from tests.live import checks

DATA = load_eval_dataset(DEFAULT_DATASET)
CLIENTS = {c.email: c.key for c in DATA.clients}
DOCUMENTS = {d.title: d.key for d in DATA.documents}
HITS = TypeAdapter(list[SearchHit])


def verify_origin(url: str):
    if url != "https://nevis-search-api.vercel.app":
        pytest.fail("Use the Nevis Search API reviewer alias", pytrace=False)


def request(
    api: httpx.Client,
    key: SecretStr,
    label: str,
    path: str,
    status: int = 200,
    *,
    body: bytes | None = None,
    method: str = "GET",
):
    headers = {"X-API-Key": key.get_secret_value()}
    if body is not None:
        headers["Content-Type"] = "application/json"
    try:
        response = api.request(
            method if body is None else "POST",
            path,
            headers=headers,
            content=body,
            timeout=60,
            follow_redirects=False,
        )
    except httpx.RequestError:
        failure = "request failed"
    else:
        if response.status_code == status:
            return response
        failure = f"HTTP {response.status_code}, expected {status}"
    pytest.fail(f"{label} - {failure}", pytrace=False)


def rejected(api, key, label, path, status, body=None):
    r = request(api, key, label, path, status, body=body)
    problem = checks._json(label, r, TypeAdapter(Problem))
    if (
        r.headers.get("content-type") != PROBLEM_JSON
        or problem.status != status
        or problem.type != "about:blank"
        or not problem.title
        or not problem.detail
        or (status == 422 and not problem.errors)
        or b"Traceback" in r.content
    ):
        pytest.fail(f"{label} - invalid problem response", pytrace=False)
    checks.health(api)


def search(api, key, label, **params):
    response = request(api, key, label, "/search?" + str(httpx.QueryParams(params)))
    return checks._json(label, response, HITS)


def ranking(api, key, query: GoldenQuery):
    hits = search(api, key, query.id, q=query.q, limit=100)
    ranked = []
    seen = set()
    for hit in hits:
        if hit.type == "client":
            ident = hit.client.id
            fixture = CLIENTS.get(hit.client.email)
        else:
            ident = hit.document.id
            fixture = DOCUMENTS.get(hit.document.title)
        if (hit.type, ident) in seen:
            pytest.fail(f"{query.id} - duplicate result", pytrace=False)
        seen.add((hit.type, ident))
        # Non-fixture hits still occupy a rank and count against empty expectations.
        ranked.append(fixture or f"other-{len(ranked)}")
    if not evaluate_query(query, ranked).passed:
        pytest.fail(f"{query.id} - missed ranking expectation", pytrace=False)


def verify_inventory(api, key, bill: Document):
    path = f"/clients/{bill.client_id}/documents"
    url = path
    seen = set()
    # Keep a bad deployment from sending the walkthrough into an endless loop.
    for _ in range(50):
        row = request(api, key, "inventory", url)
        docs = checks._json("list", row, TypeAdapter(list[Document]))
        if bill in docs:
            return
        token = row.headers.get("X-Next-Cursor")
        if not token or len(token) > 512 or token in seen:
            break
        seen.add(token)
        url = path + "?" + str(httpx.QueryParams(cursor=token))
    pytest.fail("inventory - expected bill missing or continuation failed", pytrace=False)


def bill_owner(api, key) -> Client:
    hits = search(api, key, "utility bill", q="address proof", type="document")
    for hit in hits[:3]:
        if hit.type == "document" and hit.document.title == "Electricity bill March 2024":
            preview = hit.document
            row = request(api, key, "read bill", f"/documents/{preview.id}")
            bill = checks._json("bill", row, TypeAdapter(Document))
            row = request(api, key, "read owner", f"/clients/{bill.client_id}")
            owner = checks._json("client", row, TypeAdapter(Client))
            if (
                bill.id == preview.id
                and bill.client_id == preview.client_id == owner.id
                and owner.email == "john.doe@neviswealth.com"
                and "utility bill" in bill.content.lower()
                and bill.summary == preview.summary
                and bill.created_at.tzinfo
            ):
                verify_inventory(api, key, bill)
                return owner
    pytest.fail("bill - expected client, document and summary to agree", pytrace=False)


def create_journey(api: httpx.Client, key: SecretStr):
    """Only on a new loopback stack. Never follow returned Location URLs."""
    if api.base_url.host != "127.0.0.1":
        pytest.fail("creation requires loopback", pytrace=False)
    payload = b'{"first_name":"Ash","last_name":"Demo","email":"ash@example.org"}'
    r = request(api, key, "create client", "/clients", 201, body=payload)
    client = checks._json("create client", r, TypeAdapter(Client))
    path = f"/clients/{client.id}"
    if (
        r.headers.get("location") != path
        or client.email != "ash@example.org"
        or client.description is not None
    ):
        pytest.fail("created client mismatch", pytrace=False)
    if (
        checks._json("read client", request(api, key, "read client", path), TypeAdapter(Client))
        != client
    ):
        pytest.fail("read client mismatch", pytrace=False)
    rejected(api, key, "duplicate", "/clients", 409, payload.replace(b"ash@", b"ASH@"))
    path += "/documents"
    rejected(api, key, "nul", path, 422, rb'{"title":"Test","content":"bad\u0000text"}')
    rejected(api, key, "oversized", path, 413, b" " * 1048577)
    rejected(api, key, "missing title", path, 422, b'{"content":"Test"}')
    if checks._json(
        "empty inventory", request(api, key, "list", path), TypeAdapter(list[Document])
    ):
        pytest.fail("failed upload was stored", pytrace=False)
    body = b'{"title":"Orchid receipt","content":"Orchid paid EUR 89 on 4 May 2027."}'
    r = request(api, key, "upload", path, 201, body=body)
    doc = checks._json("upload", r, TypeAdapter(Document))
    location = f"/documents/{doc.id}"
    if (
        r.headers.get("location") != location
        or doc.client_id != client.id
        or not doc.created_at.tzinfo
        or doc.content != "Orchid paid EUR 89 on 4 May 2027."
        or not doc.summary.strip()
    ):
        pytest.fail("upload mismatch", pytrace=False)
    stored = checks._json("read", request(api, key, "read", location), TypeAdapter(Document))
    hits = search(api, key, "immediate search", q="Orchid", type="document", limit=1)
    if (
        stored != doc
        or len(hits) != 1
        or hits[0].type != "document"
        or hits[0].document.id != doc.id
        or hits[0].document.summary != doc.summary
    ):
        pytest.fail("read or search mismatch", pytrace=False)
    checks.health(api)


def continuations(api, key):
    owner = bill_owner(api, key)
    for path in (f"/clients/{owner.id}/documents?limit=1", "/search?q=Rossi&limit=1"):
        first = request(api, key, "first page", path)
        token = first.headers.get("X-Next-Cursor")
        if not token:
            pytest.fail("missing continuation", pytrace=False)
        last = request(api, key, "next page", path + "&" + str(httpx.QueryParams(cursor=token)))
        schema = HITS if path.startswith("/search") else TypeAdapter(list[Document])
        a = checks._json("first", first, schema)
        b = checks._json("second", last, schema)
        if len(a) != 1 or len(b) != 1 or a == b:
            pytest.fail("page boundary mismatch", pytrace=False)
        rejected(api, key, "invalid cursor", path + "&cursor=invalid", 422)


def delete_journey(api: httpx.Client, key: SecretStr):
    """Delete only the newly created records on our isolated demo stack."""
    if api.base_url.host != "127.0.0.1":
        pytest.fail("deletion requires loopback", pytrace=False)
    payload = b'{"first_name":"Demo","last_name":"Cleanup","email":"cleanup@example.org"}'
    created = request(api, key, "new owner", "/clients", 201, body=payload)
    owner = checks._json("new owner", created, TypeAdapter(Client))
    owner_path = f"/clients/{owner.id}"
    records = []
    for title in ("Marigold", "Hyacinth"):
        body = f'{{"title":"{title}","content":"{title} receipt"}}'.encode()
        response = request(api, key, "new receipt", owner_path + "/documents", 201, body=body)
        doc = checks._json("new receipt", response, TypeAdapter(Document))
        if doc.client_id != owner.id:
            pytest.fail("unexpected owner", pytrace=False)
        records.append(f"/documents/{doc.id}")
    for path in (records[0], owner_path):
        removed = request(api, key, "delete resource", path, 204, method="DELETE")
        if removed.content:
            pytest.fail("expected empty 204 on deletion", pytrace=False)
        rejected(api, key, "removed resource", path, 404)
        if path == records[0]:
            request(api, key, "sibling preserved", records[1])
    rejected(api, key, "cascade", records[1], 404)
    for title in ("Marigold", "Hyacinth"):
        hits = search(api, key, "deleted receipts", q=title, type="document")
        if any(h.type == "document" and h.document.client_id == owner.id for h in hits):
            pytest.fail("stale search result", pytrace=False)
