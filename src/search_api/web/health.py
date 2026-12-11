"""`/health`: liveness plus database connectivity, for compose and deploy readiness checks."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from search_api.db.health import DatabaseProbe
from search_api.web.openapi import problem_responses, success_response
from search_api.web.problems import DATABASE_UNAVAILABLE, INTERNAL_ERROR


class Health(BaseModel):
    status: Literal["ok"]
    database: Literal["ok"]


def build_health_router(probe: DatabaseProbe) -> APIRouter:
    router = APIRouter(tags=["health"])

    @router.get(
        "/health",
        response_model=Health,
        summary="Readiness: API and database",
        responses={
            **success_response(200, "Ready.", {"status": "ok", "database": "ok"}),
            **problem_responses(DATABASE_UNAVAILABLE, INTERNAL_ERROR),
        },
    )
    async def health() -> Health:
        """`200` when the database answers; `503` problem when it does not."""
        # A down database raises DatabaseUnavailable → 503 problem (web/problems.py).
        await probe.check()
        return Health(status="ok", database="ok")

    return router
