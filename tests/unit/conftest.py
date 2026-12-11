"""Unit-lane fixtures: the API over in-memory adapters, driven through httpx's ASGI transport."""

from collections.abc import AsyncIterator

import httpx
import pytest

from search_api.config import Settings
from search_api.factory import build_app


@pytest.fixture
async def api() -> AsyncIterator[httpx.AsyncClient]:
    app = build_app(Settings(use_fakes=True))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
