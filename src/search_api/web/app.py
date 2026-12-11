"""FastAPI app factory. Services arrive ready-made from the composition root (`factory.py`)."""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager

from fastapi import FastAPI

from search_api import __version__
from search_api.clients.service import ClientService
from search_api.db.health import DatabaseProbe
from search_api.web.clients import build_clients_router
from search_api.web.health import build_health_router
from search_api.web.problems import install_problem_handlers

Lifespan = Callable[[FastAPI], AbstractAsyncContextManager[None]]


def create_app(
    client_service: ClientService,
    database_probe: DatabaseProbe,
    lifespan: Lifespan | None = None,
) -> FastAPI:
    app = FastAPI(title="search-api", version=__version__, lifespan=lifespan)
    install_problem_handlers(app)
    app.include_router(build_clients_router(client_service))
    app.include_router(build_health_router(database_probe))
    return app
