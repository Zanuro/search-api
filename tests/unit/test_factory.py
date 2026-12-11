"""Composition root: settings pick the adapters."""

import httpx

from search_api.config import Settings
from search_api.factory import build_app


async def test_fakes_setting_serves_the_api_without_a_database():
    app = build_app(Settings(use_fakes=True))

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as api:
        response = await api.post(
            "/clients",
            json={"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"},
        )

    assert response.status_code == 201
