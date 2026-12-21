"""TEMPORARY launch check, mounted only on Vercel preview deployments.

Seeds the demo accounts and drives every feature end to end through the real
app (database, NASA POWER, Sentinel-2, models, reports). Removed before merge.
"""
import os
import time

from fastapi import APIRouter, HTTPException, Query
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.security import hash_password
from app.database.session import SessionLocal
from app.models import Farm, User

router = APIRouter(prefix="/api/_launch", include_in_schema=False)

DEMO_PASSWORD = "TerraDemo2026"
DEMO = {
    "farmer": {
        "email": "demo.farmer@terrayeld.app",
        "full_name": "Demo Farmer",
        "role": "farmer",
        "farms": [
            ("Al-Khabra wheat farm", "Qassim", 50, 26.22, 43.62),
            ("Wadi Al-Dawasir alfalfa farm", "Riyadh", 120, 20.45, 44.95),
            ("Qassim potato farm", "Qassim", 35, 26.24, 43.65),
        ],
    },
    "consultant": {
        "email": "demo.consultant@terrayeld.app",
        "full_name": "Demo Consultant",
        "role": "consultant",
        "farms": [
            ("Al-Ahsa palm grove", "Eastern Province", 20, 25.42, 49.62),
            ("Jazan sorghum plots", "Jazan", 15, 17.00, 42.75),
            ("Qatif vegetable farm", "Eastern Province", 8, 26.55, 49.98),
        ],
    },
}


def _guard():
    if os.environ.get("VERCEL_ENV") != "preview":
        raise HTTPException(404)


def _client(who: str) -> tuple[TestClient, dict, list]:
    from app.main import app

    c = TestClient(app)
    r = c.post("/api/auth/login", json={"email": DEMO[who]["email"], "password": DEMO_PASSWORD})
    if r.status_code != 200:
        raise HTTPException(409, f"login failed for {who}: {r.status_code} {r.text[:200]}; run step=seed first")
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    farms = c.get("/api/farms", headers=h).json()
    return c, h, farms


def _call(c, method, url, h, **kw):
    t = time.monotonic()
    r = c.request(method, url, headers=h, **kw)
    out = {"url": url, "status": r.status_code, "s": round(time.monotonic() - t, 2)}
    ctype = r.headers.get("content-type", "")
    if "json" in ctype:
        try:
            j = r.json()
            if isinstance(j, dict):
                j = {k: v for k, v in j.items() if k not in ("daily", "overlay", "caveats", "method", "advice", "regions")}
                if isinstance(j.get("results"), list):
                    j["results"] = [{k: x.get(k) for k in ("key", "score", "class", "planting_date", "water_need_m3_ha")} for x in j["results"]]
            out["json"] = j
        except ValueError:
            out["text"] = r.text[:300]
    else:
        out["bytes"] = len(r.content)
        out["ctype"] = ctype
        out["head"] = r.content[:5].decode("latin1")
    return out


