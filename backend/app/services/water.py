"""Crop water requirements following FAO Irrigation and Drainage Paper 56.

Allen, R.G., Pereira, L.S., Raes, D., Smith, M. (1998). Crop evapotranspiration:
Guidelines for computing crop water requirements. FAO-56, Rome.

Equation numbers in comments refer to FAO-56. Inputs are daily values.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta

from app.services.crops import CropProfile

SIGMA = 4.903e-9  # Stefan-Boltzmann, MJ K-4 m-2 day-1
GSC = 0.0820  # solar constant, MJ m-2 min-1


def sat_vapour_pressure(t: float) -> float:
    """e°(T) in kPa (Eq. 11)."""
    return 0.6108 * math.exp(17.27 * t / (t + 237.3))


def slope_vapour_curve(t: float) -> float:
    """Δ in kPa/°C (Eq. 13)."""
    return 4098 * sat_vapour_pressure(t) / (t + 237.3) ** 2


def psychrometric_constant(elevation_m: float) -> float:
    """γ in kPa/°C from elevation (Eq. 7 and 8)."""
    p = 101.3 * ((293 - 0.0065 * elevation_m) / 293) ** 5.26
    return 0.665e-3 * p


def extraterrestrial_radiation(lat_deg: float, doy: int) -> float:
    """Ra in MJ m-2 day-1 (Eq. 21-25)."""
    phi = math.radians(lat_deg)
    dr = 1 + 0.033 * math.cos(2 * math.pi * doy / 365)
    delta = 0.409 * math.sin(2 * math.pi * doy / 365 - 1.39)
    ws = math.acos(max(-1.0, min(1.0, -math.tan(phi) * math.tan(delta))))
    return (24 * 60 / math.pi) * GSC * dr * (
        ws * math.sin(phi) * math.sin(delta) + math.cos(phi) * math.cos(delta) * math.sin(ws)
    )


def wind_at_2m(speed: float, height_m: float) -> float:
    """Convert wind speed measured at height_m to 2 m (Eq. 47)."""
    if abs(height_m - 2.0) < 1e-9:
        return speed
    return speed * 4.87 / math.log(67.8 * height_m - 5.42)


@dataclass
class DailyWeather:
    day: date
    t_max: float  # °C
    t_min: float  # °C
    rs: float  # incoming shortwave, MJ m-2 day-1
    u2: float  # wind at 2 m, m/s
    rh_mean: float | None = None  # %
    rh_max: float | None = None
    rh_min: float | None = None
    precip: float = 0.0  # mm


def actual_vapour_pressure(w: DailyWeather) -> float:
    """ea in kPa. Prefers RHmax/RHmin (Eq. 17), falls back to RHmean (Eq. 19)."""
    es_max, es_min = sat_vapour_pressure(w.t_max), sat_vapour_pressure(w.t_min)
    if w.rh_max is not None and w.rh_min is not None:
        return (es_min * w.rh_max / 100 + es_max * w.rh_min / 100) / 2
    if w.rh_mean is not None:
        return w.rh_mean / 100 * (es_max + es_min) / 2
    # No humidity: assume dew point ≈ Tmin (Eq. 48), reasonable only where nights cool well.
    return sat_vapour_pressure(w.t_min)


def reference_et0(w: DailyWeather, lat_deg: float, elevation_m: float) -> float:
    """FAO Penman-Monteith reference evapotranspiration, mm/day (Eq. 6)."""
    t_mean = (w.t_max + w.t_min) / 2
    es = (sat_vapour_pressure(w.t_max) + sat_vapour_pressure(w.t_min)) / 2
    ea = actual_vapour_pressure(w)
    delta = slope_vapour_curve(t_mean)
    gamma = psychrometric_constant(elevation_m)

    ra = extraterrestrial_radiation(lat_deg, w.day.timetuple().tm_yday)
    rso = (0.75 + 2e-5 * elevation_m) * ra  # Eq. 37
    rns = (1 - 0.23) * w.rs  # Eq. 38, grass albedo 0.23
    ratio = min(w.rs / rso, 1.0) if rso > 0 else 0.0
    rnl = (
        SIGMA
        * ((w.t_max + 273.16) ** 4 + (w.t_min + 273.16) ** 4)
        / 2
        * (0.34 - 0.14 * math.sqrt(max(ea, 0.0)))
        * (1.35 * ratio - 0.35)
    )  # Eq. 39
    rn = rns - rnl
    g = 0.0  # daily soil heat flux ≈ 0 (Eq. 42)

    num = 0.408 * delta * (rn - g) + gamma * (900 / (t_mean + 273)) * w.u2 * (es - ea)
    den = delta + gamma * (1 + 0.34 * w.u2)
    return max(num / den, 0.0)


def kc_for_day(crop: CropProfile, day_index: int) -> tuple[float, str]:
    """Crop coefficient on day `day_index` after planting (FAO-56 Fig. 25 curve)."""
    l_ini, l_dev, l_mid, l_late = crop.stage_days
    if day_index < l_ini:
        return crop.kc_ini, "initial"
    if day_index < l_ini + l_dev:
        f = (day_index - l_ini) / l_dev
        return crop.kc_ini + f * (crop.kc_mid - crop.kc_ini), "development"
    if day_index < l_ini + l_dev + l_mid:
        return crop.kc_mid, "mid-season"
    f = min((day_index - l_ini - l_dev - l_mid) / l_late, 1.0)
    return crop.kc_mid + f * (crop.kc_end - crop.kc_mid), "late-season"


def effective_rainfall_daily(precip_mm: float) -> float:
    """Simple daily effective rainfall: ignore light showers, count 80% of the rest.

    Arid-zone rule of thumb (FAO-56 leaves the method open). Al-Qassim rainfall is
    small, so this term rarely changes the irrigation estimate much.
    """
    return 0.0 if precip_mm < 5 else 0.8 * precip_mm


@dataclass
class WaterBudget:
    daily: list[dict]
    seasonal_et0_mm: float
    seasonal_etc_mm: float
    seasonal_eff_rain_mm: float
    net_irrigation_mm: float
    gross_irrigation_mm: float
    gross_irrigation_m3_per_ha: float
    gross_irrigation_m3_total: float | None
    peak_daily_etc_mm: float
    irrigation_efficiency: float


def crop_water_budget(
    crop: CropProfile,
    weather: list[DailyWeather],
    planting: date,
    lat_deg: float,
    elevation_m: float,
    irrigation_efficiency: float = 0.75,
    area_ha: float | None = None,
) -> WaterBudget:
    """ETc = Kc × ET0 day by day over the season, then net and gross irrigation.

    `weather` must cover the season from `planting`; missing days raise ValueError.
    """
    by_day = {w.day: w for w in weather}
    season_len = sum(crop.stage_days)
    rows: list[dict] = []
    for i in range(season_len):
        d = planting + timedelta(days=i)
        w = by_day.get(d)
        if w is None:
            raise ValueError(f"weather missing for {d.isoformat()}")
        et0 = reference_et0(w, lat_deg, elevation_m)
        kc, stage = kc_for_day(crop, i)
        etc = kc * et0
        eff = min(effective_rainfall_daily(w.precip), etc)
        rows.append(
            {
                "date": d.isoformat(),
                "stage": stage,
                "kc": round(kc, 3),
                "et0_mm": round(et0, 2),
                "etc_mm": round(etc, 2),
                "effective_rain_mm": round(eff, 2),
                "net_irrigation_mm": round(etc - eff, 2),
            }
        )
    et0_sum = sum(r["et0_mm"] for r in rows)
    etc_sum = sum(r["etc_mm"] for r in rows)
    eff_sum = sum(r["effective_rain_mm"] for r in rows)
    net = etc_sum - eff_sum
    gross = net / irrigation_efficiency
    m3_ha = gross * 10  # 1 mm over 1 ha = 10 m³
    return WaterBudget(
        daily=rows,
        seasonal_et0_mm=round(et0_sum, 1),
        seasonal_etc_mm=round(etc_sum, 1),
        seasonal_eff_rain_mm=round(eff_sum, 1),
        net_irrigation_mm=round(net, 1),
        gross_irrigation_mm=round(gross, 1),
        gross_irrigation_m3_per_ha=round(m3_ha, 0),
        gross_irrigation_m3_total=round(m3_ha * area_ha, 0) if area_ha else None,
        peak_daily_etc_mm=round(max(r["etc_mm"] for r in rows), 2),
        irrigation_efficiency=irrigation_efficiency,
    )


IRRIGATION_EFFICIENCY = {
    # Typical application efficiencies (FAO Irrigation Water Management manuals).
    "drip": 0.90,
    "center_pivot": 0.80,
    "sprinkler": 0.75,
    "surface": 0.60,
}
