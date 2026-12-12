"""POST /clients field rules (PRD 001 § Implementation Contract): each bad field → 422 naming it."""

import pytest

JOHN = {"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}
# 64-char local part (the maximum) + a domain of DNS labels (≤ 63 chars each).
EMAIL_254 = "a" * 64 + "@" + "b" * 61 + "." + "c" * 61 + "." + "d" * 61 + ".com"
EMAIL_255 = "a" * 64 + "@" + "b" * 62 + "." + "c" * 61 + "." + "d" * 61 + ".com"


def _fields(response) -> set[str]:
    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    return {error["field"] for error in response.json()["errors"]}


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"first_name": "   "}, "first_name"),
        ({"last_name": ""}, "last_name"),
        ({"first_name": "x" * 101}, "first_name"),
        ({"last_name": "x" * 101}, "last_name"),
        ({"email": "not-an-email"}, "email"),
        ({"email": "john@localhost"}, "email"),
        ({"email": EMAIL_255}, "email"),
        ({"description": "x" * 2001}, "description"),
        ({"social_links": ["   "]}, "social_links.0"),
        ({"social_links": ["https://example.com/" + "x" * 2029]}, "social_links.0"),
        ({"social_links": [f"https://example.com/{i}" for i in range(11)]}, "social_links"),
    ],
    ids=[
        "blank-first-name",
        "empty-last-name",
        "long-first-name",
        "long-last-name",
        "email-no-at",
        "email-no-dot-domain",
        "email-over-254",
        "long-description",
        "blank-link",
        "link-over-2048",
        "eleven-links",
    ],
)
async def test_invalid_field_is_a_422_problem_naming_it(api, override, field):
    response = await api.post("/clients", json={**JOHN, **override})

    assert _fields(response) == {field}


async def test_every_invalid_field_is_reported_at_once(api):
    response = await api.post(
        "/clients", json={"first_name": " ", "email": "nope", "social_links": [""]}
    )

    assert _fields(response) == {"first_name", "last_name", "email", "social_links.0"}


async def test_values_at_the_limits_are_accepted(api):
    payload = {
        "first_name": "x" * 100,
        "last_name": "y" * 100,
        "email": EMAIL_254,
        "description": "d" * 2000,
        "social_links": [f"http://example.com/{i}" for i in range(10)],
    }

    response = await api.post("/clients", json=payload)

    assert response.status_code == 201


async def test_social_links_are_any_non_blank_text_trimmed_otherwise_as_sent(api):
    # The brief types social_links as plain strings: handles and bare hosts are links too.
    links = ["  linkedin.com/in/jd ", "@jd", "https://x.com/jd"]

    response = await api.post("/clients", json={**JOHN, "social_links": links})

    assert response.status_code == 201
    assert response.json()["social_links"] == ["linkedin.com/in/jd", "@jd", "https://x.com/jd"]


async def test_null_social_links_are_an_empty_list(api):
    response = await api.post("/clients", json={**JOHN, "social_links": None})

    assert response.status_code == 201
    assert response.json()["social_links"] == []


async def test_names_are_trimmed_and_links_kept_as_submitted(api):
    payload = {
        **JOHN,
        "first_name": "  John ",
        "last_name": "\tDoe\n",
        "social_links": ["https://LinkedIn.com/in/johndoe"],
    }

    body = (await api.post("/clients", json=payload)).json()

    assert (body["first_name"], body["last_name"]) == ("John", "Doe")
    assert body["social_links"] == ["https://LinkedIn.com/in/johndoe"]


async def test_email_is_returned_as_submitted_not_normalised(api):
    response = await api.post("/clients", json={**JOHN, "email": "JOHN.DOE@NevisWealth.com"})

    assert response.status_code == 201
    assert response.json()["email"] == "JOHN.DOE@NevisWealth.com"


async def test_messages_say_what_is_wrong_without_parser_prefixes(api):
    response = await api.post("/clients", json={**JOHN, "email": "nope", "social_links": [" "]})

    messages = {error["field"]: error["message"] for error in response.json()["errors"]}
    assert messages["email"].startswith("Not a valid email address: ")
    assert messages["social_links.0"] == "String should have at least 1 character"
