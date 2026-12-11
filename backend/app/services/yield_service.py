"""Crop yield prediction using the trained model artifact.

The artifact is produced by machine-learning/yield_prediction/train.py and is
not committed until it has been trained on real data. Without it the API
answers 503 with instructions instead of returning made-up numbers.
"""
from __future__ import annotations

import json
from datetime import date
from functools import lru_cache
from pathlib import Path

import joblib
import pandas as pd

from app.core.config import settings
from app.ml.yield_features import FAOSTAT_ITEMS, SEASON_MONTHS, feature_row, season_climate
from app.services import weather
from app.services.crops import get_crop
from app.services.suitability import salinity_yield_potential

MODEL_FILE = "yield_model.joblib"
META_FILE = "yield_model.json"


class ModelNotTrained(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _load(models_dir: Path) -> tuple[object, dict]:
    mpath, jpath = models_dir / MODEL_FILE, models_dir / META_FILE
    if not mpath.exists() or not jpath.exists():
        raise ModelNotTrained(
            "The yield model has not been trained yet. Run "
            "`python machine-learning/yield_prediction/train.py` with network access to "
            "FAOSTAT and NASA POWER (see README)."
        )
    return joblib.load(mpath), json.loads(jpath.read_text(encoding="utf-8"))


def model_info() -> dict:
    try:
        _, meta = _load(settings.models_dir)
    except ModelNotTrained as e:
        return {"trained": False, "message": str(e)}
    return {"trained": True, **{k: v for k, v in meta.items() if k != "saudi_history"}}


def supported_crops() -> list[str]:
    return list(FAOSTAT_ITEMS.values())


def predict(
    crop: str,
    lat: float,
    lon: float,
    area_ha: float,
    harvest_year: int | None = None,
    soil_ece: float | None = None,
) -> dict:
    if crop not in SEASON_MONTHS:
        raise KeyError(f"No yield model for '{crop}'. Supported: {', '.join(supported_crops())}")
    model, meta = _load(settings.models_dir)
    profile = get_crop(crop)

    hist = meta["saudi_history"].get(crop)
    if not hist:
        raise KeyError(f"No Saudi FAOSTAT yield history for '{crop}', so the model cannot be applied.")
    years = sorted(int(y) for y in hist)
    last_year = years[-1]
    lag1 = hist[str(last_year)]
    lag3 = sum(hist[str(y)] for y in years[-3:]) / len(years[-3:])

    # Climate: the actual season when it is in NASA POWER, otherwise the mean
    # of the last 10 complete seasons ("typical season").
    harvest_year = harvest_year or date.today().year + 1
    last_complete = date.today().year - 1
    monthly = weather.fetch_monthly(lat, lon, last_complete - 10, last_complete)
    clim = season_climate(monthly, crop, harvest_year) if harvest_year <= last_complete else None
    climate_source = f"NASA POWER, {harvest_year} season"
    if clim is None:
        seasons = [season_climate(monthly, crop, y) for y in range(last_complete - 9, last_complete + 1)]
        seasons = [s for s in seasons if s]
        if not seasons:
            raise weather.WeatherUnavailable("Not enough NASA POWER data to build a season climate.")
        n = len(seasons)
        clim = type(seasons[0])(**{f: sum(getattr(s, f) for s in seasons) / n for f in seasons[0].__dataclass_fields__})
        climate_source = f"NASA POWER typical season (mean of {n} seasons up to {last_complete})"

    # Lags describe the seasons just before the one predicted, so the model sees
    # the season after the latest FAOSTAT year (it cannot know later yields).
    row = feature_row(crop, min(harvest_year, last_year + 1), lag1, lag3, clim)
    X = pd.DataFrame([row])
    y_hat = float(model.predict(X)[0])

    q = meta["interval"]["relative_q"]
    lo, hi = max(y_hat * (1 - q), 0.0), y_hat * (1 + q)

    salinity_factor = salinity_yield_potential(profile, soil_ece) if soil_ece is not None else 1.0
    adj, adj_lo, adj_hi = y_hat * salinity_factor, lo * salinity_factor, hi * salinity_factor

    return {
        "crop": crop,
        "name_en": profile.name_en,
        "harvest_year": harvest_year,
        "yield_t_ha": round(adj, 2),
        "interval_t_ha": [round(adj_lo, 2), round(adj_hi, 2)],
        "interval_coverage": meta["interval"]["nominal_coverage"],
        "production_t": round(adj * area_ha, 1),
        "production_interval_t": [round(adj_lo * area_ha, 1), round(adj_hi * area_ha, 1)],
        "area_ha": area_ha,
        "model_yield_t_ha": round(y_hat, 2),
        "salinity_adjustment": round(salinity_factor, 3),
        "inputs_used": {**{k: (round(v, 2) if isinstance(v, float) else v) for k, v in row.items()}, "climate_source": climate_source, "last_faostat_year": last_year},
        "important_factors": meta.get("feature_importance", [])[:5],
        "model": {"name": meta["model_name"], "version": meta["version"], "test_metrics": meta["test_metrics"].get(meta["model_name"])},
        "caveats": [
            "Trained on FAOSTAT national yields, so this is a regional-level expectation for the "
            "season's climate, not a measurement of this field. Field yields vary widely with "
            "management, variety, irrigation and soil.",
            "The salinity adjustment uses the Maas-Hoffman response and is applied after the model.",
        ],
    }
