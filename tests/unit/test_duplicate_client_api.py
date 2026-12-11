"""Email uniqueness ignores letter case (PRD 001, D-012): a second client with that email → 409."""

JOHN = {"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}


async def test_same_email_in_another_case_is_a_409_problem(api):
    assert (await api.post("/clients", json=JOHN)).status_code == 201

    response = await api.post("/clients", json={**JOHN, "email": "JOHN.DOE@NevisWealth.com"})

    assert response.status_code == 409
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == {
        "type": "about:blank",
        "title": "Duplicate email",
        "status": 409,
        "detail": "A client with this email already exists.",
    }


async def test_surrounding_whitespace_does_not_dodge_the_duplicate_check(api):
    await api.post("/clients", json=JOHN)

    response = await api.post("/clients", json={**JOHN, "email": "  john.doe@neviswealth.com "})

    assert response.status_code == 409
