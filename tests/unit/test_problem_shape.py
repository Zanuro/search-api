"""Every error is application/problem+json (D-012), including the framework's own 404/405."""


async def test_unknown_route_is_a_404_problem(api):
    response = await api.get("/nope")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == {
        "type": "about:blank",
        "title": "Not Found",
        "status": 404,
        "detail": "Not Found",
    }


async def test_wrong_method_is_a_405_problem_keeping_the_allow_header(api):
    response = await api.delete("/clients")

    assert response.status_code == 405
    assert response.headers["content-type"] == "application/problem+json"
    assert response.headers["allow"] == "POST"
    assert response.json()["title"] == "Method Not Allowed"
