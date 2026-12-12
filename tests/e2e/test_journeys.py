"""Opt-in real HTTP checks. Default hosted runs leave the seeded demo unchanged."""

import json
import os

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from tests.e2e import demo
from tests.live import checks
from tests.live.test_smoke import LiveSettings

pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def target():
    if port := os.getenv("DEMO_LOCAL_PORT"):
        key = SecretStr(os.environ["DEMO_LOCAL_KEY"])
        origin = f"http://127.0.0.1:{int(port)}"
    else:
        try:
            settings = LiveSettings()
        except ValidationError:
            settings = None
        if settings is None:
            pytest.fail("Check live settings", pytrace=False)
        origin = settings.url
        demo.verify_origin(origin)
        key = settings.key
    with httpx.Client(base_url=origin, timeout=60, trust_env=False, follow_redirects=False) as api:
        yield api, key


@pytest.mark.parametrize("query", demo.DATA.queries, ids=lambda q: q.id)
def test_golden_search(target, query):
    demo.ranking(*target, query)


@pytest.mark.parametrize(
    ("q", "field", "email"),
    [
        ("  NevisWealth ", "email", "john.doe@neviswealth.com"),
        ("maria garcia", "last_name", "maria.garcia@example.com"),
        ("vineyard", "description", "sofia.rossi@rossiwines.it"),
    ],
)
def test_field_evidence(target, q, field, email):
    hits = demo.search(*target, field, q=q, type="client", limit=1)
    if (
        len(hits) != 1
        or hits[0].type != "client"
        or hits[0].client.email != email
        or field not in hits[0].matched_fields
    ):
        pytest.fail(f"missing {field} match", pytrace=False)


def test_swagger_and_semantic_summary(target):
    checks.swagger(target[0])
    checks.semantic(*target)


@pytest.mark.parametrize("invalid", [False, True])
def test_auth_recovery(target, invalid):
    checks.challenge(target[0], invalid=invalid)
    checks.health(target[0])
    checks.client(*target)


def test_owner_summary_and_existing_email_conflict(target):
    owner = demo.bill_owner(*target)
    # Only try a duplicate after verifying the exact existing fictional owner.
    payload = {"first_name": "John", "last_name": "Doe", "email": owner.email}
    demo.rejected(*target, "duplicate", "/clients", 409, json.dumps(payload).encode())
    checks.client(*target)


@pytest.mark.parametrize(
    ("label", "path", "status", "body"),
    [
        ("missing query", "/search", 422, None),
        ("blank query", "/search?q=%20", 422, None),
        ("long query", "/search?q=" + "z" * 201, 422, None),
        ("zero limit", "/search?q=John&limit=0", 422, None),
        ("high limit", "/search?q=John&limit=101", 422, None),
        ("bad type", "/search?q=John&type=all", 422, None),
        ("unknown client", "/clients/00000000-0000-4000-8000-000000000000", 404, None),
        ("malformed id", "/documents/missing", 404, None),
        ("missing owner", "/clients/invalid/documents", 404, b'{"title":"Test","content":"Test"}'),
        ("blank document", "/clients/invalid/documents", 422, b'{"title":"Test","content":" "}'),
        ("malformed JSON", "/clients", 422, b"{"),
        ("invalid email", "/clients", 422, b'{"first_name":"Test","last_name":"A","email":"bad"}'),
        ("missing names", "/clients", 422, b"{}"),
        ("wrong method", "/search", 405, b"{}"),
    ],
    ids=lambda v: v if isinstance(v, str) and not v.startswith("/") else None,
)
def test_rejected_then_healthy(target, label, path, status, body):
    demo.rejected(*target, label, path, status, body)


def test_symbols_and_normalized_boundaries(target):
    if demo.search(*target, "symbols", q="@@@"):
        pytest.fail("symbols should not match", pytrace=False)
    demo.search(*target, "max length", q="x" * 200, type="client", limit=100)
    hits = demo.search(*target, "mixed", q="Rossi")
    if {h.type for h in hits} != {"client", "document"}:
        pytest.fail("expected both result types", pytrace=False)


if os.getenv("DEMO_LOCAL_PORT"):

    def test_create_and_recover_on_disposable_stack(target):
        demo.create_journey(*target)

    def test_page_boundaries(target):
        demo.continuations(*target)

    def test_delete_document_then_client(target):
        demo.delete_journey(*target)
