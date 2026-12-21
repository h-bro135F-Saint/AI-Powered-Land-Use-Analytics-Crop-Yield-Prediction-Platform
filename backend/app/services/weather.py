"""NASA POWER daily weather, with an on-disk cache.

NASA POWER (https://power.larc.nasa.gov) gives gridded daily agro-meteorology
(about 0.5° for meteorology, 1° for radiation), free and without a key. It is
a reanalysis/satellite product, not a weather station: good for planning and
for typical-year water budgets, not a substitute for on-farm measurements.
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import httpx
import logging

from app.core.config import settings
from app.services.water import DailyWeather

PARAMS = ["T2M_MAX", "T2M_MIN", "T2M", "RH2M", "WS2M", "ALLSKY_SFC_SW_DWN", "PRECTOTCORR"]
FILL = -999.0


log = logging.getLogger(__name__)
WEATHER_DOWN = "The NASA POWER weather service could not be reached. Try again in a few minutes."


class WeatherUnavailable(RuntimeError):
    """NASA POWER could not be reached and nothing is cached for this request."""


def _cache_path(lat: float, lon: float, start: date, end: date) -> Path:
    d = settings.data_dir / "raw" / "weather"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"power_daily_{lat:.2f}_{lon:.2f}_{start:%Y%m%d}_{end:%Y%m%d}.json"


def fetch_daily(lat: float, lon: float, start: date, end: date, client: httpx.Client | None = None) -> dict:
    """Raw NASA POWER JSON for the AG community, cached per request."""
    path = _cache_path(lat, lon, start, end)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    url = f"{settings.nasa_power_url}/daily/point"
    query = {
        "parameters": ",".join(PARAMS),
        "community": "AG",
        "latitude": f"{lat:.4f}",
        "longitude": f"{lon:.4f}",
        "start": f"{start:%Y%m%d}",
        "end": f"{end:%Y%m%d}",
        "format": "JSON",
    }
    try:
        c = client or httpx.Client(timeout=settings.http_timeout_s)
        r = c.get(url, params=query)
        r.raise_for_status()
    except httpx.HTTPError as e:
        log.warning("NASA POWER request failed: %s", e)
        raise WeatherUnavailable(WEATHER_DOWN) from e
    data = r.json()
    path.write_text(json.dumps(data), encoding="utf-8")
    return data


def parse_daily(raw: dict) -> list[DailyWeather]:
    p = raw["properties"]["parameter"]
    out: list[DailyWeather] = []
    for key in sorted(p["T2M_MAX"]):
        vals = {k: p[k].get(key, FILL) for k in PARAMS}
        if any(v == FILL for k, v in vals.items() if k != "PRECTOTCORR"):
            continue  # skip incomplete days rather than inventing values
        out.append(
            DailyWeather(
                day=date(int(key[:4]), int(key[4:6]), int(key[6:])),
                t_max=vals["T2M_MAX"],
                t_min=vals["T2M_MIN"],
                rs=vals["ALLSKY_SFC_SW_DWN"],
                u2=vals["WS2M"],
                rh_mean=vals["RH2M"],
                precip=max(vals["PRECTOTCORR"], 0.0),
            )
        )
    return out


def history(lat: float, lon: float, start: date, end: date) -> list[DailyWeather]:
    return parse_daily(fetch_daily(lat, lon, start, end))


def grid_elevation(lat: float, lon: float, start: date, end: date) -> float | None:
    """Mean elevation (m) of the NASA POWER cell, from the cached daily answer."""
    try:
        return float(fetch_daily(lat, lon, start, end)["geometry"]["coordinates"][2])
    except (WeatherUnavailable, KeyError, IndexError, TypeError, ValueError):
        return None


def shift_temperature(typical: dict, delta_c: float) -> dict:
    """Typical year with t_max and t_min shifted by delta_c (lapse-rate correction)."""
    if not delta_c:
        return typical
    from dataclasses import replace

    return {k: replace(w, t_max=w.t_max + delta_c, t_min=w.t_min + delta_c) for k, w in typical.items()}


def climate_years(today: date | None = None, n_years: int = 10) -> tuple[date, date]:
    """The last `n_years` complete calendar years."""
    today = today or date.today()
    last = today.year - 1
    return date(last - n_years + 1, 1, 1), date(last, 12, 31)


def typical_year(days: list[DailyWeather]) -> dict[tuple[int, int], DailyWeather]:
    """Mean weather per calendar day (month, day) across years. Feb 29 is dropped."""
    buckets: dict[tuple[int, int], list[DailyWeather]] = defaultdict(list)
    for w in days:
        if (w.day.month, w.day.day) != (2, 29):
            buckets[(w.day.month, w.day.day)].append(w)

    def mean(xs: list[float]) -> float:
        return sum(xs) / len(xs)

    out = {}
    for md, ws in buckets.items():
        out[md] = DailyWeather(
            day=date(2001, *md),
            t_max=mean([w.t_max for w in ws]),
            t_min=mean([w.t_min for w in ws]),
            rs=mean([w.rs for w in ws]),
            u2=mean([w.u2 for w in ws]),
            rh_mean=mean([w.rh_mean for w in ws if w.rh_mean is not None]),
            precip=mean([w.precip for w in ws]),
        )
    return out


def season_from_typical_year(
    typical: dict[tuple[int, int], DailyWeather], planting: date, n_days: int
) -> list[DailyWeather]:
    """Lay the typical-year weather onto real dates starting at `planting`."""
    out = []
    for i in range(n_days):
        d = planting + timedelta(days=i)
        key = (d.month, 28) if (d.month, d.day) == (2, 29) else (d.month, d.day)
        t = typical[key]
        out.append(DailyWeather(d, t.t_max, t.t_min, t.rs, t.u2, t.rh_mean, None, None, t.precip))
    return out


def monthly_normals(days: list[DailyWeather]) -> list[dict]:
    by_month: dict[int, list[DailyWeather]] = defaultdict(list)
    years = {w.day.year for w in days}
    for w in days:
        by_month[w.day.month].append(w)
    rows = []
    for m in range(1, 13):
        ws = by_month.get(m, [])
        if not ws:
            continue
        n = len(ws)
        rows.append(
            {
                "month": m,
                "t_max": round(sum(w.t_max for w in ws) / n, 1),
                "t_min": round(sum(w.t_min for w in ws) / n, 1),
                "rh_mean": round(sum(w.rh_mean or 0 for w in ws) / n, 1),
                "wind_2m": round(sum(w.u2 for w in ws) / n, 2),
                "solar_mj": round(sum(w.rs for w in ws) / n, 1),
                "precip_mm_month": round(sum(w.precip for w in ws) / max(len(years), 1), 1),
            }
        )
    return rows


MONTHLY_PARAMS = ["T2M_MAX", "T2M_MIN", "RH2M", "ALLSKY_SFC_SW_DWN", "PRECTOTCORR"]


def fetch_monthly(lat: float, lon: float, start_year: int, end_year: int, client: httpx.Client | None = None) -> dict[tuple[int, int], dict[str, float]]:
    """NASA POWER monthly means keyed by (year, month). Missing months are left out.

    PRECTOTCORR is a monthly mean in mm/day.
    """
    d = settings.data_dir / "raw" / "weather"
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"power_monthly_{lat:.2f}_{lon:.2f}_{start_year}_{end_year}.json"
    if path.exists():
        raw = json.loads(path.read_text(encoding="utf-8"))
    else:
        query = {
            "parameters": ",".join(MONTHLY_PARAMS),
            "community": "AG",
            "latitude": f"{lat:.4f}",
            "longitude": f"{lon:.4f}",
            "start": str(start_year),
            "end": str(end_year),
            "format": "JSON",
        }
        try:
            c = client or httpx.Client(timeout=settings.http_timeout_s)
            r = c.get(f"{settings.nasa_power_url}/monthly/point", params=query)
            r.raise_for_status()
        except httpx.HTTPError as e:
            log.warning("NASA POWER request failed: %s", e)
            raise WeatherUnavailable(WEATHER_DOWN) from e
        raw = r.json()
        path.write_text(json.dumps(raw), encoding="utf-8")
    p = raw["properties"]["parameter"]
    out: dict[tuple[int, int], dict[str, float]] = {}
    for key in p[MONTHLY_PARAMS[0]]:
        y, m = int(key[:4]), int(key[4:])
        if m == 13:  # annual mean
            continue
        vals = {k: p[k].get(key, FILL) for k in MONTHLY_PARAMS}
        if any(v == FILL for v in vals.values()):
            continue
        out[(y, m)] = vals
    return out
