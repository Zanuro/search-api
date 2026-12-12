"""Public contract for removing documents and clients."""

CUSTOMER = {"first_name": "Ash", "last_name": "Smith", "email": "ash@example.org"}


async def test_delete_document_keeps_owner_and_sibling_and_removes_search_hit(api):
    owner = (await api.post("/clients", json=CUSTOMER)).headers["location"]
    path = owner + "/documents"
    bill = await api.post(path, json={"title": "Orchid", "content": "Orchid receipt"})
    sibling = await api.post(path, json={"title": "Passport", "content": "Travel ID"})
    assert (await api.get("/search?q=Orchid&type=document")).json()
    response = await api.delete(bill.headers["location"])
    assert response.status_code == 204
    assert response.content == b""
    assert (await api.get(bill.headers["location"])).status_code == 404
    assert (await api.get(path)).json() == [sibling.json()]
    assert (await api.get("/search?q=Orchid&type=document")).json() == []
    assert (await api.get(owner)).status_code == 200


async def test_delete_client_removes_owned_documents_and_releases_email(api):
    owner = (await api.post("/clients", json=CUSTOMER)).headers["location"]
    other = (await api.post("/clients", json={**CUSTOMER, "email": "other@example.org"})).headers[
        "location"
    ]
    docs = []
    for title in ("Orchid", "Iris"):
        r = await api.post(owner + "/documents", json={"title": title, "content": "Wildflowers"})
        docs.append(r.headers["location"])
    kept = await api.post(other + "/documents", json={"title": "Passport", "content": "Travel ID"})
    r = await api.delete(owner)
    assert r.status_code == 204 and r.content == b""
    for path in [owner, owner + "/documents", *docs]:
        assert (await api.get(path)).status_code == 404
    assert (await api.get("/search?q=Wildflowers&type=document")).json() == []
    assert (await api.get(other + "/documents")).json() == [kept.json()]
    assert (await api.post("/clients", json=CUSTOMER)).status_code == 201


async def test_malformed_and_repeated_deletes_are_safe_and_consistent(api):
    owner = (await api.post("/clients", json=CUSTOMER)).headers["location"]
    receipt = await api.post(owner + "/documents", json={"title": "Bill", "content": "Receipt"})
    for path in (receipt.headers["location"], owner):
        expected = await api.get(path.rsplit("/", 1)[0] + "/unknown")
        for bad in (path + "-", path + "x"):
            r = await api.delete(bad)
            assert r.status_code == 404 and r.json() == expected.json()
        assert (await api.delete(path)).status_code == 204
        again = await api.delete(path)
        assert again.status_code == 404 and again.json() == expected.json()
        assert again.headers["content-type"] == "application/problem+json"
