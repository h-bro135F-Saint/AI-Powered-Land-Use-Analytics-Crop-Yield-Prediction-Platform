"""Basic Sentinel-2 land analysis around a point.

Finds the least cloudy Sentinel-2 L2A scene in a date window through the public
Earth Search STAC catalogue (Element 84, AWS open data), reads a small window
of the Cloud-Optimised GeoTIFFs directly, and computes spectral indices.

The land-cover classes come from fixed index thresholds, not a trained model.
They separate water, vegetation, built-up surfaces and bare ground reasonably
in arid regions like Al-Qassim, but they cannot tell irrigated crops from
natural vegetation, or bare farmland from desert, without labelled training
samples. See docs/models.md.
"""
from __future__ import annotations

import base64
import io
import math
from dataclasses import dataclass
from datetime import date

import numpy as np

from app.core.config import settings

CLASSES = [
    # id, key, label, RGBA colour for the map overlay
    (0, "water", "Water", (37, 99, 235, 200)),
    (1, "dense_vegetation", "Dense vegetation (likely irrigated crops or palms)", (21, 128, 61, 200)),
    (2, "sparse_vegetation", "Sparse vegetation", (132, 204, 22, 180)),
    (3, "built_up", "Built-up (likely)", (120, 113, 108, 200)),
    (4, "bare", "Bare soil / desert", (217, 180, 120, 160)),
    (255, "nodata", "No data / cloud", (0, 0, 0, 0)),
]


class LandUnavailable(RuntimeError):
    pass


