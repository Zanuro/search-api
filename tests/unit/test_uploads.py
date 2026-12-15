import io
import zipfile

import pytest


@pytest.fixture
async def path(api):
    client = await api.post(
        "/clients", json={"first_name": "Test", "last_name": "User", "email": "test@example.org"}
    )
    return f"/clients/{client.json()['id']}/documents/upload"


def docx(text="A utility bill"):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr(
            "word/document.xml",
            f'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>',
        )
    return output.getvalue()


@pytest.mark.parametrize(("name", "body"), [("bill.txt", b"A utility bill"), ("bill.DOCX", docx())])
async def test_file_creates_searchable_document(api, path, name, body):
    response = await api.post(path, files={"file": (name, body)})
    assert response.status_code == 201
    assert response.json()["content"] == "A utility bill"
    assert response.json()["title"] == "bill"
    assert (await api.get(response.headers["location"])).json() == response.json()
    hits = (await api.get("/search", params={"q": "address proof"})).json()
    assert hits[0]["document"]["id"] == response.json()["id"]


@pytest.mark.parametrize(
    ("name", "body", "code"),
    [
        ("bill.exe", b"data", 415),
        ("a.txt", b" ", 422),
        ("bad.txt", b"a\0b", 422),
        ("bad.txt", b"\xff", 422),
        ("a.pdf", b"fake", 422),
        ("broken.docx", b"bad zip", 422),
        ("bill.txt", b"x" * 400001, 413),
        ("bill.pdf", b"x" * (4194304 + 1), 413),
        ("huge.txt", b"x" * 4500000, 413),
    ],
)
async def test_invalid_upload_is_not_saved(api, path, name, body, code):
    response = await api.post(path, files={"file": (name, body)})
    assert response.status_code == code
    assert response.headers["content-type"] == "application/problem+json"
    assert (await api.get(path.removesuffix("/upload"))).json() == []


async def test_long_file_accepted_and_indexed_in_batches(api, path):
    body = b"utility bill " * 9000
    response = await api.post(
        path, files={"file": ("long.txt", body)}, data={"title": "Monthly bills"}
    )
    assert response.status_code == 202
    job = response.json()
    assert job["status"] == "pending" and job["total"] > 32
    status = response.headers["location"]
    assert status == f"/documents/{job['id']}/status"
    ready = (await api.get(status)).json()
    assert ready["status"] == "ready"
    url = f"/documents/{job['id']}"
    stored = (await api.get(url)).json()
    assert stored["title"] == "Monthly bills" and stored["content"] == body.decode()
    assert (await api.delete(url)).status_code == 204
    assert (await api.get(status)).status_code == 404


async def test_wrong_owner_and_out_of_order_parts_rejected(api, path):
    invalid = await api.post("/clients/bad/documents/upload", files={"file": ("a.txt", b"test")})
    assert invalid.status_code == 404
    response = await api.post(path, files={"file": ("a.txt", b"end")}, data={"part": 2, "parts": 2})
    assert response.status_code == 409


async def test_large_binary_is_split_then_discarded(api, path):
    file = io.BytesIO(docx())
    with zipfile.ZipFile(file, "a") as archive:
        archive.writestr("word/media/image.png", b"x" * 4194304)
    raw = file.getvalue()
    first = await api.post(
        path, files={"file": ("bill.docx", raw[:4194304])}, data={"part": 1, "parts": 2}
    )
    assert first.status_code == 202
    assert first.json()["status"] == "receiving"
    rest = {"part": 2, "parts": 2, "upload_id": first.json()["id"]}
    last = await api.post(path, files={"file": ("bill.docx", raw[4194304:])}, data=rest)
    assert last.status_code == 202
    assert (await api.get(last.headers["location"])).json()["status"] == "ready"
    assert (
        await api.post(path, files={"file": ("bill.docx", raw[4194304:])}, data=rest)
    ).status_code == 409


