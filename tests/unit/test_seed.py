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
    assert all(item.id is None for item in second.clients)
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


async def test_rerun_report_says_existing_clients_were_skipped(api):
    dataset = load_dataset(GOLDEN)
    await seed(api, dataset)

    text = (await seed(api, dataset)).render()

    assert "john_doe → already exists, skipped with its documents" in text
    assert "0 clients and 0 documents created; 8 existing clients skipped" in text


async def test_unreachable_api_is_a_seed_error():
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    async with _fake_api(refuse) as api:
        with pytest.raises(SeedError, match=r"cannot reach the API at http://test"):
            await seed(api, load_dataset(GOLDEN))


async def test_api_error_status_is_a_seed_error_naming_the_fixture():
    def unavailable(_: httpx.Request) -> httpx.Response:
        body = {"type": "about:blank", "title": "Service unavailable", "status": 503, "detail": "x"}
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
