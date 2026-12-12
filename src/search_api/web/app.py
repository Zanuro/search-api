"""FastAPI app factory. Services arrive ready-made from the composition root (`factory.py`)."""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager

from fastapi import FastAPI
from pydantic import SecretStr

from search_api import __version__
from search_api.clients.service import ClientService
from search_api.db.health import DatabaseProbe
from search_api.documents.service import DocumentService
from search_api.search.service import SearchService
from search_api.web.clients import build_clients_router
from search_api.web.documents import build_documents_router
from search_api.web.health import build_health_router
from search_api.web.openapi import API_DESCRIPTION, API_TITLE, TAGS, install_openapi
from search_api.web.problems import install_problem_handlers
from search_api.web.search import build_search_router

Lifespan = Callable[[FastAPI], AbstractAsyncContextManager[None]]


def create_app(
    client_service: ClientService,
    document_service: DocumentService,
    search_service: SearchService,
    database_probe: DatabaseProbe,
    lifespan: Lifespan | None = None,
    api_keys: tuple[SecretStr, ...] = (),
) -> FastAPI:
    app = FastAPI(
        title=API_TITLE,
        description=API_DESCRIPTION,
        version=__version__,
        openapi_tags=TAGS,
        lifespan=lifespan,
    )
    install_problem_handlers(app)
    app.include_router(build_clients_router(client_service, api_keys))
    app.include_router(build_documents_router(document_service, api_keys))
    app.include_router(build_search_router(search_service, api_keys))
    app.include_router(build_health_router(database_probe))
    install_openapi(app)
    return app
