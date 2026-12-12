"""Optional reviewer credentials, shared by every router that exposes data."""

import hashlib
import hmac
import logging
from collections.abc import Callable, Coroutine
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.routing import APIRoute
from fastapi.security import APIKeyHeader
from pydantic import SecretStr
from starlette.types import Message

from search_api.web.openapi import problem_responses
from search_api.web.problems import BODY_TOO_LARGE, Problem

logger = logging.getLogger(__name__)
_HEADER = APIKeyHeader(name="X-API-Key", scheme_name="ApiKey", auto_error=False)
_UNAUTHORIZED = Problem(title="Unauthorized", status=401, detail="Missing or invalid X-API-Key.")


def data_router(tag: str, api_keys: tuple[SecretStr, ...]) -> APIRouter:
    if not api_keys:
        return APIRouter(tags=[tag], route_class=_before_body(None))

    expected = [hashlib.sha256(key.get_secret_value().encode()).digest() for key in api_keys]

    async def require_key(request: Request, key: Annotated[str | None, Depends(_HEADER)]) -> None:
        if key and len(request.headers.getlist("X-API-Key")) == 1:
            # Compare fixed-size values and visit every key, even after a match.
            digest = hashlib.sha256(key.encode()).digest()
            if sum(hmac.compare_digest(digest, value) for value in expected):
                return
        logger.warning("API key rejected")
        raise HTTPException(
            status_code=_UNAUTHORIZED.status,
            detail=_UNAUTHORIZED.detail,
            headers={"WWW-Authenticate": "ApiKey"},
        )

    responses = problem_responses(_UNAUTHORIZED)
    responses[401]["headers"] = {
        "WWW-Authenticate": {"schema": {"type": "string", "example": "ApiKey"}}
    }
    return APIRouter(
        tags=[tag],
        dependencies=[Depends(require_key)],
        route_class=_before_body(require_key),
        responses=responses,
    )


def _before_body(
    check: Callable[[Request, str | None], Coroutine[object, object, None]] | None,
) -> type[APIRoute]:
    """FastAPI decodes JSON before solving dependencies. Challenge malformed POSTs too."""

    class BoundedRoute(APIRoute):
        def get_route_handler(self) -> Callable[[Request], Coroutine[object, object, Response]]:
            handle = super().get_route_handler()
            if self.body_field is None:
                return handle

            async def before_body(request: Request) -> Response:
                if check:
                    await check(request, await _HEADER(request))
                size = 0

                async def bounded_receive() -> Message:
                    nonlocal size
                    message = await request.receive()
                    size += len(message.get("body", b""))
                    if size > 1_048_576:
                        raise HTTPException(status_code=413, detail=BODY_TOO_LARGE.detail)
                    return message

                return await handle(Request(request.scope, receive=bounded_receive))

            return before_body

    return BoundedRoute
