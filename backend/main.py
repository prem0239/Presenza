"""Same-origin API. No cross-origin credential sharing or production debug endpoints."""
import logging
import time
from collections import defaultdict, deque
from threading import Lock
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import core, identity, school, attendance, reports, evidence

app = FastAPI(title="Presenza", docs_url=None, redoc_url=None,
              openapi_url="/openapi.json" if core.LOCAL else None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=[urlparse(core.ORIGIN).hostname])
windows = defaultdict(deque)
mutex = Lock()
logger = logging.getLogger("uvicorn.error")


def limited(ip, path):
    group = path.split("/")[2] if path.startswith("/api/") else "public"
    if group == "demo" and path != "/api/demo/start":
        group = "demoview"
    limits = {"login": 20, "recover": 6, "register": 8, "activate": 10, "mfa": 10,
              "demo": 48, "passkeys": 24, "biometrics": 16, "photos": 30, "challenge": 12}
    if group not in limits:
        group = "general"
    with mutex:
        stamp = time.monotonic()
        if len(windows) > 5000:
            for k in [k for k, v in windows.items() if not v or v[-1] < stamp-60]:
                del windows[k]
        q = windows[ip, group]
        while q and q[0] <= stamp-60:
            q.popleft()
        if len(q) >= limits.get(group, 1200):
            return True
        q.append(stamp)
    return False


@app.middleware("http")
async def boundary(request: Request, call_next):
    start = time.perf_counter()
    if limited(request.client.host if request.client else "local", request.url.path):
        return JSONResponse({"detail": "Too many requests. Retry in one minute."}, 429)
    if request.method not in ("GET", "HEAD"):
        if (request.headers.get("origin") != core.ORIGIN
                or request.headers.get("x-presenza") != "1"):
            return JSONResponse({"detail": "Open the configured Presenza address and retry."}, 403)
        length = request.headers.get("content-length", "")
        limit = 16_000_000 if request.url.path.startswith(("/api/photos", "/api/biometrics",
                                                           "/api/challenge")) else 256_000
        if core.PREVIEW:
            limit = 16_384
        if not length.isdigit() or int(length) > limit or "transfer-encoding" in request.headers:
            return JSONResponse({"detail": "Include a valid, smaller upload."}, 413)
    response = await call_next(request)
    response.headers.update({
        "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' blob: data:; media-src 'self' blob:; frame-ancestors 'none'; "
            "base-uri 'none'; form-action 'self'; object-src 'none'",
        "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
        "Permissions-Policy": "camera=(self), microphone=(self), geolocation=()",
        "Cache-Control": "no-store", "X-Frame-Options": "DENY"})
    if core.PREVIEW:
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
    if not core.LOCAL:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    route = getattr(request.scope.get("route"), "path", "static")
    logger.info('{"route":"%s","status":%d,"ms":%.1f}', route, response.status_code,
                (time.perf_counter() - start)*1000)
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    # Never echo passwords, templates or other request data.
    return JSONResponse({"detail": "Some fields are missing or invalid. Check the form."}, 422)


@app.get("/health")
def health():
    return {"service": "presenza", "status": "ok"}


@app.get("/api/config")
def config():
    return {"preview": core.PREVIEW, "local_mail": core.LOCAL and not core.PREVIEW and not core.os.getenv("PRESENZA_SMTP_HOST")}


if core.PREVIEW:
    from . import preview
    app.include_router(preview.router)
else:
    from . import passkeys
    for module in (identity, school, attendance, reports, evidence, passkeys):
        app.include_router(module.router)
app.mount("/", StaticFiles(directory=core.ROOT / "frontend", html=True), name="web")
