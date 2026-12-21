"""TerraYeld 2 API."""
import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import analyses, auth, farms, reports
from app.core.config import settings
from sqlalchemy import text

from app.database.session import engine, init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("terrayeld")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.jwt_secret == "dev-only-change-me":
        log.warning("TY_JWT_SECRET is not set: using the development secret. Set it before sharing this server.")
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Agricultural analytics for Saudi Arabia (pilot: Al-Qassim). Estimates carry uncertainty and are decision support only.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Simple in-memory rate limit per client IP. Replace with a shared store (Redis)
# when running more than one API process.
RATE_LIMIT, RATE_WINDOW_S = 120, 60
_hits: dict[str, deque] = defaultdict(deque)


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    q = _hits[ip]
    while q and now - q[0] > RATE_WINDOW_S:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        return JSONResponse({"detail": "Too many requests, slow down."}, status_code=429)
    q.append(now)
    return await call_next(request)


for r in (auth.router, farms.router, analyses.router, reports.router):
    app.include_router(r)

import os  # noqa: E402  TEMPORARY launch check, preview deployments only

if os.environ.get("VERCEL_ENV") == "preview":
    from app.api import launch_check

    app.include_router(launch_check.router)


@app.get("/api/health", tags=["meta"])
def health(db: bool = False, models: bool = False):
    """Liveness. With ?db=true, also checks that the database answers; with
    ?models=true, reports whether the land built-up model loads."""
    body = {"status": "ok", "pilot_region": settings.pilot_region}
    if models:
        from app.services.land import built_up_model

        loaded = built_up_model()
        body["land_built_up_model"] = loaded[1]["version"] if loaded else "unavailable (NDBI rule fallback)"
    if db:
        try:
            with engine.connect() as conn:
                conn.execute(text("select count(*) from users"))
            body["database"] = "ok"
        except Exception as exc:  # report the error class only, never the URL
            log.warning("Database health check failed: %s", exc)
            body["status"], body["database"] = "degraded", type(exc).__name__
            return JSONResponse(body, status_code=503)
    return body


@app.get("/api/config", tags=["meta"])
def public_config():
    return {
        "pilot_region": settings.pilot_region,
        "center": [settings.pilot_lat, settings.pilot_lon],
        "elevation_m": settings.pilot_elevation_m,
    }
