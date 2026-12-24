import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from rate_limit import LIMITS, RateLimitMiddleware


@pytest.mark.parametrize("path", LIMITS)
def test_rate_limits_and_window_expiry(path):
    async def accept(request):
        return JSONResponse({"ok": True})

    clock = [0]
    app = Starlette(routes=[Route(p, accept, methods=["POST"]) for p in LIMITS])
    app.add_middleware(RateLimitMiddleware, clock=lambda: clock[0])
    client = TestClient(app)
    bucket, limit = LIMITS[path]
    for _ in range(limit):
        assert client.post(path).status_code == 200
    response = client.post(path)
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "60"
    if bucket == "chat":
        assert client.post("/api/chat/stream").status_code == 429
    assert TestClient(app, client=("192.0.2.10", 1)).post(path).status_code == 200
    clock[0] = 60
    assert client.post(path).status_code == 200
