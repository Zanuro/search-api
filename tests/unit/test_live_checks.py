"""Exercise the hosted checks without a deployment or credentials."""

import shlex
import subprocess
import sys
from collections.abc import Callable

import httpx
import pytest
from pydantic import SecretStr

from tests.live import checks

KEY = SecretStr("example")


def fake_api(respond: Callable[[httpx.Request], httpx.Response]) -> httpx.Client:
    # Deliberately unsafe defaults: each check must enforce its own transport policy.
    return httpx.Client(
        base_url="https://test",
        transport=httpx.MockTransport(respond),
        follow_redirects=True,
        timeout=None,
    )


def test_semantic_target_missing_fails_with_a_safe_scenario_name():
    def respond(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/search"
        assert dict(request.url.params) == {"q": "employee shares vesting"}
        assert request.headers["X-API-Key"] == "example"
        return httpx.Response(200, json=[])

    with (
        fake_api(respond) as api,
        pytest.raises(pytest.fail.Exception, match=r"semantic first.*top three"),
    ):
        checks.semantic(api, KEY)


def grant(summary: str = "synthetic text") -> dict[str, str]:
    return {
        "id": "33333333-3333-4333-8333-000000000001",
        "client_id": "33333333-3333-4333-8333-000000000002",
        "title": "RSU grant letter",
        "summary": summary,
        "content": "Restricted stock unit grant of 2,000 shares",
    }


def hit(document: dict[str, str]) -> dict[str, object]:
    return {
        "type": "document",
        "score": 0.4,
        "matched_terms": [],
        "document": {**document, "content_preview": document["content"]},
    }


@pytest.mark.parametrize("stored", ["private document", "private result "])
def test_summary_mismatch_fails_without_exposing_either_value(stored):
    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/search":
            return httpx.Response(200, json=[hit(grant("private result"))])
        assert request.method == "GET"
        assert request.headers["X-API-Key"] == "example"
        assert request.url.path == f"/documents/{grant()['id']}"
        return httpx.Response(200, json=grant(stored))

    with (
        fake_api(respond) as api,
        pytest.raises(pytest.fail.Exception, match=r"semantic.*summary mismatch") as exc,
    ):
        checks.semantic(api, KEY)
    assert "private" not in str(exc.value)
    assert not exc.value.pytrace


def test_times_the_same_search_twice_then_reads_the_grant_found_in_third_place():
    paths = []
    other = hit({**grant(), "title": "Another document"})

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        paths.append(request.url.path)
        if request.url.path == "/search":
            assert request.url.params["q"] == "employee shares vesting"
            return httpx.Response(200, json=[other, other, hit(grant())])
        return httpx.Response(200, json=grant())

    with fake_api(respond) as api:
        first, repeat = checks.semantic(api, KEY)
    assert first >= 0 and repeat >= 0
    assert paths == ["/search", "/search", f"/documents/{grant()['id']}"]


def test_key_is_never_forwarded_on_redirect_even_if_client_would_follow_it():
    requests = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(307, headers={"Location": "https://other.invalid/private"})

    with (
        fake_api(respond) as api,
        pytest.raises(pytest.fail.Exception, match=r"semantic first.*HTTP 307"),
    ):
        checks.semantic(api, KEY)
    assert len(requests) == 1


def test_timeout_on_repeat_reports_only_the_scenario():
    responses = iter([httpx.Response(200, json=[hit(grant())])])

    def respond(request: httpx.Request) -> httpx.Response:
        if result := next(responses, None):
            return result
        raise httpx.ReadTimeout(f"private transport detail {request.url}")

    with (
        fake_api(respond) as api,
        pytest.raises(pytest.fail.Exception, match=r"semantic repeat.*timeout") as exc,
    ):
        checks.semantic(api, KEY)
    assert not exc.value.pytrace
    assert "private" not in str(exc.value)


def test_network_error_omits_request_details_and_sets_finite_waits():
    def respond(request: httpx.Request) -> httpx.Response:
        assert all(0 < limit <= 60 for limit in request.extensions["timeout"].values())
        raise httpx.ConnectError("private connection details")

    with (
        fake_api(respond) as api,
        pytest.raises(pytest.fail.Exception, match=r"semantic first.*request failed") as exc,
    ):
        checks.semantic(api, KEY)
    assert "private" not in str(exc.value)


def test_blank_summary_fails_without_emitting_the_hit():
    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[hit(grant("  "))])

    with (
        fake_api(respond) as api,
        pytest.raises(pytest.fail.Exception, match=r"semantic first.*invalid response") as exc,
    ):
        checks.semantic(api, KEY)
    assert not exc.value.pytrace
    assert "shares" not in str(exc.value)