@router.get("")
def launch(step: str = Query(...), who: str = "farmer", i: int = 0, pts: str = ""):
    _guard()
    if step == "probe":
        from datetime import date, timedelta
        from app.services import land

        res = []
        for p in pts.split(";"):
            lat, lon = map(float, p.split(","))
            try:
                o = land.analyse_point(lat, lon, date.today() - timedelta(days=60), date.today(), 1000, 20, None)
                res.append((p, {c["class"]: c["share"] for c in o["classes"]}))
            except Exception as e:  # noqa: BLE001
                res.append((p, str(e)[:100]))
        return res
    if step == "reseed":
        from app.models import Analysis

        with SessionLocal() as db:
            for d in DEMO.values():
                u = db.scalar(select(User).where(User.email == d["email"]))
                farms = db.scalars(select(Farm).where(Farm.user_id == u.id).order_by(Farm.id)).all()
                for f, (name, region, area, lat, lon) in zip(farms, d["farms"]):
                    f.farm_name, f.location_name, f.area_hectares, f.latitude, f.longitude = name, region, area, lat, lon
                for a in db.scalars(select(Analysis).where(Analysis.user_id == u.id)):
                    db.delete(a)
            db.commit()
        return {"ok": True}
    if step == "seed":
        made = []
        with SessionLocal() as db:
            for d in DEMO.values():
                u = db.scalar(select(User).where(User.email == d["email"]))
                if not u:
                    u = User(email=d["email"], full_name=d["full_name"], role=d["role"], password_hash=hash_password(DEMO_PASSWORD))
                    db.add(u)
                    db.flush()
                    made.append(d["email"])
                have = {f.farm_name for f in db.scalars(select(Farm).where(Farm.user_id == u.id))}
                for name, region, area, lat, lon in d["farms"]:
                    if name not in have:
                        db.add(Farm(user_id=u.id, farm_name=name, location_name=region, area_hectares=area, latitude=lat, longitude=lon))
            db.commit()
        return {"created_users": made}

    c, h, farms = _client(who)
    f = farms[i] if farms else None
    loc = {"latitude": f["latitude"], "longitude": f["longitude"], "farm_id": f["id"]} if f else {}

    if step == "farms":
        return {"farms": farms}
    if step == "water":
        crop = {0: "wheat", 1: "alfalfa", 2: "potato"}.get(i, "date_palm") if who == "farmer" else {0: "date_palm", 1: "sorghum", 2: "tomato"}[i]
        md = {"wheat": "11-15", "alfalfa": "10-01", "potato": "01-15", "date_palm": "03-01", "sorghum": "07-01", "tomato": "10-01"}[crop]
        irr = {"wheat": "center_pivot", "alfalfa": "center_pivot", "potato": "center_pivot"}.get(crop, "drip")
        past = _call(c, "POST", "/api/water/estimate", h, json={**loc, "crop": crop, "planting_date": f"2024-{md}", "irrigation": irr, "area_ha": f["area_hectares"], "save": False})
        nxt = _call(c, "POST", "/api/water/estimate", h, json={**loc, "crop": crop, "planting_date": f"2027-{md}", "irrigation": irr, "area_ha": f["area_hectares"]})
        for r in (past, nxt):
            j = r.get("json", {})
            r["json"] = {k: j.get(k) for k in ("weather_source", "season_days", "seasonal_et0_mm", "seasonal_etc_mm", "net_irrigation_mm", "gross_irrigation_m3_per_ha", "gross_irrigation_m3_total", "peak_daily_etc_mm", "detail")}
        return {"farm": f["farm_name"], "observed": past, "typical_saved": nxt}
    if step == "land":
        return {"farm": f["farm_name"], "r": _call(c, "POST", "/api/land/analyze", h, json={**loc, "half_size_m": 1000})}
    if step == "crops":
        return {"farm": f["farm_name"], "r": _call(c, "POST", "/api/crops/recommend", h, json=loc)}
    if step == "yield":
        crop = {"farmer": ["wheat", "barley", "potato"], "consultant": ["date_palm", "onion", "tomato"]}[who][i]
        return {"farm": f["farm_name"], "r": _call(c, "POST", "/api/yield/predict", h, json={**loc, "crop": crop, "area_ha": f["area_hectares"]})}
    if step == "reports":
        items = c.get("/api/analyses", headers=h).json()
        out = {"analyses": [(a["id"], a["kind"], a["title"]) for a in items], "pdf": []}
        seen = set()
        for a in items:
            if a["kind"] in seen:
                continue
            seen.add(a["kind"])
            for lang in ("en", "ar"):
                out["pdf"].append(_call(c, "GET", f"/api/reports/{a['id']}/pdf?lang={lang}", h))
        out["excel"] = _call(c, "POST", "/api/reports/excel", h, json={"analysis_ids": [a["id"] for a in items][:50], "lang": "ar"})
        out["regions_pdf"] = _call(c, "GET", "/api/reports/regions/pdf?lang=en", h)
        out["dashboard"] = _call(c, "GET", "/api/dashboard/summary", h)
        return out
    if step == "edges":
        return {
            "no_token": _call(c, "GET", "/api/farms", {}),
            "outside_saudi": _call(c, "POST", "/api/water/estimate", h, json={"latitude": 30.0, "longitude": 31.2, "crop": "wheat", "planting_date": "2025-11-15"}),
            "bad_crop": _call(c, "POST", "/api/water/estimate", h, json={**loc, "crop": "banana", "planting_date": "2025-11-15"}),
            "bad_dates": _call(c, "POST", "/api/land/analyze", h, json={**loc, "start": "2026-05-01", "end": "2026-04-01"}),
            "bad_region": _call(c, "POST", "/api/land/analyze", h, json={**loc, "region": "Atlantis"}),
            "other_users_analysis": _call(c, "GET", "/api/analyses/1", h),
            "health": _call(c, "GET", "/api/health?db=true&models=true", {}),
            "yield_model": _call(c, "GET", "/api/yield/model", {}),
        }
    raise HTTPException(422, "unknown step")
