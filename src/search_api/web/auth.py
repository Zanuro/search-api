"""Reviewer keys (ADR 0006) and route-specific body caps, checked before reading the body."""

import hashlib
import hmac
import logging
import re

from fastapi import APIRouter, HTTPException, Security
from fastapi.security import APIKeyHeader
from pydantic import SecretStr
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from search_api.uploads.extract import PART_BYTES
from search_api.web.openapi import problem_responses
from search_api.web.problems import BODY_TOO_LARGE, RATE_LIMITED, Problem, problem_response

logger = logging.getLogger(__name__)
MAX_BODY_BYTES = 1_048_576
API_KEY_FINGERPRINT = "api_key_fingerprint"  # `Request.state` field for per-key stages.
_PUBLIC_PATHS = frozenset({"/", "/health", "/docs", "/redoc", "/openapi.json"})
_PUBLIC_PREFIXES = ("/docs/assets/", "/playground/")  # Every other path needs a key.
_SCHEME = APIKeyHeader(name="X-API-Key", scheme_name="ApiKey", auto_error=False)
_UNAUTHORIZED = Problem(title="Unauthorized", status=401, detail="Missing or invalid X-API-Key.")


class RequestGuard:
    """Pure ASGI middleware: check the key in the headers, then cap the body as it is read."""

    def __init__(
        self, app: ASGIApp, api_keys: tuple[SecretStr, ...], cron_secret: SecretStr | None = None
    ) -> None:
        self.cron_secret = cron_secret
        self.app = app
        self.digests = [_sha256(key.get_secret_value()) for key in api_keys]

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "")
        public = path in _PUBLIC_PATHS or path.startswith(_PUBLIC_PREFIXES)
        if path == "/internal/imports" and scope["type"] == "http":
            auth = Headers(scope=scope).getlist("authorization")
            if (
                not self.cron_secret
                or len(auth) != 1
                or not hmac.compare_digest(
                    auth[0].encode(), ("Bearer " + self.cron_secret.get_secret_value()).encode()
                )
            ):
                await problem_response(_UNAUTHORIZED)(scope, receive, send)
                return
        elif self.digests and scope["type"] == "http" and not public:
            fingerprint = self._fingerprint(Headers(scope=scope).getlist(_SCHEME.model.name))
            if fingerprint is None:
                logger.warning("API key rejected")
                challenge = problem_response(_UNAUTHORIZED, {"WWW-Authenticate": "ApiKey"})
                await challenge(scope, receive, send)
                return
            scope.setdefault("state", {})[API_KEY_FINGERPRINT] = fingerprint
        upload = bool(re.fullmatch(r"/clients/[^/]+/documents/upload", path))
        await self.app(scope, _capped(receive, upload), send)

    def _fingerprint(self, presented: list[str]) -> str | None:
        """The key's SHA-256 hex digest when exactly one header carries a configured key."""
        if len(presented) != 1:
            return None
        digest = _sha256(presented[0])
        # Compare fixed-size values and visit every key, even after a match.
        return digest.hex() if sum(hmac.compare_digest(digest, d) for d in self.digests) else None


def _sha256(key: str) -> bytes:
    return hashlib.sha256(key.encode()).digest()


def _capped(receive: Receive, upload: bool = False) -> Receive:
    limit = PART_BYTES + 65536 if upload else MAX_BODY_BYTES
    size = 0

    async def capped_receive() -> Message:
        nonlocal size
        message = await receive()
        size += len(message.get("body", b""))  # Actual bytes: chunked uploads count too.
        if size > limit:  # Raised in the route's body read; the problem handler answers.
            raise HTTPException(
                status_code=BODY_TOO_LARGE.status,
                detail="Upload part exceeds 4 MiB plus form headers."
                if upload
                else BODY_TOO_LARGE.detail,
            )
        return message

    return capped_receive


def data_router(tag: str, api_keys: tuple[SecretStr, ...]) -> APIRouter:
    """Lists the key and its budget in `/openapi.json` for Swagger's Authorize.

    `RequestGuard` checks the key and `KeyRateLimit` the budget."""
    if not api_keys:
        return APIRouter(tags=[tag])
    responses = problem_responses(_UNAUTHORIZED, RATE_LIMITED)
    responses[401]["headers"] = {
        "WWW-Authenticate": {"schema": {"type": "string", "example": "ApiKey"}}
    }
    responses[429]["headers"] = {"Retry-After": {"schema": {"type": "integer", "example": 42}}}
    return APIRouter(tags=[tag], dependencies=[Security(_SCHEME)], responses=responses)