def indices(red: np.ndarray, nir: np.ndarray, green: np.ndarray, swir: np.ndarray) -> dict[str, np.ndarray]:
    """NDVI, NDWI (McFeeters) and NDBI from surface reflectance."""

    def nd(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        with np.errstate(divide="ignore", invalid="ignore"):
            out = (a - b) / (a + b)
        return np.where(np.isfinite(out), out, np.nan)

    return {"ndvi": nd(nir, red), "ndwi": nd(green, nir), "ndbi": nd(swir, nir)}


def classify(ndvi: np.ndarray, ndwi: np.ndarray, ndbi: np.ndarray, valid: np.ndarray | None = None) -> np.ndarray:
    """Per-pixel class ids from index thresholds (order matters: first match wins)."""
    cls = np.full(ndvi.shape, 4, dtype=np.uint8)  # default bare / desert
    built = (ndbi > 0.10) & (ndvi < 0.20) & (ndwi < 0.0)
    cls[built] = 3
    cls[(ndvi >= 0.20) & (ndvi < 0.40)] = 2
    cls[ndvi >= 0.40] = 1
    cls[ndwi > 0.20] = 0
    bad = ~np.isfinite(ndvi) | ~np.isfinite(ndwi)
    if valid is not None:
        bad |= ~valid
    cls[bad] = 255
    return cls


def class_shares(cls: np.ndarray) -> list[dict]:
    valid = cls != 255
    n = int(valid.sum())
    out = []
    for cid, key, label, _ in CLASSES:
        if cid == 255:
            continue
        share = float((cls == cid).sum()) / n if n else 0.0
        out.append({"class": key, "label": label, "share": round(share, 4)})
    return out


def overlay_png(cls: np.ndarray) -> str:
    from PIL import Image

    rgba = np.zeros(cls.shape + (4,), dtype=np.uint8)
    for cid, _, _, colour in CLASSES:
        rgba[cls == cid] = colour
    buf = io.BytesIO()
    Image.fromarray(rgba, "RGBA").save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


@dataclass
class Scene:
    id: str
    datetime: str
    cloud_cover: float
    hrefs: dict[str, str]


def find_scene(lat: float, lon: float, start: date, end: date, max_cloud: float = 20) -> Scene:
    from pystac_client import Client

    try:
        catalog = Client.open(settings.stac_url)
        search = catalog.search(
            collections=["sentinel-2-l2a"],
            intersects={"type": "Point", "coordinates": [lon, lat]},
            datetime=f"{start.isoformat()}/{end.isoformat()}",
            query={"eo:cloud_cover": {"lt": max_cloud}},
            max_items=50,
        )
        items = list(search.items())
    except Exception as e:  # network or catalogue errors
        raise LandUnavailable(f"Sentinel-2 catalogue search failed: {e}") from e
    if not items:
        raise LandUnavailable("No Sentinel-2 scene under the cloud limit in that date window.")
    best = min(items, key=lambda it: it.properties.get("eo:cloud_cover", 100))
    hrefs = {k: best.assets[k].href for k in ("red", "nir", "green", "swir16", "scl") if k in best.assets}
    return Scene(best.id, best.properties.get("datetime", ""), best.properties.get("eo:cloud_cover", math.nan), hrefs)


def _read_window(href: str, lon: float, lat: float, half_m: float, out_shape: tuple[int, int] | None):
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.warp import transform, transform_bounds
    from rasterio.windows import from_bounds

    with rasterio.Env(AWS_NO_SIGN_REQUEST="YES", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        with rasterio.open(href) as src:
            xs, ys = transform("EPSG:4326", src.crs, [lon], [lat])
            x, y = xs[0], ys[0]
            bounds = (x - half_m, y - half_m, x + half_m, y + half_m)
            window = from_bounds(*bounds, transform=src.transform)
            kwargs = {"window": window, "boundless": True, "fill_value": 0}
            if out_shape:
                kwargs.update(out_shape=out_shape, resampling=Resampling.nearest)
            data = src.read(1, **kwargs).astype("float32")
            wgs = transform_bounds(src.crs, "EPSG:4326", *bounds)
    return data, wgs


def analyse_point(lat: float, lon: float, start: date, end: date, half_size_m: float = 1000, max_cloud: float = 20) -> dict:
    scene = find_scene(lat, lon, start, end, max_cloud)
    try:
        red, wgs_bounds = _read_window(scene.hrefs["red"], lon, lat, half_size_m, None)
        shape = red.shape
        nir, _ = _read_window(scene.hrefs["nir"], lon, lat, half_size_m, shape)
        green, _ = _read_window(scene.hrefs["green"], lon, lat, half_size_m, shape)
        swir, _ = _read_window(scene.hrefs["swir16"], lon, lat, half_size_m, shape)
        scl = _read_window(scene.hrefs["scl"], lon, lat, half_size_m, shape)[0] if "scl" in scene.hrefs else None
    except Exception as e:
        raise LandUnavailable(f"Reading Sentinel-2 imagery failed: {e}") from e

    # L2A digital numbers -> reflectance. Baseline 04.00+ adds a -1000 offset.
    offset = -1000 if scene.datetime >= "2022-01-25" else 0
    bands = [(b + offset) / 10000 for b in (red, nir, green, swir)]
    valid = red > 0
    if scl is not None:
        # Sen2Cor scene classification: 3 shadow, 8-10 cloud/cirrus, 0-1 nodata/saturated.
        valid &= ~np.isin(scl, [0, 1, 3, 8, 9, 10])
    idx = indices(*bands)
    cls = classify(idx["ndvi"], idx["ndwi"], idx["ndbi"], valid)
    ndvi_valid = idx["ndvi"][cls != 255]

    def stat(f):
        return round(float(f(ndvi_valid)), 3) if ndvi_valid.size else None

    shares = class_shares(cls)
    veg_share = sum(s["share"] for s in shares if s["class"] in ("dense_vegetation", "sparse_vegetation"))
    south, west, north, east = wgs_bounds[1], wgs_bounds[0], wgs_bounds[3], wgs_bounds[2]
    return {
        "scene": {"id": scene.id, "datetime": scene.datetime, "cloud_cover": scene.cloud_cover},
        "window_m": half_size_m * 2,
        "pixel_size_m": 10,
        "ndvi": {"mean": stat(np.mean), "median": stat(np.median), "p90": stat(lambda a: np.percentile(a, 90))},
        "vegetation_cover": round(veg_share, 4),
        "classes": shares,
        "valid_pixel_share": round(float((cls != 255).mean()), 4),
        "overlay": {"png": overlay_png(cls), "bounds": [[south, west], [north, east]]},
        "method": "Rule-based index thresholds (NDVI, NDWI, NDBI). Not a trained classifier.",
    }
