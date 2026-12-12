"""Per-key request budgets (D-069). Runs inside `RequestGuard`, after it accepts the key."""

import logging

from starlette.types import ASGIApp, Receive, Scope, Send

from search_api.domain.errors import DatabaseUnavailable
from search_api.rate_limit import RateLimited, RateLimiter
from search_api.web.auth import API_KEY_FINGERPRINT
from search_api.web.problems import DATABASE_UNAVAILABLE, RATE_LIMITED, problem_response

logger = logging.getLogger(__name__)
_PERIOD = {"read": "read budget for this minute", "write": "write budget for this hour"}


class KeyRateLimit:
    """Pure ASGI middleware: spend one request of the key's budget before the route runs.

    No fingerprint means keyless local mode or a public path: nothing to count. A refused or
    failed check answers here, so the route never runs without a counted request.
    """

    def __init__(self, app: ASGIApp, limiter: RateLimiter) -> None:
        self.app = app
        self.limiter = limiter

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        fingerprint = scope.get("state", {}).get(API_KEY_FINGERPRINT)
        if scope["type"] != "http" or fingerprint is None:
            await self.app(scope, receive, send)
            return
        try:
            await self.limiter.spend(fingerprint, scope["method"])
        except RateLimited as exc:
            # The key and its fingerprint stay out of the log; the bucket and route are enough.
            method, path = scope["method"], scope["path"]
            logger.warning("rate limit reached: %s budget, %s %s", exc.bucket, method, path)
            wait = exc.retry_after_s
            detail = f"This API key has used its {_PERIOD[exc.bucket]}. Retry in {wait} s."
            problem = RATE_LIMITED.model_copy(update={"detail": detail})
            await problem_response(problem, {"Retry-After": str(wait)})(scope, receive, send)
            return
        except DatabaseUnavailable as exc:  # The app's exception handlers sit inside this layer.
            cause = type(exc.__cause__).__name__ if exc.__cause__ else "unknown cause"
            logger.warning("database unavailable during the rate limit check: %s", cause)
            await problem_response(DATABASE_UNAVAILABLE)(scope, receive, send)
            return
        await self.app(scope, receive, send)
