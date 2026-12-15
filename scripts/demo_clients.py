"""Disposable namesakes shared by the browser checks and recordings."""

import os
from collections.abc import Iterator
from contextlib import contextmanager

from playwright.sync_api import Page


@contextmanager
def namesakes(page: Page) -> Iterator[None]:
    origin = f"http://127.0.0.1:{int(os.environ['DEMO_LOCAL_PORT'])}"
    headers = {"X-API-Key": os.environ["DEMO_LOCAL_KEY"]}
    owners = []
    try:
        for location in ("Cedar", "Maple"):
            client = {"first_name": "Alex", "last_name": "Reed", "email": f"{location}@example.org"}
            saved = page.request.post(origin + "/clients", headers=headers, data=client)
            assert saved.status == 201
            owners.append(saved.json()["id"])
            doc = {"title": location + " statement", "content": "Utility bill for services."}
            response = page.request.post(
                f"{origin}/clients/{owners[-1]}/documents", headers=headers, data=doc
            )
            assert response.status == 201
        yield
    finally:
        for owner in owners:
            assert page.request.delete(f"{origin}/clients/{owner}", headers=headers).status == 204
