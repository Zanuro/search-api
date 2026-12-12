"""`make seed` loads the golden dataset through the public API (PRD 001 story 15, TASK-004).

The seeder talks to the real app (in-memory adapters) over httpx's ASGI transport; failures of
the API itself are faked with `httpx.MockTransport`.
"""

import json
from collections import Counter
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr

from search_api.config import Settings
from search_api.factory import build_app
from search_api.seed import SeedError, api_headers, load_dataset, main, seed

GOLDEN = Path(__file__).parents[2] / "evals" / "datasets" / "search_golden.json"


@pytest.fixture
async def api() -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=build_app(Settings(use_fakes=True)))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


def _fake_api(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://test")


def _write(tmp_path: Path, data: object) -> Path:
    path = tmp_path / "dataset.json"
    path.write_text(json.dumps(data))
    return path


async def test_seed_creates_every_golden_client_and_document(api):
    dataset = load_dataset(GOLDEN)

    report = await seed(api, dataset)

    assert report.created_clients == 8
    assert report.created_documents == 18
    expected = Counter(document.client for document in dataset.documents)
    for item in report.clients:
        listed = (await api.get(f"/clients/{item.id}/documents")).json()
        assert len(listed) == expected[item.key], item.key


async def test_seed_twice_creates_no_duplicates(api):
    dataset = load_dataset(GOLDEN)
    first = await seed(api, dataset)

    second = await seed(api, dataset)

    assert (second.created_clients, second.created_documents) == (0, 0)
    assert [item.key for item in second.clients] == [c.key for c in dataset.clients]
    assert [item.id for item in second.clients] == [item.id for item in first.clients]
    assert [item.id for item in second.documents] == [item.id for item in first.documents]
    for item in first.clients:
        listed = (await api.get(f"/clients/{item.id}/documents")).json()
        assert len({document["title"] for document in listed}) == len(listed)


async def test_report_maps_each_fixture_key_to_its_id(api):
    report = await seed(api, load_dataset(GOLDEN))

    text = report.render()

    john = next(item for item in report.clients if item.key == "john_doe")
    bill = next(item for item in report.documents if item.key == "jd_utility")
    assert f"john_doe → {john.id}" in text
    assert f"jd_utility → {bill.id}" in text
    assert "8 clients and 18 documents created" in text


async def test_rerun_report_distinguishes_existing_and_created_fixtures(api):
    dataset = load_dataset(GOLDEN)
    first = await seed(api, dataset)

    text = (await seed(api, dataset)).render()

    assert f"john_doe → {first.clients[0].id} (already present)" in text
    assert f"jd_utility → {first.documents[0].id} (already present)" in text
    assert "0 clients and 0 documents created" in text
    assert "8 clients and 18 documents already present" in text


async def test_unreachable_api_is_a_seed_error():
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("private connection details", request=request)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(refuse), base_url="http://user:secret@test"
    ) as api:
        with pytest.raises(SeedError, match=r"client john_doe: cannot reach the API") as error:
            await seed(api, load_dataset(GOLDEN))
        assert "private" not in str(error.value)
        assert "secret" not in str(error.value)


async def test_api_error_status_is_a_seed_error_naming_the_fixture():
    def unavailable(_: httpx.Request) -> httpx.Response:
        body = {"type": "about:blank", "title": "private problem", "status": 503, "detail": "x"}
        return httpx.Response(503, json=body)

    async with _fake_api(unavailable) as api:
        with pytest.raises(SeedError, match=r"client john_doe: 503 Service unavailable"):
            await seed(api, load_dataset(GOLDEN))


async def test_created_response_without_an_id_is_a_seed_error():
    def malformed(_: httpx.Request) -> httpx.Response:
        return httpx.Response(201, json={"ok": True})

    async with _fake_api(malformed) as api:
        with pytest.raises(SeedError, match=r"client john_doe: unexpected response body"):
            await seed(api, load_dataset(GOLDEN))


def test_missing_dataset_is_a_seed_error(tmp_path):
    with pytest.raises(SeedError, match=r"dataset not found"):
        load_dataset(tmp_path / "nope.json")


def test_dataset_that_is_not_json_is_a_seed_error(tmp_path):
    path = tmp_path / "dataset.json"
    path.write_text("{not json")

    with pytest.raises(SeedError, match=r"invalid dataset"):
        load_dataset(path)


