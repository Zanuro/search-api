"""FastAPI app factory. Services arrive ready-made from the composition root (`factory.py`)."""

import json
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from html import escape
from pathlib import Path

from fastapi import FastAPI, Response
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import SecretStr

from search_api import __version__
from search_api.clients.service import ClientService
from search_api.db.health import DatabaseProbe
from search_api.documents.service import DocumentService
from search_api.rate_limit import RateLimiter
from search_api.search.concept_map import CONCEPTS
from search_api.search.service import SearchService
from search_api.uploads.jobs import Worker
from search_api.web.auth import RequestGuard
from search_api.web.clients import build_clients_router
from search_api.web.documents import build_documents_router
from search_api.web.health import build_health_router
from search_api.web.openapi import API_DESCRIPTION, API_TITLE, TAGS, install_openapi
from search_api.web.problems import install_problem_handlers
from search_api.web.rate_limit import KeyRateLimit
from search_api.web.search import build_search_router
from search_api.web.uploads import build_upload_router

Lifespan = Callable[[FastAPI], AbstractAsyncContextManager[None]]


def create_app(
    client_service: ClientService,
    document_service: DocumentService,
    search_service: SearchService,
    database_probe: DatabaseProbe,
    lifespan: Lifespan | None = None,
    api_keys: tuple[SecretStr, ...] = (),
    rate_limiter: RateLimiter | None = None,
    worker: Worker | None = None,
    cron_secret: SecretStr | None = None,
) -> FastAPI:
    app = FastAPI(
        title=API_TITLE,
        docs_url=None,
        description=API_DESCRIPTION,
        version=__version__,
        openapi_tags=TAGS,
        lifespan=lifespan,
    )
    web = Path(__file__).parent
    docs = (web / "docs.html").read_text(encoding="utf-8")

    @app.get("/docs", include_in_schema=False)
    async def swagger_ui() -> HTMLResponse:
        return HTMLResponse(docs, headers={"Cache-Control": "no-store"})

    app.mount("/docs/assets", StaticFiles(directory=web / "swagger"), name="swagger")
    template = (web / "playground.html").read_text(encoding="utf-8")
    purposes = {
        "proof of address",
        "proof of identity",
        "proof of income",
        "source of wealth",
        "proof of employment",
    }
    evidence = {c.name: c.evidence for c in CONCEPTS if c.name in purposes}
    template = template.replace("{{evidence}}", escape(json.dumps(evidence)))
    page = template.replace("{{auth}}", str(bool(api_keys)).lower()).replace(
        "{{version}}", __version__
    )

    @app.get("/", include_in_schema=False)
    async def playground() -> HTMLResponse:
        return HTMLResponse(
            page,
            headers={
                "Content-Security-Policy": (
                    "default-src 'self'; connect-src 'self'; object-src 'none'; "
                    "base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
                ),
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "no-store",
            },
        )

    app.mount("/playground", StaticFiles(directory=web / "assets"), name="playground")
    install_problem_handlers(app)
    if rate_limiter:  # Added first, so it runs inside RequestGuard, after the key is accepted.
        app.add_middleware(KeyRateLimit, limiter=rate_limiter)
    app.add_middleware(RequestGuard, api_keys=api_keys, cron_secret=cron_secret)
    if worker:
        app.include_router(build_upload_router(document_service, worker, api_keys))
        if cron_secret:

            @app.get("/internal/imports", include_in_schema=False)
            async def recover() -> Response:
                await worker.recover_one()
                return Response(status_code=204)

    app.include_router(build_clients_router(client_service, api_keys))
    app.include_router(build_documents_router(document_service, api_keys))
    app.include_router(build_search_router(search_service, api_keys))
    app.include_router(build_health_router(database_probe))
    install_openapi(app)
    return app
