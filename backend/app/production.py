"""Single-origin entry point for the built client and the workspace API."""
from pathlib import Path

from starlette.datastructures import MutableHeaders
from starlette.responses import FileResponse, JSONResponse
from starlette.staticfiles import StaticFiles

from app.main import app as api, health_check

DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
PAGES = {"/", "/register", "/login", "/dashboard", "/markets", "/graph",
         "/simulator", "/memory", "/profile", "/atlas"}
STATIC = StaticFiles(directory=DIST, check_dir=False)


def workspace_write(path: str) -> bool:
    # Administrative ingestion, shared data edits and maintenance are internal.
    return path.startswith(("/api/v1/auth/", "/api/v1/profile/", "/api/v1/portfolios/",
                            "/api/v1/live-events/alerts/")) or path in {
        "/api/v1/portfolios", "/api/v1/simulations", "/api/v1/chat",
        "/api/v1/chat/stream", "/api/v1/chat/agent/turn", "/api/v1/analyze",
        "/api/v1/predict", "/api/v1/live-events/filters",
    }


async def app(scope, receive, send):
    if scope["type"] != "http":
        return await api(scope, receive, send)

    path = scope["path"]
    method = scope["method"]

    async def respond(message):
        if message["type"] == "http.response.start":
            headers = MutableHeaders(scope=message)
            headers["X-Content-Type-Options"] = "nosniff"
            headers["Referrer-Policy"] = "same-origin"
            headers["Permissions-Policy"] = "microphone=(), camera=(), geolocation=()"
            headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                "font-src 'self' data:; img-src 'self' data: blob:; connect-src 'self'; worker-src 'self' blob:; "
                "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
            )
            headers["Cache-Control"] = (
                "public, max-age=31536000, immutable"
                if path.startswith("/assets/") and message["status"] == 200 else "no-store"
            )
        await send(message)

    if path.startswith("/api/") or path == "/health":
        if path.startswith("/api/") and not path.startswith("/api/v1/"):
            path = "/api/v1/" + path[5:]
        if method not in {"GET", "HEAD", "OPTIONS"} and not workspace_write(path.rstrip("/")):
            return await JSONResponse({"detail": "Internal operation"}, 403)(scope, receive, respond)
        return await api({**scope, "path": path, "raw_path": path.encode()}, receive, respond)

    if path == "/readyz":
        health = await health_check()
        ready = health["status"] == "healthy" and health["checks"]["redis"] == "ok" and (DIST / "index.html").is_file()
        response = JSONResponse({"ready": ready}, 200 if ready else 503)
    elif path.rstrip("/") in PAGES or path == "/":
        response = FileResponse(DIST / "index.html")
    elif path.startswith(("/assets/", "/globe/")) or path == "/favicon.svg":
        from starlette.exceptions import HTTPException
        try:
            return await STATIC(scope, receive, respond)
        except HTTPException as exc:
            response = JSONResponse({"detail": exc.detail}, exc.status_code)
    else:
        response = JSONResponse({"detail": "Not found"}, 404)
    await response(scope, receive, respond)
