"""Crop yield prediction using the trained model artifact.

The artifact is produced by machine-learning/yield_prediction/train.py and is
not committed until it has been trained on real data. Without it the API
answers 503 with instructions instead of returning made-up numbers.
"""
from __future__ import annotations

import json
import math
from datetime import date
from functools import lru_cache
from pathlib import Path

import joblib
import pandas as pd

from app.core.config import settings
from app.ml.regions import REGIONS, resolve_region
from app.ml.yield_features import FAOSTAT_ITEMS, SEASON_MONTHS, trend_features
from app.services.crops import get_crop
from app.services.suitability import salinity_yield_potential

MODEL_FILE = "yield_model.joblib"
META_FILE = "yield_model.json"
PALM_FILE = "date_palm_per_tree.json"


@lru_cache(maxsize=2)
def _palm_table(models_dir: Path) -> dict | None:
    """GASTAT kg per fruitful palm by region (machine-learning/yield_prediction/palm_per_tree.py)."""
    path = models_dir / PALM_FILE
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def per_palm(region_name: str, palms: int | None, salinity_factor: float = 1.0) -> dict | None:
    """Dates per fruitful palm in the region (latest GASTAT year) and, with a palm count, production."""
    table = _palm_table(settings.models_dir)
    if not table:
        return None
    reg = table["by_region"].get(region_name)
    level = "region" if reg else "national"
    reg = reg or table["national"]
    q = table["relative_q"]
    kg = reg["kg_per_palm"] * salinity_factor
    out = {
        "kg_per_palm": round(kg, 1),
        "interval_kg": [round(kg * (1 - q), 1), round(kg * (1 + q), 1)],
        "year": reg["year"],
        "level": level,
        "national_kg_per_palm": table["national"]["kg_per_palm"],
        "method": f"GASTAT {reg['year']}: production / fruitful palms in {region_name if level == 'region' else 'Saudi Arabia'}. "
                  f"Same as the latest year, which beat other designs in backtests "
                  f"({table['designs'][table['chosen']]['mean_error_pct']}% mean error by region); interval ±{q:.0%}.",
    }
    if palms:
        t = palms * kg / 1000
        out.update(palms=palms, production_t=round(t, 1), production_interval_t=[round(t * (1 - q), 1), round(t * (1 + q), 1)])
    return out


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
    return {"trained": True, "regions": regions(), **{k: v for k, v in meta.items() if k != "saudi_history"}}


def regions() -> list[dict]:
    return [{"name": n, "name_ar": ar, "zone": z} for n, (ar, z, _, _) in REGIONS.items()]


def supported_crops() -> list[str]:
    return list(FAOSTAT_ITEMS.values())


