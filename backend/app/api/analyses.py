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
from app.ml.regions import REGIONS, nearest_region, region_list, resolve_region
from app.services import elevation as elevation_svc
from app.services import land, region_profiles, salinity_map, weather, yield_service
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


def _history(db: Session, user: User, kind: str):
    return db.scalars(
        select(Analysis).where(Analysis.user_id == user.id, Analysis.kind == kind).order_by(Analysis.created_at.desc()).limit(100)
    ).all()


# ---- crops -----------------------------------------------------------------
@router.get("/crops", tags=["crops"])
def list_crops():
    return [c.as_dict() for c in CROPS.values()]


@router.get("/crops/regions", tags=["crops"])
def crop_regions():
    """Default site conditions (elevation, topsoil) for each of the 13 regions."""
    return {"regions": region_profiles.all_profiles()}


@router.get("/crops/site", tags=["crops"])
def crop_site(latitude: float = Query(..., ge=16, le=32.5), longitude: float = Query(..., ge=34, le=56)):
    """Map-based soil salinity at a point, used to pre-fill the ECe field."""
    region = nearest_region(latitude, longitude)
    sal = salinity_map.point_salinity(latitude, longitude)
    if sal is None:
        prof = region_profiles.profile(region)
        sal = {**(prof["salinity"] or {}), "ece": prof["defaults"]["soil_ece"], "source": prof["sources"]["salinity"]}
    return {"region": region, "salinity": sal}


@router.get("/crops/{key}", tags=["crops"])
def crop_detail(key: str):
    try:
        return get_crop(key).as_dict()
    except KeyError as e:
        raise HTTPException(404, str(e)) from e


def _planting_dates(crop_key: str, today: date | None = None) -> list[date]:
    """The next date of each planting month the crop allows."""
    today = today or date.today()
    out = []
    for month in sorted(get_crop(crop_key).planting_months):
        d = date(today.year, month, 1 if month == 1 else 15)
        out.append(d if d >= today else d.replace(year=today.year + 1))
    return sorted(out)


