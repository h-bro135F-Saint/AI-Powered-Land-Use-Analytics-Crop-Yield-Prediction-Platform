"""Rule-based crop suitability and recommendation.

This is a transparent, knowledge-based scorer, not a trained classifier. A
trained recommender needs labelled Saudi field records (which crop did well
where), which open data does not provide yet. See docs/models.md.

Each factor gives a 0-1 score, and the overall score is their weighted
geometric mean scaled to 0-100, so one very poor factor pulls the total down
(the "law of the minimum" idea used in FAO land evaluation).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from app.services.crops import CROPS, CropProfile

WEIGHTS = {"salinity": 1.0, "temperature": 1.0, "ph": 0.7, "water": 1.0, "texture": 0.4}

SUITABILITY_BANDS = [
    (80, "Highly Suitable"),
    (60, "Suitable"),
    (40, "Moderately Suitable"),
    (20, "Low Suitability"),
    (0, "Unsuitable"),
]

# How well each soil texture class suits each crop category (0-1). Sandy soils
# dominate Al-Qassim; vegetables and cereals do fine on them under drip/pivot
# with fertigation, so penalties are mild.
TEXTURE_FIT = {
    "sand": {"cereal": 0.7, "vegetable": 0.7, "forage": 0.7, "tree": 0.9},
    "loamy_sand": {"cereal": 0.8, "vegetable": 0.85, "forage": 0.8, "tree": 0.95},
    "sandy_loam": {"cereal": 0.95, "vegetable": 1.0, "forage": 0.95, "tree": 1.0},
    "loam": {"cereal": 1.0, "vegetable": 1.0, "forage": 1.0, "tree": 1.0},
    "clay_loam": {"cereal": 0.95, "vegetable": 0.8, "forage": 0.9, "tree": 0.9},
    "clay": {"cereal": 0.8, "vegetable": 0.6, "forage": 0.8, "tree": 0.75},
}


def band(score: float) -> str:
    for lower, label in SUITABILITY_BANDS:
        if score >= lower:
            return label
    return "Unsuitable"


def _range_score(value: float, opt: tuple[float, float], absolute: tuple[float, float]) -> float:
    """1 inside the optimal range, falling linearly to 0 at the absolute limits."""
    lo, hi = opt
    alo, ahi = absolute
    if lo <= value <= hi:
        return 1.0
    if value < lo:
        return max(0.0, (value - alo) / (lo - alo)) if lo > alo else 0.0
    return max(0.0, (ahi - value) / (ahi - hi)) if ahi > hi else 0.0


def salinity_yield_potential(crop: CropProfile, ece: float) -> float:
    """Relative yield (0-1) from soil salinity, Maas & Hoffman: Y = 100 - b(ECe - a)."""
    if ece <= crop.ece_threshold:
        return 1.0
    return max(0.0, 1 - crop.ece_slope * (ece - crop.ece_threshold) / 100)


@dataclass
class SiteConditions:
    soil_ph: float
    soil_ece: float  # dS/m, saturated paste extract
    season_temp_c: float  # mean temperature over the crop's season
    soil_texture: str = "sandy_loam"
    # Water the farm can supply over a season, m³/ha. None = not limiting / unknown.
    water_available_m3_ha: float | None = None
    nitrogen: float | None = None
    phosphorus: float | None = None
    potassium: float | None = None


def score_crop(
    crop: CropProfile, site: SiteConditions, water_need_m3_ha: float | None = None
) -> dict:
    factors: dict[str, float] = {
        "salinity": salinity_yield_potential(crop, site.soil_ece),
        "temperature": _range_score(site.season_temp_c, crop.temp_opt, crop.temp_abs),
        "ph": _range_score(site.soil_ph, crop.ph_opt, crop.ph_abs),
        "texture": TEXTURE_FIT.get(site.soil_texture, TEXTURE_FIT["sandy_loam"])[crop.category],
    }
    if site.water_available_m3_ha is not None and water_need_m3_ha:
        factors["water"] = min(1.0, site.water_available_m3_ha / water_need_m3_ha)

    eps = 1e-3
    wsum = sum(WEIGHTS[k] for k in factors)
    log_mean = sum(WEIGHTS[k] * math.log(max(v, eps)) for k, v in factors.items()) / wsum
    score = round(100 * math.exp(log_mean), 1)
    if min(factors.values()) <= 0:
        score = 0.0

    limitations = []
    if factors["salinity"] < 0.9:
        limitations.append(
            f"Soil salinity {site.soil_ece:g} dS/m is above the {crop.name_en} threshold "
            f"({crop.ece_threshold:g} dS/m): expected yield loss about "
            f"{round(100 * (1 - factors['salinity']))}%."
        )
    if factors["temperature"] < 0.8:
        limitations.append(
            f"Season mean temperature {site.season_temp_c:g} °C is outside the optimal "
            f"{crop.temp_opt[0]:g}-{crop.temp_opt[1]:g} °C."
        )
    if factors["ph"] < 0.8:
        limitations.append(
            f"Soil pH {site.soil_ph:g} is outside the optimal {crop.ph_opt[0]:g}-{crop.ph_opt[1]:g}."
        )
    if factors.get("water", 1.0) < 0.9:
        limitations.append(
            "Available water covers only about "
            f"{round(100 * factors['water'])}% of the estimated seasonal irrigation need."
        )

    return {
        "crop": crop.key,
        "name_en": crop.name_en,
        "name_ar": crop.name_ar,
        "score": score,
        "class": band(score),
        "factors": {k: round(v, 3) for k, v in factors.items()},
        "water_need_m3_ha": round(water_need_m3_ha) if water_need_m3_ha else None,
        "limitations": limitations,
        "notes": list(crop.notes),
    }


def recommend(
    site: SiteConditions,
    water_needs: dict[str, float] | None = None,
    crops: list[str] | None = None,
) -> list[dict]:
    keys = crops or list(CROPS)
    water_needs = water_needs or {}
    results = [score_crop(CROPS[k], site, water_needs.get(k)) for k in keys]
    return sorted(results, key=lambda r: r["score"], reverse=True)


SOIL_TEST_ADVICE = [
    "Confirm salinity (ECe) and pH with a laboratory soil test; these drive most of the score.",
    "Test irrigation water EC and sodium (SAR): saline water raises soil salinity over time.",
    "N, P and K are recorded but do not change the score: deficiencies are corrected with fertiliser.",
]
