"""Feature contract shared by yield-model training and the API.

The yield model is trained on FAOSTAT country-level yields (crop × country ×
year) joined with NASA POWER monthly climate for the crop's growing season at
an agricultural reference point in each country. It therefore predicts a
regional/national-level yield for a season's climate, not a field-level yield.
"""
from __future__ import annotations

from dataclasses import dataclass

# FAOSTAT QCL item codes for the pilot crops. Alfalfa is not in FAOSTAT's
# crop production domain, so it has no yield model.
FAOSTAT_ITEMS = {
    15: "wheat",
    44: "barley",
    388: "tomato",
    116: "potato",
    403: "onion",
    577: "date_palm",
}

# Agricultural reference point per country (lat, lon). Arid and semi-arid
# countries with largely irrigated production, so the climate-yield relation
# is closer to Al-Qassim's than a global panel would be. One point per
# country is a coarse simplification; see docs/models.md.
COUNTRIES = {
    "Saudi Arabia": ("SAU", 26.33, 43.97),  # Al-Qassim (Buraydah)
    "United Arab Emirates": ("ARE", 24.20, 55.75),  # Al Ain
    "Oman": ("OMN", 23.90, 57.30),  # Al Batinah
    "Kuwait": ("KWT", 29.30, 47.70),  # Abdali / Wafra area
    "Qatar": ("QAT", 25.40, 51.30),
    "Jordan": ("JOR", 32.30, 35.60),  # Jordan Valley
    "Iraq": ("IRQ", 32.50, 44.40),
    "Egypt": ("EGY", 30.60, 31.00),  # Nile Delta
    "Libya": ("LBY", 32.40, 13.30),
    "Algeria": ("DZA", 35.50, 3.00),
    "Morocco": ("MAR", 32.30, -6.40),
    "Tunisia": ("TUN", 35.80, 10.30),
    "Yemen": ("YEM", 15.40, 44.20),
    "Syrian Arab Republic": ("SYR", 36.20, 37.10),
    "Iran (Islamic Republic of)": ("IRN", 34.10, 49.70),
    "Pakistan": ("PAK", 30.20, 71.50),  # Punjab
}

CLIMATE_VARS = ["T2M_MAX", "T2M_MIN", "RH2M", "ALLSKY_SFC_SW_DWN", "PRECTOTCORR"]

# Growing-season months used to aggregate climate per crop (main Saudi season).
SEASON_MONTHS = {
    "wheat": [11, 12, 1, 2, 3],
    "barley": [11, 12, 1, 2, 3],
    "tomato": [10, 11, 12, 1, 2, 3],
    "potato": [10, 11, 12, 1, 2],
    "onion": [10, 11, 12, 1, 2, 3],
    "date_palm": [3, 4, 5, 6, 7, 8],  # flowering to harvest
}

NUMERIC_FEATURES = [
    "year",
    "yield_lag1",
    "yield_lag3_mean",
    "season_tmax",
    "season_tmin",
    "season_rh",
    "season_solar",
    "season_precip_mm",
    "hot_days_proxy",
]
CATEGORICAL_FEATURES = ["crop"]


@dataclass
class SeasonClimate:
    tmax: float
    tmin: float
    rh: float
    solar: float
    precip_mm: float
    hot_days_proxy: float  # mean monthly Tmax above 35 °C, summed over the season


def season_climate(monthly: dict[tuple[int, int], dict[str, float]], crop: str, harvest_year: int) -> SeasonClimate | None:
    """Aggregate monthly climate over a crop's season ending in `harvest_year`.

    Months later in the list than December belong to the harvest year; months
    from October to December belong to the year before (winter crops).
    """
    months = SEASON_MONTHS[crop]
    rows = []
    started_prev_year = months[0] >= 9 and months[0] > months[-1]
    for m in months:
        y = harvest_year - 1 if (started_prev_year and m >= months[0]) else harvest_year
        v = monthly.get((y, m))
        if v is None:
            return None
        rows.append(v)
    n = len(rows)
    days_in = 30.4
    return SeasonClimate(
        tmax=sum(r["T2M_MAX"] for r in rows) / n,
        tmin=sum(r["T2M_MIN"] for r in rows) / n,
        rh=sum(r["RH2M"] for r in rows) / n,
        solar=sum(r["ALLSKY_SFC_SW_DWN"] for r in rows) / n,
        precip_mm=sum(r["PRECTOTCORR"] * days_in for r in rows),  # monthly value is mm/day
        hot_days_proxy=sum(max(r["T2M_MAX"] - 35.0, 0.0) for r in rows),
    )


def feature_row(crop: str, year: int, lag1: float, lag3: float, clim: SeasonClimate) -> dict:
    return {
        "crop": crop,
        "year": year,
        "yield_lag1": lag1,
        "yield_lag3_mean": lag3,
        "season_tmax": clim.tmax,
        "season_tmin": clim.tmin,
        "season_rh": clim.rh,
        "season_solar": clim.solar,
        "season_precip_mm": clim.precip_mm,
        "hot_days_proxy": clim.hot_days_proxy,
    }


# ---- yield-history (trend) features ----------------------------------------
# The current model predicts the change from last season's yield, log(y / y_lag1),
# from the recent yield path. These four features are what it uses.
TREND_FEATURES = ["growth_last", "growth_prev", "dev_from_3yr", "trend_8yr"]
TREND_WINDOW = 8  # seasons used for the long trend


def trend_features(history: dict[int, float], year: int) -> dict | None:
    """Features for predicting `year` from yields of earlier years only.

    `history` maps harvest year -> yield (t/ha). Needs the three previous
    seasons; returns None otherwise. All growth terms are log ratios, so the
    same feature means the same thing for a 1 t/ha crop and a 40 t/ha crop.
    """
    import math

    prev = [history.get(year - k) for k in (1, 2, 3)]
    if any(p is None or not p > 0 for p in prev):
        return None
    l1, l2, l3 = prev
    lag3_mean = (l1 + l2 + l3) / 3
    pts = [(k, history[year - k]) for k in range(1, TREND_WINDOW + 1) if history.get(year - k, 0) > 0]
    xs = [-k for k, _ in pts]
    ys = [math.log(v) for _, v in pts]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else 0.0
    return {
        "yield_lag1": l1,
        "yield_lag3_mean": lag3_mean,
        "growth_last": math.log(l1 / l2),
        "growth_prev": math.log(l2 / l3),
        "dev_from_3yr": math.log(l1 / lag3_mean),
        "trend_8yr": slope,
    }
