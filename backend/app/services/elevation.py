"""Ground elevation at a point from the Copernicus GLO-30 DEM (AWS open data).

Used for the FAO-56 air pressure and to correct NASA POWER temperatures: a
POWER cell is about 50 km wide, so in the Asir and Al-Baha highlands it mixes
mountain tops with the Tihama plain and reads several degrees too warm.
"""
from __future__ import annotations

import math
from functools import lru_cache

LAPSE_RATE_C_PER_M = 0.0065  # standard atmosphere


@lru_cache(maxsize=512)
def point_elevation(lat: float, lon: float, half_box_deg: float = 0.005) -> float | None:
    """Median DEM height (m) in a ~1 km box, or None if the DEM can't be read."""
    try:
        import numpy as np
        import rasterio
        from rasterio.windows import from_bounds

        from app.services.land import GDAL_ENV

        la, lo = math.floor(lat), math.floor(lon)
        tile = f"Copernicus_DSM_COG_10_{'N' if la >= 0 else 'S'}{abs(la):02d}_00_{'E' if lo >= 0 else 'W'}{abs(lo):03d}_00_DEM"
        url = f"https://copernicus-dem-30m.s3.amazonaws.com/{tile}/{tile}.tif"
        with rasterio.Env(**GDAL_ENV), rasterio.open(url) as ds:
            win = from_bounds(lon - half_box_deg, lat - half_box_deg, lon + half_box_deg, lat + half_box_deg, ds.transform)
            a = ds.read(1, window=win)
        return round(float(np.median(a))) if a.size else None
    except Exception:  # no tile (sea), network or GDAL error: caller falls back
        return None


def lapse_correction_c(site_elev_m: float | None, grid_elev_m: float | None) -> float:
    """°C to add to gridded temperatures for a site higher (negative) or lower than the grid cell."""
    if site_elev_m is None or grid_elev_m is None:
        return 0.0
    return -LAPSE_RATE_C_PER_M * (site_elev_m - grid_elev_m)
