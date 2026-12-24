"""Per-client HTTP rate limits for the single-process deployment."""
from collections import deque
from math import ceil
from time import monotonic

from starlette.requests import Request
from starlette.responses import JSONResponse

LIMITS = {
    "/api/signup": ("signup", 12),
    "/api/login": ("login", 20),
    "/api/eval/token": ("eval-token", 120),
    "/api/chat": ("chat", 120),
    "/api/chat/stream": ("chat", 120),
}
WINDOW = 60


class RateLimitMiddleware:
    def __init__(self, app, clock=monotonic):
        self.app = app
        self.clock = clock
        self.attempts = {}
        self.next_cleanup = 0

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["method"] == "POST":
            rule = LIMITS.get(scope["path"].rstrip("/"))
            if rule:
                bucket, limit = rule
                client = Request(scope).client
                key = (bucket, client.host if client else "unknown")
                now = self.clock()
                cutoff = now - WINDOW
                if now >= self.next_cleanup:
                    self.attempts = {
                        key: times for key, times in self.attempts.items()
                        if times[-1] > cutoff
                    }
                    self.next_cleanup = now + WINDOW
                times = self.attempts.setdefault(key, deque())
                while times and times[0] <= cutoff:
                    times.popleft()
                if len(times) >= limit:
                    response = JSONResponse(
                        {"error": "Too many requests. Please try again shortly."},
                        status_code=429,
                        headers={"Retry-After": str(max(1, ceil(times[0] + WINDOW - now)))},
                    )
                    await response(scope, receive, send)
                    return
                times.append(now)
        await self.app(scope, receive, send)
