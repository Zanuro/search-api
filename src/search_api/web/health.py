"""`/health`: liveness plus database connectivity, for compose and deploy readiness checks."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from search_api.db.health import DatabaseProbe


class Health(BaseModel):
    status: Literal["ok"]
    database: Literal["ok"]


def build_health_router(probe: DatabaseProbe) -> APIRouter:
    router = APIRouter(tags=["health"])

    @router.get("/health", response_model=Health)
    async def health() -> Health:
        # A down database raises DatabaseUnavailable → 503 problem (web/problems.py).
        await probe.check()
        return Health(status="ok", database="ok")

    return router
