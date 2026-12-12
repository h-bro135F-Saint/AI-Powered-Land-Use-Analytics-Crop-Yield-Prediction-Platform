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


@app.get("/api/health", tags=["meta"])
def health(db: bool = False):
    """Liveness. With ?db=true, also checks that the database answers."""
    body = {"status": "ok", "pilot_region": settings.pilot_region}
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


# TEMPORARY: timing probe for Sentinel-2 land analysis on Vercel previews only.
import os as _os  # noqa: E402

if _os.environ.get("VERCEL_ENV") == "preview":
    from datetime import date as _date, timedelta as _td

    @app.get("/api/_diag/land", include_in_schema=False)
    def _diag_land(lat: float = 26.33, lon: float = 43.97, half: float = 1000):
        from app.services import land

        t0 = time.monotonic()
        try:
            end = _date.today()
            out = land.analyse_point(lat, lon, end - _td(days=60), end, half, 20)
            out["overlay"] = {"png_len": len(out["overlay"]["png"])}
            return {"ok": True, "seconds": round(time.monotonic() - t0, 2), "out": out}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "seconds": round(time.monotonic() - t0, 2), "error": repr(e)}

    @app.get("/api/_diag/refl", include_in_schema=False)
    def _diag_refl(lat: float = 26.20, lon: float = 43.90, half: float = 5000):
        import numpy as np
        from app.services import land

        end = _date.today()
        sc = land.find_scene(lat, lon, end - _td(days=60), end, 20)
        side = int(2 * half / 10)
        b = {k: land._read_window(sc.hrefs[k], lon, lat, half, (side, side))[0] for k in ("red", "nir", "green", "swir16", "swir22", "blue") if k in sc.hrefs}
        r = {k: (v - 1000) / 10000 for k, v in b.items()}
        idx = land.indices(r["red"], r["nir"], r["green"], r["swir16"])
        cls = land.classify(idx["ndvi"], idx["ndwi"], idx["ndbi"])
        out = {}
        for cid in (3, 4):
            m = cls == cid
            out[str(cid)] = {k: [round(float(np.percentile(v[m], q)), 3) for q in (10, 50, 90)] for k, v in r.items()} | {"ndbi": [round(float(np.nanpercentile(idx["ndbi"][m], q)), 3) for q in (10, 50, 90)]}
        return out