def predict(
    crop: str,
    lat: float,
    lon: float,
    area_ha: float,
    harvest_year: int | None = None,
    soil_ece: float | None = None,
    region: str | None = None,
    palms: int | None = None,
) -> dict:
    """Expected yield for `crop` in `harvest_year`.

    The model reads the recent Saudi FAOSTAT yield path and predicts the change
    from the latest season. Beyond the season after the latest FAOSTAT year it
    is applied step by step, and the interval widens by sqrt(steps).
    The national forecast is then scaled to the region (chosen, or nearest to
    lat/lon) by GASTAT's latest region/national yield ratio, for crops where
    that ratio beat the national yield in backtests.
    """
    if crop not in SEASON_MONTHS:
        raise KeyError(f"No yield model for '{crop}'. Supported: {', '.join(supported_crops())}")
    model, meta = _load(settings.models_dir)
    profile = get_crop(crop)

    raw = meta["saudi_history"].get(crop)
    if not raw:
        raise KeyError(f"No Saudi FAOSTAT yield history for '{crop}', so the model cannot be applied.")
    hist = {int(y): float(v) for y, v in raw.items()}
    last_year = max(hist)
    harvest_year = harvest_year or date.today().year + 1
    target = max(harvest_year, last_year + 1)

    steps, row = 0, None
    for year in range(last_year + 1, target + 1):
        row = trend_features(hist, year)
        if row is None:
            raise KeyError(f"Not enough recent Saudi yield history for '{crop}'.")
        if crop in meta.get("last_year_fallback_crops", []):
            hist[year] = row["yield_lag1"]  # change model did not beat last year's yield for this crop
        else:
            hist[year] = float(model.predict(pd.DataFrame([row]))[0])
        steps += 1
    national = hist[target]
    region_name, region_how = resolve_region(region, lat, lon)
    ar, zone, *_ = REGIONS[region_name]
    rf = meta.get("regional_factors", {}).get(crop, {}).get(region_name)
    if rf:
        factor = rf["factor"]
        region_note = f"Scaled by {region_name}'s yield relative to the national yield in GASTAT {rf['year']} (× {factor})."
    else:
        factor = 1.0
        region_note = (
            f"No regional scaling for {profile.name_en} in {region_name}: "
            + ("GASTAT's regional figures for this crop did not predict better than the national yield."
               if crop not in meta.get("regional_factors", {}) else "too little of this crop is grown there to estimate a regional level.")
        )
    y_hat = national * factor

    # The crop's own interval width where training recorded one (older models have only the pooled width).
    q = meta["interval"].get("relative_q_by_crop", {}).get(crop, meta["interval"]["relative_q"]) * math.sqrt(steps)
    lo, hi = max(y_hat * (1 - q), 0.0), y_hat * (1 + q)

    salinity_factor = salinity_yield_potential(profile, soil_ece) if soil_ece is not None else 1.0
    adj, adj_lo, adj_hi = y_hat * salinity_factor, lo * salinity_factor, hi * salinity_factor
    test = meta["test_metrics"].get(meta["model_name"])
    palm = per_palm(region_name, palms, salinity_factor) if crop == "date_palm" else None
    production, production_iv = round(adj * area_ha, 1), [round(adj_lo * area_ha, 1), round(adj_hi * area_ha, 1)]
    if palm and palms:
        # A palm count is the farmer's own figure, so production comes from it.
        production, production_iv = palm["production_t"], palm["production_interval_t"]
        palm["yield_t_ha_from_palms"] = round(production / area_ha, 2)

    out = {
        "crop": crop,
        "name_en": profile.name_en,
        "harvest_year": target,
        "yield_t_ha": round(adj, 2),
        "interval_t_ha": [round(adj_lo, 2), round(adj_hi, 2)],
        "interval_coverage": meta["interval"]["nominal_coverage"],
        "production_t": production,
        "production_interval_t": production_iv,
        "production_basis": "palms" if palm and palms else "area",
        "area_ha": area_ha,
        "model_yield_t_ha": round(y_hat, 2),
        "national_yield_t_ha": round(national, 2),
        "region": {"name": region_name, "name_ar": ar, "zone": zone, "chosen_by": region_how, "factor": factor,
                   "factor_year": rf["year"] if rf else None},
        "salinity_adjustment": round(salinity_factor, 3),
        "inputs_used": {
            **{k: round(v, 3) for k, v in row.items()},
            "last_faostat_year": last_year,
            "last_faostat_yield_t_ha": round(float(raw[str(last_year)]), 2),
            "steps_ahead": steps,
        },
        "important_factors": meta.get("feature_importance", [])[:5],
        "model": {
            "name": meta["model_name"],
            "version": meta["version"],
            "test_metrics": test,
            "baseline_test_metrics": meta["test_metrics"].get("baseline_last_year"),
        },
        "caveats": [
            "Trained on FAOSTAT national yields and scaled to the region with GASTAT statistics, so this is a "
            "regional expectation from the recent yield trend, not a measurement of this field. Field yields vary widely with management, "
            "variety, irrigation and soil.",
            f"Forecast {steps} season(s) after the latest FAOSTAT year ({last_year}).",
            region_note,
            "The salinity adjustment uses the Maas-Hoffman response and is applied after the model.",
        ],
    }
    if palm:
        out["per_palm"] = palm
        out["caveats"].append(
            "Date palm: no model beat last season's yield on FAOSTAT's national t/ha series, whose swings come mostly from "
            "revised palm-area figures. Dates per fruitful palm (GASTAT, by region) are much steadier; "
            + ("production here is your palm count × that figure." if palms else "enter your number of fruitful palms to get production from it.")
        )
    return out
