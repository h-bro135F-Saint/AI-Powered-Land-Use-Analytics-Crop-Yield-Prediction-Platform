"""Build the per-region site defaults used by the crop recommender.

For each region's representative site (backend/app/ml/regions.py REGION_SITES):

* elevation: median of the Copernicus GLO-30 DEM (AWS open data) in a ~4 km box;
* topsoil: ISRIC SoilGrids 2.0 REST point queries at the site and 4 points
  ~6 km around it, 0-30 cm depth-weighted mean of pH (water), sand, silt and
  clay, averaged over the valid points, plus the derived texture class.

Prints the REGION_PROFILES dict to paste into
backend/app/services/region_profiles.py, and saves the raw SoilGrids answers
to data/external/soilgrids/ for audit.

    python machine-learning/crop_recommendation/build_region_profiles.py [--skip-dem] [--skip-soil]

SoilGrids asks for at most 5 requests a minute, so the script waits between
requests. rest.isric.org must be reachable (it is not from every cloud sandbox).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.ml.regions import REGION_SITES  # noqa: E402
from app.services.region_profiles import REGION_PROFILES, usda_texture  # noqa: E402

SOILGRIDS = "https://rest.isric.org/soilgrids/v2.0/properties/query"
DEPTHS = {"0-5cm": 5, "5-15cm": 10, "15-30cm": 15}
PROPS = ["phh2o", "sand", "silt", "clay"]
RAW_DIR = ROOT / "data" / "external" / "soilgrids"


def dem_elevation(lat: float, lon: float, half_box_deg: float = 0.02) -> int:
    import numpy as np
    import rasterio
    from rasterio.windows import from_bounds

    la, lo = math.floor(lat), math.floor(lon)
    tile = f"Copernicus_DSM_COG_10_N{la:02d}_00_E{lo:03d}_00_DEM"
    url = f"https://copernicus-dem-30m.s3.amazonaws.com/{tile}/{tile}.tif"
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"), rasterio.open(url) as ds:
        win = from_bounds(lon - half_box_deg, lat - half_box_deg, lon + half_box_deg, lat + half_box_deg, ds.transform)
        return round(float(np.median(ds.read(1, window=win))))


OFFSETS = [(0, 0), (0.06, 0), (-0.06, 0), (0, 0.06), (0, -0.06)]  # site + 4 points ~6 km away


def soilgrids_topsoil(region: str, lat: float, lon: float, client: httpx.Client) -> dict | None:
    """Mean of the valid SoilGrids answers at the site and 4 nearby points.

    SoilGrids leaves towns, water and rock empty, and most regional sites are
    towns, so the ring of points finds the surrounding farmland.
    """
    found = []
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for j, (dy, dx) in enumerate(OFFSETS):
        if j:
            time.sleep(13)  # SoilGrids fair use: 5 requests a minute
        params = [("lon", f"{lon + dx:.2f}"), ("lat", f"{lat + dy:.2f}"), ("value", "mean")]
        params += [("property", p) for p in PROPS] + [("depth", d) for d in DEPTHS]
        r = client.get(SOILGRIDS, params=params)
        r.raise_for_status()
        raw = r.json()
        (RAW_DIR / f"{region.replace(' ', '_')}_{j}.json").write_text(json.dumps(raw), encoding="utf-8")
        v = parse_point(raw)
        if v:
            found.append(v)
    return combine(found)


def combine(points: list[dict]) -> dict | None:
    if not points:
        return None
    mean = {k: sum(p[k] for p in points) / len(points) for k in ("phh2o", "sand", "silt", "clay")}
    return {
        "ph": round(mean["phh2o"], 1),
        "sand": round(mean["sand"]),
        "silt": round(mean["silt"]),
        "clay": round(mean["clay"]),
        "texture": usda_texture(mean["sand"], mean["silt"], mean["clay"]),
        "points": len(points),
    }


def parse_point(raw: dict) -> dict | None:
    """0-30 cm depth-weighted pH and sand/silt/clay (%) at one point, or None if masked."""
    vals: dict[str, float] = {}
    for layer in raw["properties"]["layers"]:
        name, factor = layer["name"], layer["unit_measure"]["d_factor"]
        num = den = 0.0
        for d in layer["depths"]:
            v = d["values"].get("mean")
            if v is None or d["label"] not in DEPTHS:
                continue
            num += DEPTHS[d["label"]] * v / factor
            den += DEPTHS[d["label"]]
        if den:
            vals[name] = num / den
    return vals if all(p in vals for p in PROPS) else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-dem", action="store_true")
    ap.add_argument("--skip-soil", action="store_true")
    args = ap.parse_args()

    out = {k: dict(v) for k, v in REGION_PROFILES.items()}
    with httpx.Client(timeout=60) as client:
        for region, (_label, lat, lon) in REGION_SITES.items():
            if not args.skip_dem:
                out[region]["elevation_m"] = dem_elevation(lat, lon)
            if not args.skip_soil:
                out[region]["soil"] = soilgrids_topsoil(region, lat, lon, client)
            print(region, out[region], file=sys.stderr, flush=True)

    print("REGION_PROFILES: dict[str, dict] = {")
    for region, p in out.items():
        print(f"    {region!r}: {p!r},".replace("'", '"'))
    print("}")


if __name__ == "__main__":
    main()