def recommend_for(body: RecommendIn) -> tuple[dict, str]:
    """Run the recommender for one request; returns (output, region name)."""
    keys = body.crops or list(CROPS)
    unknown = [k for k in keys if k not in CROPS]
    if unknown:
        raise HTTPException(422, f"Unknown crops: {', '.join(unknown)}")
    try:
        region, region_how = resolve_region(body.region, body.latitude, body.longitude)
    except KeyError as e:
        raise HTTPException(422, str(e)) from e
    prof = region_profiles.profile(region)
    defaults = prof["defaults"]
    from_region = [k for k in ("soil_ph", "soil_texture", "soil_ece") if getattr(body, k) is None]
    soil_ph = body.soil_ph if body.soil_ph is not None else defaults["soil_ph"]
    salinity_source = "user input"
    soil_ece = body.soil_ece
    if soil_ece is None:
        point_sal = salinity_map.point_salinity(body.latitude, body.longitude)
        if point_sal is not None:
            soil_ece, salinity_source = point_sal["ece"], point_sal["source"]
        else:
            soil_ece, salinity_source = defaults["soil_ece"], prof["sources"]["salinity"]
    if salinity_source != prof["sources"]["salinity"] and "soil_ece" in from_region:
        from_region.remove("soil_ece")  # came from the map at the point, not the regional default
    soil_texture = body.soil_texture or defaults["soil_texture"]
    point_elev = elevation_svc.point_elevation(round(body.latitude, 4), round(body.longitude, 4))
    elevation = point_elev if point_elev is not None else prof["elevation_m"]
    elevation_source = "Copernicus DEM at the map point" if point_elev is not None else f"Copernicus DEM, {prof['site']['label']} (regional site)"
    eff = IRRIGATION_EFFICIENCY[body.irrigation]

    climate_source = "user input"
    temp_correction = 0.0
    try:
        typical, climate_source = _typical_weather(body.latitude, body.longitude)
        start, end = weather.climate_years()
        grid_elev = weather.grid_elevation(body.latitude, body.longitude, start, end)
        temp_correction = round(elevation_svc.lapse_correction_c(elevation, grid_elev), 1)
        if temp_correction:
            typical = weather.shift_temperature(typical, temp_correction)
            climate_source += f", temperatures {temp_correction:+.1f} °C for the site being {abs(elevation - grid_elev):.0f} m {'above' if elevation > grid_elev else 'below'} the grid-cell average"
    except HTTPException:
        if body.season_temp_c is None:
            raise
        typical = None

    results = []
    for k in keys:
        crop = CROPS[k]
        best = None
        for planting in _planting_dates(k):
            water_need = None
            temp = body.season_temp_c
            if typical:
                season = weather.season_from_typical_year(typical, planting, sum(crop.stage_days))
                budget = crop_water_budget(crop, season, planting, body.latitude, elevation, eff)
                water_need = budget.gross_irrigation_m3_per_ha
                if temp is None:
                    temp = sum((w.t_max + w.t_min) / 2 for w in season) / len(season)
            site = SiteConditions(
                soil_ph=soil_ph,
                soil_ece=soil_ece,
                season_temp_c=temp,
                soil_texture=soil_texture,
                water_available_m3_ha=body.water_available_m3_ha,
            )
            r = recommend(site, {k: water_need} if water_need else {}, [k])[0]
            r["season_temp_c"] = round(temp, 1)
            r["planting_date"] = planting.isoformat()
            # Best score; on a tie the lower water need, then the earlier date.
            if best is None or (r["score"], -(water_need or 0)) > (best["score"], -(best["water_need_m3_ha"] or 0)):
                best = r
        results.append(best)
    results.sort(key=lambda r: r["score"], reverse=True)

    out = {
        "results": results,
        "region": {**prof, "chosen_by": region_how},
        "site_used": {
            "soil_ph": soil_ph, "soil_ece": soil_ece, "soil_texture": soil_texture, "salinity_source": salinity_source,
            "elevation_m": elevation, "elevation_source": elevation_source, "temperature_correction_c": temp_correction,
            "from_region_defaults": from_region,
        },
        "climate_source": climate_source,
        "irrigation_efficiency": eff,
        "advice": SOIL_TEST_ADVICE,
        "method": "Rule-based suitability: FAO-56 water need, Maas-Hoffman salinity response, ECOCROP-style temperature and pH ranges. Each crop is scored at every planting month it allows and the best month is shown.",
    }
    return out, region


@router.post("/crops/recommend", tags=["crops"])
def crop_recommend(body: RecommendIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    out, region = recommend_for(body)
    results = out["results"]
    if body.save:
        a = save_analysis(db, user, "recommendation", f"Crop recommendation, {region} ({results[0]['name_en']} first)", body, out, "rules-v2")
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
    elevation = body.elevation_m
    if elevation is None:
        # Height matters for the psychrometric constant; Abha (2,200 m) is not Buraydah (650 m).
        elevation = elevation_svc.point_elevation(round(body.latitude, 4), round(body.longitude, 4))
    if elevation is None:
        elevation = region_profiles.profile(nearest_region(body.latitude, body.longitude))["elevation_m"]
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
        out = yield_service.predict(body.crop, body.latitude, body.longitude, body.area_ha, body.harvest_year, body.soil_ece, body.region, body.palms)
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
        out = land.analyse_point(body.latitude, body.longitude, start, end, body.half_size_m, body.max_cloud, region)
    except land.LandUnavailable as e:
        raise HTTPException(503, str(e)) from e
    ar, zone, _, _ = REGIONS[region]
    out["region"] = {"name": region, "name_ar": ar, "zone": zone, "how": how}
    if body.save:
        # Keep the small class-map PNG for the PDF report; drop it if unusually large.
        png = out["overlay"]["png"]
        stored = {**out, "overlay": {"bounds": out["overlay"]["bounds"], **({"png": png} if len(png) <= 200_000 else {})}}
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