def test_document_for_an_unknown_client_key_is_a_seed_error(tmp_path):
    path = _write(
        tmp_path,
        {
            "clients": [{"key": "a", "first_name": "A", "last_name": "B", "email": "a@b.co"}],
            "documents": [{"key": "d", "client": "ghost", "title": "T", "content": "C"}],
        },
    )

    with pytest.raises(SeedError, match=r"document d refers to unknown client ghost"):
        load_dataset(path)


def test_main_reports_a_seed_error_on_stderr_and_exits_1(tmp_path, capsys):
    code = main(["--dataset", str(tmp_path / "nope.json")])

    assert code == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("seed failed: dataset not found")
    assert "Traceback" not in captured.err


def test_unreadable_dataset_is_a_seed_error(tmp_path):
    with pytest.raises(SeedError, match=r"cannot read dataset"):
        load_dataset(tmp_path)  # a directory


@pytest.mark.parametrize(
    "target", ["http://localhost:8000", "http://api:8000", "http://127.0.0.1:8123"]
)
def test_seed_sends_one_key_to_the_local_api(target):
    keys = (SecretStr("example-one"), SecretStr("example-two"))
    assert api_headers(keys, target) == {"X-API-Key": "example-one"}


def test_seed_never_forwards_server_keys_to_a_remote_target():
    assert api_headers((SecretStr("example"),), "https://localhost.example.com") == {}


def test_seed_rejects_an_invalid_target_without_printing_credentials(monkeypatch, capsys):
    monkeypatch.setenv("SEARCH_API_API_KEYS", "example-one")
    code = main(["--api-url", "http://localhost:bad-port"])
    assert code == 1
    assert capsys.readouterr().err == "seed failed: invalid --api-url\n"


async def test_in_process_seed_loads_protected_app_without_an_http_server():
    from search_api.seed import seed_in_process

    report = await seed_in_process(
        Settings(use_fakes=True, api_keys=(SecretStr("example"),)), load_dataset(GOLDEN)
    )
    assert (report.created_clients, report.created_documents) == (8, 18)


