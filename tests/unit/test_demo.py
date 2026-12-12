"""Contract checks for the hosted journey runner, including corrupted responses."""

import httpx
import pytest
from pydantic import SecretStr

from tests.e2e import demo


@pytest.mark.parametrize("status", [200, 307, 500, 422])
def test_failure_case_rejects_misleading_status_or_leaky_body(status):
    def respond(request):
        assert request.url.host == "test"
        assert request.headers.get("X-API-Key") == "example"
        return httpx.Response(
            status, headers={"Location": "https://other.invalid"}, json={"detail": "private"}
        )

    with (
        httpx.Client(
            base_url="https://test", transport=httpx.MockTransport(respond), follow_redirects=True
        ) as api,
        pytest.raises(pytest.fail.Exception) as err,
    ):
        demo.rejected(api, SecretStr("example"), "blank", "/search?q=", 422)
    assert "private" not in str(err.value)
    assert "blank" in str(err.value)


def test_checks_health_after_every_expected_failure():
    paths = []

    def respond(request):
        paths.append(request.url.path)
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "ok", "database": "ok"})
        return httpx.Response(
            404,
            headers={"content-type": "application/problem+json"},
            json={
                "type": "about:blank",
                "status": 404,
                "title": "Client not found",
                "detail": "No client exists with this id.",
            },
        )

    with httpx.Client(base_url="https://test", transport=httpx.MockTransport(respond)) as api:
        demo.rejected(api, SecretStr("example"), "missing", "/clients/missing", 404)
    assert paths == ["/clients/missing", "/health"]


def test_empty_search_cannot_pass_a_positive_assignment_case():
    with (
        httpx.Client(
            base_url="https://test",
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=[])),
        ) as api,
        pytest.raises(pytest.fail.Exception, match="brief-client"),
    ):
        demo.ranking(api, SecretStr("example"), demo.DATA.queries[0])


def test_live_demo_rejects_other_projects_before_any_request():
    with pytest.raises(pytest.fail.Exception):
        demo.verify_origin("https://other.vercel.app")


def test_local_creation_flow_rejects_non_loopback_before_writes():
    def unexpected(request):
        pytest.fail("unexpected write")

    with (
        httpx.Client(
            base_url="https://zanuro-search-api.vercel.app",
            transport=httpx.MockTransport(unexpected),
        ) as api,
        pytest.raises(pytest.fail.Exception, match="loopback"),
    ):
        demo.create_journey(api, SecretStr("example"))


def test_disposable_walkthrough_has_independent_command():
    import subprocess

    result = subprocess.run(["make", "-n", "test-e2e-local"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "scripts/demo-local.sh" in result.stdout


def test_inventory_checks_later_pages_for_older_bills():
    from tests.contracts.client_repository import make_client
    from tests.contracts.document_repository import make_document

    client = make_client()
    expected = make_document(client.id)

    def respond(request):
        if request.url.params.get("cursor") == "next":
            return httpx.Response(200, json=[expected.model_dump(mode="json")])
        return httpx.Response(
            200,
            json=[make_document(client.id).model_dump(mode="json")],
            headers={"X-Next-Cursor": "next"},
        )

    with httpx.Client(base_url="https://test", transport=httpx.MockTransport(respond)) as api:
        demo.verify_inventory(api, SecretStr("example"), expected)


def test_delete_journey_must_only_run_on_disposable_loopback():
    def unexpected(request):
        pytest.fail("unexpected write")

    with (
        httpx.Client(
            base_url="https://zanuro-search-api.vercel.app",
            transport=httpx.MockTransport(unexpected),
        ) as api,
        pytest.raises(pytest.fail.Exception, match="loopback"),
    ):
        demo.delete_journey(api, SecretStr("example"))
