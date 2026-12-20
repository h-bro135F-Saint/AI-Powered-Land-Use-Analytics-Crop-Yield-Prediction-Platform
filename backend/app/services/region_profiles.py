"""Default site conditions for each Saudi region's representative farming area.

The Crops page lets a user pick a region instead of typing every soil value.
Each region's representative site (``app.ml.regions.REGION_SITES``) gets:

* ``elevation_m``: median of the Copernicus GLO-30 DEM in a ~4 km box around
  the site (AWS open data, copernicus-dem-30m). Elevation feeds the FAO-56
  psychrometric constant, so Abha and Al-Baha (over 2,000 m) get a different
  water budget from Jazan (near sea level).
* ``soil``: topsoil (0-30 cm, depth-weighted) pH in water and sand/silt/clay
  from ISRIC SoilGrids 2.0 (250 m), averaged over the site and up to 4 points
  ~6 km around it (SoilGrids leaves towns empty), with the USDA texture class
  mapped onto the six classes the scorer knows. ``None`` until fetched; the API then falls back
  to generic defaults and says so.

Climate is not stored here: the recommender reads NASA POWER at the site for
every request, so temperatures and water need already differ by region.

Soil salinity (ECe) has no open, field-validated regional map, so it stays a
user input with a generic default. A lab test beats any regional default.

Regenerate with ``machine-learning/crop_recommendation/build_region_profiles.py``.
"""
from __future__ import annotations

GENERIC_SOIL = {"ph": 7.8, "texture": "sandy_loam", "ece": 4.0}

# Built 2026-12-20 by build_region_profiles.py. soil: pH, sand/silt/clay %, texture,
# and how many of the 5 SoilGrids points had data (towns are masked).
# SoilGrids rests on few soil profiles in Arabia and tends to smooth desert
# sands toward loams, so treat texture as a starting point, not a survey.
REGION_PROFILES: dict[str, dict] = {
    "Riyadh": {"elevation_m": 433, "soil": {"ph": 7.9, "sand": 42, "silt": 33, "clay": 26, "texture": "loam", "points": 3}},
    "Qassim": {"elevation_m": 608, "soil": {"ph": 7.9, "sand": 36, "silt": 34, "clay": 30, "texture": "clay_loam", "points": 2}},
    "Eastern Province": {"elevation_m": 146, "soil": {"ph": 8.0, "sand": 53, "silt": 25, "clay": 22, "texture": "clay_loam", "points": 2}},
    "Makkah": {"elevation_m": 1675, "soil": {"ph": 8.1, "sand": 51, "silt": 27, "clay": 23, "texture": "clay_loam", "points": 4}},
    "Madinah": {"elevation_m": 609, "soil": {"ph": 8.1, "sand": 49, "silt": 32, "clay": 19, "texture": "loam", "points": 4}},
    "Tabuk": {"elevation_m": 765, "soil": {"ph": 8.1, "sand": 43, "silt": 27, "clay": 30, "texture": "clay_loam", "points": 5}},
    "Hail": {"elevation_m": 999, "soil": {"ph": 7.9, "sand": 39, "silt": 29, "clay": 32, "texture": "clay_loam", "points": 4}},
    "Al-Jouf": {"elevation_m": 559, "soil": {"ph": 8.0, "sand": 41, "silt": 29, "clay": 30, "texture": "clay_loam", "points": 4}},
    "Northern Borders": {"elevation_m": 538, "soil": {"ph": 8.0, "sand": 32, "silt": 37, "clay": 31, "texture": "clay_loam", "points": 4}},
    "Asir": {"elevation_m": 2231, "soil": {"ph": 8.0, "sand": 47, "silt": 28, "clay": 25, "texture": "loam", "points": 4}},
    "Jazan": {"elevation_m": 34, "soil": {"ph": 8.1, "sand": 45, "silt": 33, "clay": 22, "texture": "loam", "points": 5}},
    "Najran": {"elevation_m": 1307, "soil": {"ph": 8.2, "sand": 45, "silt": 35, "clay": 20, "texture": "loam", "points": 3}},
    "Al-Baha": {"elevation_m": 2152, "soil": {"ph": 7.8, "sand": 49, "silt": 26, "clay": 25, "texture": "clay_loam", "points": 5}},
}

SOURCES = {
    "elevation": "Copernicus GLO-30 DEM (median within ~4 km of the regional site)",
    "soil": "ISRIC SoilGrids 2.0, 0-30 cm depth-weighted, mean of valid points within ~6 km of the regional site",
    "climate": "NASA POWER daily, typical year at the site",
}


def usda_texture(sand: float, silt: float, clay: float) -> str:
    """USDA texture class (percentages) collapsed onto the scorer's six classes.

    Silt and silt loam count as loam; sandy clay loam and silty clay loam as
    clay loam; sandy clay and silty clay as clay.
    """
    if silt + 1.5 * clay < 15:
        return "sand"
    if silt + 2 * clay < 30:
        return "loamy_sand"
    if clay >= 35 and sand > 45:
        return "clay"  # sandy clay
    if clay >= 40:
        return "clay"  # clay, silty clay
    if clay >= 27 or (clay >= 20 and silt < 28 and sand > 45):
        return "clay_loam"  # clay loam, silty clay loam, sandy clay loam
    if (clay < 7 and silt < 50) or (clay < 20 and sand > 52):
        return "sandy_loam"
    return "loam"  # loam, silt loam, silt


def profile(region: str) -> dict:
    """Region defaults with sources, as returned by the API."""
    from app.ml.regions import REGION_SITES, REGIONS

    ar, zone, _, _ = REGIONS[region]
    label, lat, lon = REGION_SITES[region]
    p = REGION_PROFILES[region]
    soil = p["soil"]
    return {
        "name": region,
        "name_ar": ar,
        "zone": zone,
        "site": {"label": label, "latitude": lat, "longitude": lon},
        "elevation_m": p["elevation_m"],
        "soil": soil,
        "defaults": {
            "soil_ph": soil["ph"] if soil else GENERIC_SOIL["ph"],
            "soil_texture": soil["texture"] if soil else GENERIC_SOIL["texture"],
            "soil_ece": GENERIC_SOIL["ece"],
        },
        "sources": {
            "elevation": SOURCES["elevation"],
            "soil": SOURCES["soil"] if soil else "No regional soil data yet: generic defaults",
            "salinity": "No open regional salinity map: generic default, use a lab ECe test",
            "climate": SOURCES["climate"],
        },
    }


def all_profiles() -> list[dict]:
    return [profile(r) for r in REGION_PROFILES]