async def test_maintenance_requires_its_own_secret():
    import httpx
    from pydantic import SecretStr

    from search_api.config import Settings
    from search_api.factory import build_app

    app = build_app(
        Settings(use_fakes=True, api_keys=(SecretStr("review"),), cron_secret=SecretStr("private"))
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as api:
        path = "/internal/imports"
        for headers in ({}, {"X-API-Key": "review"}, {"Authorization": "Bearer wrong"}):
            assert (await api.get(path, headers=headers)).status_code == 401
        assert (await api.get(path, headers={"Authorization": "Bearer private"})).status_code == 204


def pdf(pages):
    stream = b"BT /F1 14 Tf 50 700 Td (Electricity bill for 12 Main Street.) Tj ET"
    objects = [
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Count %d/Kids[" % pages
        + b" ".join(b"%d 0 R" % (n + 5) for n in range(pages))
        + b"]>>",
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
        b"<</Length %d>>\nstream\n" % len(stream) + stream + b"\nendstream",
    ] + [
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 640 800]"
        b"/Resources<</Font<</F1 3 0 R>>>>/Contents 4 0 R>>"
    ] * pages
    data = b"%PDF-1.4\n"
    offsets = []
    for n, item in enumerate(objects, 1):
        offsets.append(len(data))
        data += b"%d 0 obj\n" % n + item + b"\nendobj\n"
    return (
        data
        + b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
        + b"".join(b"%010d 00000 n \n" % i for i in offsets)
        + b"trailer\n<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n"
        % (len(objects) + 1, len(data))
    )


@pytest.mark.parametrize(("pages", "status"), [(1, 201), (21, 202), (251, 413)])
async def test_real_pdf_text_and_page_limits(api, path, pages, status):
    response = await api.post(path, files={"file": ("test.pdf", pdf(pages))})
    assert response.status_code == status
    if status == 201:
        assert "12 Main Street" in response.json()["content"]
    if status == 202:
        state = (await api.get(response.headers["location"])).json()
        assert state["completed"] == state["total"] == response.json()["total"]


async def test_large_import_samples_the_end_of_the_document():
    from search_api.uploads.jobs import summary_input

    result = await summary_input("Monthly statement. " * 20000 + "Final amount due is EUR 874.")
    assert "EUR 874" in result and len(result) <= 12000


@pytest.mark.parametrize("failures", [1, 3])
async def test_transient_model_failure_retries_without_publishing_partial_documents(failures):
    from uuid import uuid4

    from search_api.clients.in_memory import InMemoryClientRepository
    from search_api.clients.service import ClientService
    from search_api.domain.clients import ClientCreate
    from search_api.domain.errors import EmbeddingUnavailable
    from search_api.embeddings.fake import FakeEmbedder
    from search_api.summaries.extractive import ExtractiveSummarizer
    from search_api.uploads.jobs import Job, Worker

    clients = InMemoryClientRepository()
    client = await ClientService(clients).create(
        ClientCreate(first_name="Sam", last_name="Reed", email="sam@example.org")
    )
    store = clients.documents.uploads
    job = Job.new(client.id, "Letter", "Payment notice")
    await store.enqueue(job)
    calls = []

    class Transient(FakeEmbedder):
        async def passages(self, texts):
            calls.append(texts)
            if len(calls) <= failures:
                raise EmbeddingUnavailable
            return await super().passages(texts)

    worker = Worker(store, Transient(), ExtractiveSummarizer())
    await worker.run(job.id)
    assert len(calls) == min(failures + 1, 3)
    if failures == 3:
        state = await store.status(job.id)
        assert state and state.status == "failed"
        assert await clients.documents.get(job.id) is None
        assert await clients.documents.delete(job.id)
    else:
        document = await clients.documents.get(job.id)
        assert document and document.content == "Payment notice"
    assert await store.status(job.id) is None
    assert await store.status(uuid4()) is None


@pytest.mark.parametrize("pages", [1, 21])
async def test_pdf_search_cites_extracted_text_only(api, path, pages):
    saved = await api.post(path, files={"file": ("evergreen.pdf", pdf(pages))})
    if pages == 21:
        await api.get(saved.headers["location"])
    doc = (await api.get("/documents/" + saved.json()["id"])).json()
    assert "pdf_page_starts" not in doc
    [hit] = (await api.get("/search", params={"q": "Main Street", "mode": "keyword"})).json()
    source = hit["source"]
    assert source["page"] == 1
    assert source["excerpt"] == doc["content"][source["start"] : source["end"]]
    assert "12 Main Street" in source["excerpt"] and "\n" not in source["excerpt"]
    [title] = (await api.get("/search?q=evergreen&mode=keyword")).json()
    assert "source" not in title


async def test_json_cannot_invent_pdf_citations(api, path):
    await api.post(
        path.removesuffix("/upload"),
        json={"title": "Letter", "content": "Banknote", "pdf_page_starts": [0]},
    )
    [hit] = (await api.get("/search?q=banknote&mode=keyword")).json()
    assert "source" not in hit
