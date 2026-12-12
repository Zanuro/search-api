import httpx
import pytest

from search_api.seed import DEFAULT_DATASET, load_dataset, seed


async def owner(api, i):
    row = await api.post(
        "/clients",
        json={"first_name": "Ash", "last_name": "Ledger", "email": f"ash{i}@example.org"},
    )
    return row.json()["id"]


async def test_documents_continue_only_for_same_owner_and_exclude_newer_rows(api):
    path = f"/clients/{await owner(api, 1)}/documents"
    other = f"/clients/{await owner(api, 2)}/documents"
    for i in range(3):
        await api.post(path, json={"title": str(i), "content": "Paper"})
    first = await api.get(path, params={"limit": 2})
    assert [r["title"] for r in first.json()] == ["2", "1"]
    cursor = first.headers["X-Next-Cursor"]
    await api.post(path, json={"title": "New", "content": "Paper"})
    last = await api.get(path, params={"cursor": cursor})
    assert [r["title"] for r in last.json()] == ["0"]
    assert "X-Next-Cursor" not in last.headers
    assert (await api.get(other, params={"cursor": cursor})).status_code == 422


@pytest.mark.parametrize(
    "param", [{"limit": 0}, {"limit": 101}, {"cursor": ""}, {"cursor": "?"}, {"cursor": "a" * 513}]
)
async def test_bad_paging_is_structured(api, param):
    for path in (f"/clients/{await owner(api, 1)}/documents", "/search?q=Ledger"):
        response = await api.get(
            path + ("&" if "?" in path else "?") + str(httpx.QueryParams(param))
        )
        assert response.status_code == 422
        assert response.json()["errors"][0]["field"] == next(iter(param))


async def test_clients_walk_past_old_candidate_limit_and_reject_wrong_query(api):
    ids = [await owner(api, i) for i in range(107)]
    params = {"q": "Ledger", "type": "client", "limit": 100}
    first = await api.get("/search", params=params)
    assert [h["client"]["id"] for h in first.json()] == ids[::-1][:100]
    params["cursor"] = first.headers["X-Next-Cursor"]
    second = await api.get("/search", params=params)
    assert [h["client"]["id"] for h in second.json()] == ids[::-1][100:]
    assert "X-Next-Cursor" not in second.headers
    for changes in ({"type": "document"}, {"q": "Ash"}):
        assert (await api.get("/search", params=params | changes)).status_code == 422


@pytest.mark.parametrize("filters", [{}, {"type": "document"}])
async def test_ranked_window_is_stable_across_page_sizes_and_rejects_stale_pages(api, filters):
    path = f"/clients/{await owner(api, 1)}/documents"
    for i in range(4):
        await api.post(path, json={"title": str(i), "content": "Ledger details"})
    params = {"q": "Ledger", **filters}
    all_hits = (await api.get("/search", params=params)).json()
    first = await api.get("/search", params=params | {"limit": 1})
    params["cursor"] = first.headers["X-Next-Cursor"]
    last = await api.get("/search", params=params)
    assert first.json() + last.json() == all_hits
    assert "X-Next-Cursor" not in last.headers
    assert int(last.headers["X-Search-Window"]) >= 100
    await api.post(path, json={"title": "Ledger", "content": "Ledger"})
    assert (await api.get("/search", params=params)).status_code == 422


async def test_inventory_stops_before_byte_budget_and_resumes(api):
    path = f"/clients/{await owner(api, 1)}/documents"
    for i in range(10):
        row = await api.post(path, json={"title": str(i), "content": "😀" * 100000})
        assert row.status_code == 201
    page = await api.get(path)
    assert len(page.content) <= 3_000_000
    tail = await api.get(path, params={"cursor": page.headers["X-Next-Cursor"]})
    assert len(page.json() + tail.json()) == 10


async def test_seed_retry_checks_second_page(api):
    data = load_dataset(DEFAULT_DATASET)
    report = await seed(api, data)
    path = f"/clients/{report.clients[0].id}/documents"
    for i in range(21):
        await api.post(path, json={"title": str(i), "content": str(i)})
    assert len((await api.get(path)).json()) == 20
    assert (await seed(api, data)).created_documents == 0


async def test_openapi_continuations(api):
    spec = (await api.get("/openapi.json")).json()
    for path in ("/clients/{client_id}/documents", "/search"):
        op = spec["paths"][path]["get"]
        assert {"limit", "cursor"} <= {p["name"] for p in op["parameters"]}
        assert "X-Next-Cursor" in op["responses"]["200"]["headers"]
