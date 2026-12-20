"""Crop recommendation, water, yield, land and weather endpoints."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import current_user, own_analysis, save_analysis
from app.core.config import settings
from app.database.session import get_db
from app.models import Analysis, User
from app.schemas import AnalysisOut, AnalysisSummary, LandIn, RecommendIn, WaterIn, YieldIn
from app.ml.regions import REGIONS, region_list, resolve_region
from app.services import land, weather, yield_service
from app.services.crops import CROPS, get_crop
from app.services.suitability import SOIL_TEST_ADVICE, SiteConditions, recommend
from app.services.water import IRRIGATION_EFFICIENCY, crop_water_budget

router = APIRouter(prefix="/api", tags=["analysis"])


def _unavailable(e: Exception):
    raise HTTPException(503, str(e))


def _typical_weather(lat: float, lon: float):
    start, end = weather.climate_years()
    try:
        days = weather.history(lat, lon, start, end)
    except weather.WeatherUnavailable as e:
        _unavailable(e)
    return weather.typical_year(days), f"NASA POWER daily typical year {start.year}-{end.year}"


def _next_planting(crop_key: str, today: date | None = None) -> date:
    today = today or date.today()
    m = sorted(get_crop(crop_key).planting_months)[0]
    for year in (today.year, today.year + 1):
        for month in sorted(get_crop(crop_key).planting_months):
            d = date(year, month, 15 if month != 1 else 1)
            if d >= today:
                return d
    return date(today.year + 1, m, 15)


def _history(db: Session, user: User, kind: str):
    return db.scalars(
        select(Analysis).where(Analysis.user_id == user.id, Analysis.kind == kind).order_by(Analysis.created_at.desc()).limit(100)
    ).all()


# ---- crops -----------------------------------------------------------------
@router.get("/crops", tags=["crops"])
def list_crops():
    return [c.as_dict() for c in CROPS.values()]


@router.get("/crops/{key}", tags=["crops"])
def crop_detail(key: str):
    try:
        return get_crop(key).as_dict()
    except KeyError as e:
        raise HTTPException(404, str(e)) from e


@router.post("/crops/recommend", tags=["crops"])
def crop_recommend(body: RecommendIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    keys = body.crops or list(CROPS)
    unknown = [k for k in keys if k not in CROPS]
    if unknown:
        raise HTTPException(422, f"Unknown crops: {', '.join(unknown)}")
    eff = IRRIGATION_EFFICIENCY[body.irrigation]

    water_needs: dict[str, float] = {}
    season_temps: dict[str, float] = {}
    climate_source = "user input"
    try:
        typical, climate_source = _typical_weather(body.latitude, body.longitude)
    except HTTPException:
        if body.season_temp_c is None:
            raise
        typical = None
    if typical:
        for k in keys:
            crop = CROPS[k]
            planting = _next_planting(k)
            season = weather.season_from_typical_year(typical, planting, sum(crop.stage_days))
            budget = crop_water_budget(crop, season, planting, body.latitude, settings.pilot_elevation_m, eff)
            water_needs[k] = budget.gross_irrigation_m3_per_ha
            season_temps[k] = sum((w.t_max + w.t_min) / 2 for w in season) / len(season)

    results = []
    for k in keys:
        site = SiteConditions(
            soil_ph=body.soil_ph,
            soil_ece=body.soil_ece,
            season_temp_c=body.season_temp_c if body.season_temp_c is not None else season_temps[k],
            soil_texture=body.soil_texture,
            water_available_m3_ha=body.water_available_m3_ha,
        )
        r = recommend(site, water_needs, [k])[0]
        r["season_temp_c"] = round(site.season_temp_c, 1)
        r["planting_date"] = _next_planting(k).isoformat()
        results.append(r)
    results.sort(key=lambda r: r["score"], reverse=True)

    out = {
        "results": results,
        "climate_source": climate_source,
        "irrigation_efficiency": eff,
        "advice": SOIL_TEST_ADVICE,
        "method": "Rule-based suitability: FAO-56 water need, Maas-Hoffman salinity response, ECOCROP-style temperature and pH ranges.",
    }
    if body.save:
        a = save_analysis(db, user, "recommendation", f"Crop recommendation ({results[0]['name_en']} first)", body, out, "rules-v1")
        out["analysis_id"] = a.id
    return out


# ---- water -----------------------------------------------------------------
@router.post("/water/estimate", tags=["water"])
def water_estimate(body: WaterIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        crop = get_crop(body.crop)
    except KeyError as e:
        raise HTTPException(422, str(e)) from e
    n_days = sum(crop.stage_days)
    elevation = body.elevation_m if body.elevation_m is not None else settings.pilot_elevation_m
    season_end = body.planting_date + timedelta(days=n_days - 1)
    last_available = date.today() - timedelta(days=7)  # NASA POWER lags by a few days
    try:
        if season_end <= last_available:
            days = weather.history(body.latitude, body.longitude, body.planting_date, season_end)
            source = "NASA POWER observed season"
        else:
            typical, source = _typical_weather(body.latitude, body.longitude)
            days = weather.season_from_typical_year(typical, body.planting_date, n_days)
        budget = crop_water_budget(
            crop, days, body.planting_date, body.latitude, elevation, IRRIGATION_EFFICIENCY[body.irrigation], body.area_ha
        )
    except weather.WeatherUnavailable as e:
        raise HTTPException(503, str(e)) from e
    except ValueError as e:
        raise HTTPException(422, f"Incomplete weather record: {e}") from e

    out = {
        "crop": crop.key,
        "crop_name": crop.name_en,
        "planting_date": body.planting_date.isoformat(),
        "season_days": n_days,
        "weather_source": source,
        **budget.__dict__,
        "caveats": [
            "ET0 from FAO-56 Penman-Monteith on gridded NASA POWER weather; on-farm stations are more accurate.",
            "Gross irrigation assumes a typical application efficiency for the method and no leaching requirement. "
            "Saline water needs extra water for leaching.",
        ],
        "method": "FAO-56 Penman-Monteith ET0, single crop coefficient (ETc = Kc × ET0).",
    }
    if body.save:
        a = save_analysis(db, user, "water", f"Water need: {crop.name_en} from {body.planting_date}", body, out, "fao56")
        out["analysis_id"] = a.id
    return out


@router.get("/water/history", response_model=list[AnalysisSummary], tags=["water"])
def water_history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _history(db, user, "water")


# ---- yield -----------------------------------------------------------------
@router.get("/yield/model", tags=["yield"])
def yield_model():
    return yield_service.model_info()


@router.post("/yield/predict", tags=["yield"])
def yield_predict(body: YieldIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        out = yield_service.predict(body.crop, body.latitude, body.longitude, body.area_ha, body.harvest_year, body.soil_ece, body.region)
    except yield_service.ModelNotTrained as e:
        raise HTTPException(503, str(e)) from e
    except weather.WeatherUnavailable as e:
        raise HTTPException(503, str(e)) from e
    except KeyError as e:
        raise HTTPException(422, str(e.args[0])) from e
    if body.save:
        a = save_analysis(db, user, "yield", f"Yield: {out['name_en']}, {body.area_ha} ha, {out['region']['name']}", body, out, out["model"]["version"])
        out["analysis_id"] = a.id
    return out


@router.get("/yield/history", response_model=list[AnalysisSummary], tags=["yield"])
def yield_history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _history(db, user, "yield")


@router.get("/yield/{analysis_id}", response_model=AnalysisOut, tags=["yield"])
def yield_get(analysis_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return own_analysis(db, user, analysis_id, "yield")


# ---- land ------------------------------------------------------------------
@router.get("/land/regions", tags=["land"])
def land_regions():
    """The 13 Saudi regions with a representative site to centre the map on."""
    return {"regions": region_list()}


@router.post("/land/analyze", tags=["land"])
def land_analyze(body: LandIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    end = body.end or date.today()
    start = body.start or end - timedelta(days=60)
    if start >= end:
        raise HTTPException(422, "start must be before end")
    try:
        region, how = resolve_region(body.region, body.latitude, body.longitude)
    except KeyError as e:
        raise HTTPException(422, str(e.args[0])) from e
    try:
        out = land.analyse_point(body.latitude, body.longitude, start, end, body.half_size_m, body.max_cloud)
    except land.LandUnavailable as e:
        raise HTTPException(503, str(e)) from e
    ar, zone, _, _ = REGIONS[region]
    out["region"] = {"name": region, "name_ar": ar, "zone": zone, "how": how}
    if body.save:
        stored = {**out, "overlay": {"bounds": out["overlay"]["bounds"]}}  # keep the PNG out of the database
        a = save_analysis(db, user, "land", f"Land analysis {region} {body.latitude:.3f}, {body.longitude:.3f}", body, stored, land.model_version())
        out["analysis_id"] = a.id
    return out


@router.get("/land/history", response_model=list[AnalysisSummary], tags=["land"])
def land_history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _history(db, user, "land")


@router.get("/land/{analysis_id}", response_model=AnalysisOut, tags=["land"])
def land_get(analysis_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return own_analysis(db, user, analysis_id, "land")


# ---- weather ---------------------------------------------------------------
@router.get("/weather/historical", tags=["weather"])
def weather_historical(
    start: date,
    end: date,
    latitude: float = Query(settings.pilot_lat, ge=-90, le=90),
    longitude: float = Query(settings.pilot_lon, ge=-180, le=180),
):
    if (end - start).days > 366 * 2 or end < start:
        raise HTTPException(422, "Choose a range of up to two years")
    try:
        days = weather.history(latitude, longitude, start, end)
    except weather.WeatherUnavailable as e:
        raise HTTPException(503, str(e)) from e
    return {"source": "NASA POWER", "days": [w.__dict__ | {"day": w.day.isoformat()} for w in days]}


@router.get("/weather/climatology", tags=["weather"])
def weather_climatology(
    latitude: float = Query(settings.pilot_lat, ge=-90, le=90),
    longitude: float = Query(settings.pilot_lon, ge=-180, le=180),
):
    start, end = weather.climate_years()
    try:
        days = weather.history(latitude, longitude, start, end)
    except weather.WeatherUnavailable as e:
        raise HTTPException(503, str(e)) from e
    return {"source": f"NASA POWER {start.year}-{end.year}", "months": weather.monthly_normals(days)}


@router.get("/weather/current", tags=["weather"])
@router.get("/weather/forecast", tags=["weather"])
def weather_not_available():
    raise HTTPException(501, "Current conditions and forecasts need a forecast provider, which the MVP does not include yet. NASA POWER covers history only.")


# ---- shared ----------------------------------------------------------------
@router.get("/analyses", response_model=list[AnalysisSummary], tags=["reports"])
def list_analyses(kind: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(Analysis).where(Analysis.user_id == user.id)
    if kind:
        q = q.where(Analysis.kind == kind)
    return db.scalars(q.order_by(Analysis.created_at.desc()).limit(200)).all()


@router.get("/analyses/{analysis_id}", response_model=AnalysisOut, tags=["reports"])
def get_analysis(analysis_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return own_analysis(db, user, analysis_id)


@router.delete("/analyses/{analysis_id}", status_code=204, tags=["reports"])
def delete_analysis(analysis_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = own_analysis(db, user, analysis_id)
    db.delete(a)
    db.commit()