def test_seed_cli_can_use_in_process_app(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SEARCH_API_USE_FAKES", "true")
    assert main(["--in-process", str(tmp_path)]) == 0
    assert "8 clients and 18 documents created" in capsys.readouterr().out


async def test_resume_from_only_john_creates_all_three_documents_and_finds_bill(api):
    dataset = load_dataset(GOLDEN)
    john = (await api.post("/clients", json=dataset.clients[0].model_dump())).json()

    report = await seed(api, dataset)

    assert (report.created_clients, report.created_documents) == (7, 18)
    documents = (await api.get(f"/clients/{john['id']}/documents")).json()
    assert len(documents) == 3
    bill = next(item for item in report.documents if item.key == "jd_utility")
    hits = (await api.get("/search", params={"q": "address proof", "limit": 3})).json()
    assert str(bill.id) in [hit["document"]["id"] for hit in hits if hit["type"] == "document"]


@pytest.mark.parametrize(
    "change",
    [
        {"first_name": "Other"},
        {"last_name": "Other"},
        {"description": None},
        {"social_links": ["https://other.example/"]},
        {"email": "JOHN.DOE@neviswealth.com"},
    ],
)
async def test_shared_email_never_authorizes_attaching_documents(api, change):
    dataset = load_dataset(GOLDEN)
    payload = dataset.clients[0].model_dump() | change
    owner = (await api.post("/clients", json=payload)).json()

    with pytest.raises(SeedError, match=r"client john_doe.*inspect") as error:
        await seed(api, dataset)

    assert payload["email"] not in str(error.value)
    assert (await api.get(f"/clients/{owner['id']}/documents")).json() == []


@pytest.mark.parametrize(
    "problem", ["timeout", "status", "malformed", "ambiguous", "missing", "id", "field"]
)
async def test_lookup_must_return_one_valid_exact_client_before_any_document_request(api, problem):
    dataset = load_dataset(GOLDEN)
    fixture = dataset.clients[0]
    await api.post("/clients", json=fixture.model_dump())
    hits = (await api.get("/search", params={"q": fixture.email, "type": "client"})).json()

    def handler(request: httpx.Request):
        if request.url.path == "/clients":
            return httpx.Response(409)
        assert request.url.path == "/search" and request.url.params["type"] == "client"
        assert request.url.params["q"] == fixture.email
        if problem == "timeout":
            raise httpx.ReadTimeout("private-data")
        if problem == "status":
            return httpx.Response(503, json={"title": "private-data"})
        if problem == "malformed":
            return httpx.Response(200, text="private-data")
        if problem == "id":
            hits[0]["client"]["id"] = "private-data"
        if problem == "field":
            hits[0]["client"].pop("description")
        if problem == "missing":
            return httpx.Response(200, json=[])
        return httpx.Response(200, json=hits * (2 if problem == "ambiguous" else 1))

    async with _fake_api(handler) as lookup:
        with pytest.raises(SeedError, match="client john_doe") as error:
            await seed(lookup, dataset)
        assert "private-data" not in str(error.value)


async def test_resume_keeps_existing_documents_and_ignores_unrelated_records(api):
    dataset = load_dataset(GOLDEN)
    john = (await api.post("/clients", json=dataset.clients[0].model_dump())).json()
    path = f"/clients/{john['id']}/documents"
    bill = (await api.post(path, json=dataset.documents[0].model_dump())).json()
    extra = (await api.post(path, json={"title": "Notes", "content": "Keep me"})).json()

    report = await seed(api, dataset)
    again = await seed(api, dataset)

    assert (report.created_clients, report.created_documents) == (7, 17)
    assert "1 client and 1 document already present" in report.render()
    assert (again.created_clients, again.created_documents) == (0, 0)
    stored = (await api.get(path)).json()
    assert len(stored) == 4 and bill in stored and extra in stored


@pytest.mark.parametrize("problem", ["edited", "duplicate", "renamed"])
async def test_late_conflict_stops_before_writing_any_missing_document(api, problem):
    dataset = load_dataset(GOLDEN)
    john = (await api.post("/clients", json=dataset.clients[0].model_dump())).json()
    path = f"/clients/{john['id']}/documents"
    payload = dataset.documents[2].model_dump()
    if problem == "edited":
        payload["content"] = "private revision"
    elif problem == "renamed":
        payload["title"] = "private revision"
    else:
        await api.post(path, json=payload)
    await api.post(path, json=payload)
    before = (await api.get(path)).json()

    with pytest.raises(SeedError, match=r"document jd_kyc.*inspect") as error:
        await seed(api, dataset)

    assert "private revision" not in str(error.value)
    assert (await api.get(path)).json() == before


@pytest.mark.parametrize(
    ("field", "label"),
    [
        ("first_name", "client john_doe"),
        ("client_id", "document jd_utility"),
        ("title", "document jd_utility"),
        ("content", "document jd_utility"),
    ],
)
async def test_created_data_must_match_owner_and_fixture(api, field, label):
    async def handler(request: httpx.Request):
        response = await api.send(request)
        if response.status_code == 201 and field in response.json():
            row = response.json()
            row[field] = "00000000-0000-0000-0000-000000000001"
            return httpx.Response(201, json=row)
        return response

    async with _fake_api(handler) as target:
        with pytest.raises(SeedError, match=label):
            await seed(target, load_dataset(GOLDEN))


@pytest.mark.parametrize(
    "problem", ["missing", "id", "client_id", "duplicate", "malformed", "timeout"]
)
async def test_success_requires_reading_back_each_owned_document_by_id(api, problem):
    async def handler(request: httpx.Request):
        response = await api.send(request)
        if request.method != "GET" or not request.url.path.endswith("/documents"):
            return response
        rows = response.json()
        if problem == "missing":
            rows.clear()
        elif problem == "duplicate":
            rows.append(rows[0])
        elif problem == "timeout":
            raise httpx.ReadTimeout("private-data")
        elif problem == "malformed":
            return httpx.Response(200, json={"private": "private-data"})
        else:
            rows[0][problem] = "00000000-0000-0000-0000-000000000001"
        return httpx.Response(200, json=rows)

    async with _fake_api(handler) as target:
        with pytest.raises(SeedError, match=r"john_doe|jd_") as error:
            await seed(target, load_dataset(GOLDEN))
        assert "private-data" not in str(error.value)


@pytest.mark.parametrize("source", ["lookup", "create"])
async def test_valid_but_wrong_owner_id_cannot_redirect_documents(api, source):
    dataset = load_dataset(GOLDEN)
    other = (await api.post("/clients", json=dataset.clients[1].model_dump())).json()
    if source == "lookup":
        await api.post("/clients", json=dataset.clients[0].model_dump())

    async def handler(request: httpx.Request):
        response = await api.send(request)
        if request.url.path == "/search":
            hits = response.json()
            hits[0]["client"]["id"] = other["id"]
            return httpx.Response(200, json=hits)
        if request.url.path == "/clients" and response.status_code == 201:
            return httpx.Response(201, json=response.json() | {"id": other["id"]})
        return response

    async with _fake_api(handler) as target:
        with pytest.raises(SeedError, match="client john_doe"):
            await seed(target, dataset)
    assert (await api.get(f"/clients/{other['id']}/documents")).json() == []


@pytest.mark.parametrize(
    ("section", "field"),
    [
        ("clients", "key"),
        ("clients", "email"),
        ("documents", "key"),
        ("documents", "title"),
        ("documents", "content"),
    ],
)
def test_ambiguous_dataset_rejected_before_writes(tmp_path, section, field):
    data = load_dataset(GOLDEN).model_dump()
    data[section][1][field] = data[section][0][field]
    with pytest.raises(SeedError, match=r"duplicate.*(john_doe|maria_garcia|jd_)"):
        load_dataset(_write(tmp_path, data))


def test_fixture_labels_cannot_print_personal_data_or_forge_log_lines(tmp_path, capsys):
    data = load_dataset(GOLDEN).model_dump()
    data["clients"][0]["key"] = "private@example.org\nforged"
    data["documents"][0]["client"] = "private@example.org"
    assert main(["--dataset", str(_write(tmp_path, data))]) == 1
    error = capsys.readouterr().err
    assert "invalid dataset" in error
    assert "private@example.org" not in error


@pytest.mark.parametrize("source", ["lookup", "create", "get"])
async def test_absent_optional_owner_field_is_not_evidence_of_an_empty_value(api, source):
    dataset = load_dataset(GOLDEN)
    fixture = dataset.clients[0]
    fixture.social_links = []
    if source == "lookup":
        await api.post("/clients", json=fixture.model_dump())

    async def handler(request: httpx.Request):
        response = await api.send(request)
        if request.url.path == "/search":
            hits = response.json()
            hits[0]["client"].pop("social_links")
            return httpx.Response(200, json=hits)
        if response.status_code == (201 if source == "create" else 200):
            row = response.json()
            if "social_links" in row:
                row.pop("social_links")
                return httpx.Response(response.status_code, json=row)
        return response

    async with _fake_api(handler) as target:
        with pytest.raises(SeedError, match="client john_doe"):
            await seed(target, dataset)


async def test_conflict_during_document_creation_never_counts_as_success(api):
    async def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path.endswith("/documents"):
            return httpx.Response(409, json={"title": "private-data"})
        return await api.send(request)

    async with _fake_api(handler) as target:
        with pytest.raises(SeedError, match="document jd_utility") as error:
            await seed(target, load_dataset(GOLDEN))
        assert "private-data" not in str(error.value)


@pytest.mark.parametrize("redirect", ["create", "lookup"])
async def test_seeding_never_follows_a_redirect_with_credentials(redirect):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "test", "credentials forwarded to another host"
        if redirect == "lookup" and request.url.path == "/clients":
            return httpx.Response(409)
        return httpx.Response(307, headers={"Location": "https://other.invalid/private"})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://test",
        headers={"X-API-Key": "example"},
        follow_redirects=True,
    ) as api:
        with pytest.raises(SeedError, match="client john_doe: 307"):
            await seed(api, load_dataset(GOLDEN))


async def test_repeated_inventory_page_aborts_before_any_repair(api):
    dataset = load_dataset(GOLDEN)
    await seed(api, dataset)
    reads = 0

    async def handler(request):
        nonlocal reads
        if request.url.path.endswith("/documents"):
            assert request.method == "GET"
            reads += 1
            assert reads <= 2
            response = await api.get(request.url.path)
            response.headers["X-Next-Cursor"] = "repeat"
            return response
        return await api.send(request)

    async with _fake_api(handler) as target:
        with pytest.raises(SeedError, match="client john_doe"):
            await seed(target, dataset)
    assert reads == 2