def test_same_title_and_summary_do_not_prove_document_identity():
    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/search":
            return httpx.Response(200, json=[hit(grant())])
        return httpx.Response(200, json={**grant(), "id": grant()["client_id"]})

    with (
        fake_api(respond) as api,
        pytest.raises(pytest.fail.Exception, match=r"semantic.*identity"),
    ):
        checks.semantic(api, KEY)


def test_keyword_hit_alone_cannot_confirm_semantic_retrieval():
    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[{**hit(grant()), "matched_terms": ["employee"]}])

    with (
        fake_api(respond) as api,
        pytest.raises(pytest.fail.Exception, match=r"semantic first.*top three"),
    ):
        checks.semantic(api, KEY)


def test_another_grant_with_the_same_title_does_not_count_as_the_seed():
    duplicate = {**grant(), "content": "Different grant"}

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/search":
            return httpx.Response(200, json=[hit(duplicate)])
        return httpx.Response(200, json=duplicate)

    with (
        fake_api(respond) as api,
        pytest.raises(pytest.fail.Exception, match=r"semantic first.*top three"),
    ):
        checks.semantic(api, KEY)


def test_invalid_key_challenge_must_include_the_api_key_scheme():
    def respond(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/search"
        assert request.headers["X-API-Key"] and request.headers["X-API-Key"] != "example"
        return httpx.Response(
            401,
            headers={"Content-Type": "application/problem+json"},
            json={
                "status": 401,
                "title": "Unauthorized",
                "detail": "Missing or invalid X-API-Key.",
            },
        )

    with (
        fake_api(respond) as api,
        pytest.raises(pytest.fail.Exception, match=r"invalid key.*challenge"),
    ):
        checks.challenge(api, invalid=True)


def test_missing_key_challenge_requires_a_401_problem_response():
    def respond(request: httpx.Request) -> httpx.Response:
        assert "X-API-Key" not in request.headers
        return httpx.Response(
            401,
            headers={"WWW-Authenticate": "ApiKey", "Content-Type": "application/problem+json"},
            json={"status": 403, "title": "Forbidden", "detail": "private text"},
        )

    with (
        fake_api(respond) as api,
        pytest.raises(pytest.fail.Exception, match=r"missing key.*problem"),
    ):
        checks.challenge(api, invalid=False)


def test_unrelated_search_reports_unexpected_results_without_their_values():
    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.params["q"] == "quantum chromodynamics"
        assert request.headers["X-API-Key"] == "example"
        return httpx.Response(200, json=[hit(grant("private summary"))])

    with (
        fake_api(respond) as api,
        pytest.raises(pytest.fail.Exception, match=r"unrelated.*empty") as exc,
    ):
        checks.unrelated(api, KEY)
    assert "private" not in str(exc.value)


def test_client_search_empty_list_has_a_named_failure():
    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.params["q"] == "NevisWealth"
        return httpx.Response(200, json=[])

    with fake_api(respond) as api, pytest.raises(pytest.fail.Exception, match=r"client.*first"):
        checks.client(api, KEY)


def test_reviewer_example_finds_the_seeded_bill_beside_another_matching_record():
    def respond(request: httpx.Request) -> httpx.Response:
        assert dict(request.url.params) == {"q": "address proof", "limit": "3"}
        other = {**grant(), "title": "Another bill", "content": "Electricity bill"}
        bill = {**grant(), "title": "Electricity bill March 2024", "content": "Utility bill"}
        return httpx.Response(200, json=[hit(other), hit(bill)])

    with fake_api(respond) as api:
        checks.address(api, KEY)


def test_address_search_requires_the_bill_in_the_top_three():
    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.params["q"] == "address proof"
        bill = {**grant(), "title": "Electricity bill March 2024", "content": "Utility bill"}
        return httpx.Response(200, json=[hit(grant())] * 3 + [hit(bill)])

    with (
        fake_api(respond) as api,
        pytest.raises(pytest.fail.Exception, match=r"address.*top three"),
    ):
        checks.address(api, KEY)


def test_anonymous_health_cannot_pass_with_an_unready_database():
    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/health"
        assert "X-API-Key" not in request.headers
        return httpx.Response(200, json={"status": "ok", "database": "private text"})

    with (
        fake_api(respond) as api,
        pytest.raises(pytest.fail.Exception, match=r"health.*invalid response") as exc,
    ):
        checks.health(api)
    assert "private" not in str(exc.value)


def test_swagger_login_page_is_not_public_documentation():
    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/docs"
        assert "X-API-Key" not in request.headers
        return httpx.Response(200, text="private page")

    with fake_api(respond) as api, pytest.raises(pytest.fail.Exception, match=r"Swagger.*UI"):
        checks.swagger(api)


def test_swagger_rejects_missing_javascript_even_when_the_docs_page_responds():
    def respond(request: httpx.Request) -> httpx.Response:
        assert "X-API-Key" not in request.headers
        if request.url.path == "/docs":
            return httpx.Response(200, text=SWAGGER_PAGE)
        assert request.url.path == "/docs/assets/swagger-ui-bundle.js"
        return httpx.Response(200, text="login page")

    with fake_api(respond) as api, pytest.raises(pytest.fail.Exception, match="Swagger bundle"):
        checks.swagger(api)


SWAGGER_PAGE = (
    "/docs/assets/swagger-ui-bundle.js /docs/assets/swagger-ui.css "
    "/docs/assets/init.js /openapi.json"
)


def test_swagger_requires_the_search_key_scheme():
    def respond(request: httpx.Request) -> httpx.Response:
        assert "X-API-Key" not in request.headers
        if request.url.path == "/docs":
            return httpx.Response(200, text=SWAGGER_PAGE)
        if request.url.path.startswith("/docs/assets/"):
            media = "text/css" if request.url.path.endswith(".css") else "text/javascript"
            return httpx.Response(
                200,
                text="SwaggerUIBundle /openapi.json .swagger-ui",
                headers={"content-type": media},
            )
        assert request.url.path == "/openapi.json"
        return httpx.Response(200, json={"paths": {}})

    with fake_api(respond) as api, pytest.raises(pytest.fail.Exception, match=r"Swagger.*scheme"):
        checks.swagger(api)


_FAILING_PROBE = """
import httpx
import pytest
from pydantic import SecretStr
from tests.live import checks

@pytest.mark.live
def test_malformed_hit():
    key = "test-credential"
    def respond(request):
        return httpx.Response(200, json=[{"document": "private text"}])
    with httpx.Client(base_url="https://test", transport=httpx.MockTransport(respond)) as api:
        checks.semantic(api, SecretStr(key))
"""


def test_live_command_hides_urls_and_payloads_even_with_verbose_pytest(tmp_path):
    failing = tmp_path / "test_failure.py"
    failing.write_text(_FAILING_PROBE)
    command = shlex.split(
        subprocess.check_output(["make", "--no-print-directory", "-n", "test-live"], text=True)
    )
    options = command[command.index("tests/live") + 1 :]
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            str(failing),
            *options,
            "--showlocals",
            "--log-cli-level=INFO",
        ],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    assert result.returncode == 1
    assert "semantic first" in result.stdout
    assert "private text" not in result.stdout
    assert "test-credential" not in result.stdout
    assert "/search?q=" not in result.stdout
