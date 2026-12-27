"""Thread-safe in-memory sliding-window rate limiter middleware."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Callable, Deque, Dict

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.exceptions import build_error_payload


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Limits requests per client IP per rolling 60-second window."""

    def __init__(self, app, max_requests_per_minute: int = 120) -> None:
        super().__init__(app)
        self.max_requests = max(1, max_requests_per_minute)
        self.window_seconds = 60.0
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.url.path in {"/health", "/docs", "/redoc", "/openapi.json"}:
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()

        with self._lock:
            bucket = self._hits[client_ip]
            cutoff = now - self.window_seconds
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self.max_requests:
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content=build_error_payload(
                        "RATE_LIMIT_EXCEEDED",
                        "Too many requests; please retry shortly.",
                        {"limit_per_minute": self.max_requests},
                    ),
                    headers={"Retry-After": "60"},
                )

            bucket.append(now)
            remaining = max(0, self.max_requests - len(bucket))

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self.max_requests)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
