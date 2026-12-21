"""Basic Sentinel-2 land analysis around a point.

Finds the least cloudy Sentinel-2 L2A scene in a date window through the public
Earth Search STAC catalogue (Element 84, AWS open data), reads a small window
of the Cloud-Optimised GeoTIFFs directly, and computes spectral indices.

Water and vegetation come from fixed index thresholds. Built-up vs bare desert
comes from a small gradient boosted classifier trained on ESA WorldCover labels
(machine-learning/land_classification), because the NDBI rule called bright
desert soil built-up. Irrigated crops vs natural vegetation, and bare farmland
vs desert, still need labelled samples. See docs/models.md.
"""
from __future__ import annotations

import base64
import io
import json
import logging
import math
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date
from functools import lru_cache

import numpy as np

from app.core.config import settings

log = logging.getLogger(__name__)

CLASSES = [
    # id, key, label, RGBA colour for the map overlay
    (0, "water", "Water", (37, 99, 235, 200)),
    (1, "dense_vegetation", "Dense vegetation (likely irrigated crops or palms)", (21, 128, 61, 200)),
    (2, "sparse_vegetation", "Sparse vegetation", (132, 204, 22, 180)),
    (3, "built_up", "Built-up (likely)", (120, 113, 108, 200)),
    (4, "bare", "Bare soil / desert", (217, 180, 120, 160)),
    (255, "nodata", "No data / cloud", (0, 0, 0, 0)),
]


# Sentinel-2 L2A assets read for each analysis (Earth Search asset keys).
BANDS = ("blue", "green", "red", "nir", "swir16", "swir22")
BUILT_MODEL_FILE = "built_up_model.joblib"


def reflectance(dn: np.ndarray, scene_date: str, offset_applied: bool = True) -> np.ndarray:
    """L2A digital numbers -> surface reflectance.

    ESA processing baseline 04.00+ (from 2022-01-25) stores reflectance * 10000
    + 1000. Earth Search's COGs already have that offset removed (item property
    `earthsearch:boa_offset_applied`), so subtracting it again pushed every
    band down by 0.1: the sea came out as negative reflectance and was missed
    as water, and dark ground read as vegetation.
    """
    offset = -1000 if not offset_applied and scene_date >= "2022-01-25" else 0
    return (dn + offset) / 10000


def valid_mask(red_dn: np.ndarray, scl: np.ndarray | None) -> np.ndarray:
    valid = red_dn > 0
    if scl is not None:
        # Sen2Cor scene classification: 3 shadow, 8-10 cloud/cirrus, 0-1 nodata/saturated.
        valid &= ~np.isin(scl, [0, 1, 3, 8, 9, 10])
    return valid


@lru_cache(maxsize=1)
def built_up_model():
    """(model, metadata) for the built-up vs bare classifier, or None if absent."""
    import joblib

    path = settings.models_dir / BUILT_MODEL_FILE
    meta = path.with_suffix(".json")
    if not path.exists() or not meta.exists():
        return None
    try:
        return joblib.load(path), json.loads(meta.read_text(encoding="utf-8"))
    except Exception:  # e.g. a scikit-learn version that cannot read the pickle
        log.exception("Built-up model failed to load; falling back to the NDBI rule")
        return None


def model_version() -> str:
    loaded = built_up_model()
    return loaded[1]["version"] if loaded else "s2-rules-v1"


def refine_built_up(cls: np.ndarray, feats: np.ndarray, model, threshold: float) -> np.ndarray:
    """Re-decide built-up vs bare for pixels the index rules left as either."""
    out = cls.copy()
    m = np.isin(cls, (3, 4))
    if m.any():
        p = model.predict_proba(feats[m])[:, 1]
        out[m] = np.where(p >= threshold, 3, 4)
    return out


class LandUnavailable(RuntimeError):
    pass


def indices(red: np.ndarray, nir: np.ndarray, green: np.ndarray, swir: np.ndarray) -> dict[str, np.ndarray]:
    """NDVI, NDWI (McFeeters) and NDBI from surface reflectance."""

    def nd(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        with np.errstate(divide="ignore", invalid="ignore"):
            out = (a - b) / (a + b)
        return np.where(np.isfinite(out), out, np.nan)

    return {"ndvi": nd(nir, red), "ndwi": nd(green, nir), "ndbi": nd(swir, nir)}


def _box_mean(a: np.ndarray, k: int) -> np.ndarray:
    """Mean over a k x k neighbourhood (edge-padded), with an integral image."""
    r = k // 2
    p = np.pad(a, r, mode="edge").astype("float64")
    c = np.pad(p.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    h, w = a.shape
    s = c[k:k + h, k:k + w] - c[:h, k:k + w] - c[k:k + h, :w] + c[:h, :w]
    return (s / (k * k)).astype("float32")


def _local_std(a: np.ndarray, k: int) -> np.ndarray:
    m = _box_mean(a, k)
    return np.sqrt(np.maximum(_box_mean(a * a, k) - m * m, 0)).astype("float32")


FEATURE_NAMES = [
    "blue", "green", "red", "nir", "swir16", "swir22",
    "ndvi", "ndwi", "ndbi", "swir_ratio", "brightness",
    "nir_std5", "nir_std11", "red_std5", "ndbi_std5", "brightness_mean11",
]


def pixel_features(blue, green, red, nir, swir16, swir22) -> np.ndarray:
    """(H, W, F) feature stack for the built-up model, in FEATURE_NAMES order.

    Spectral values plus local texture: towns are a patchwork of roofs, roads
    and shade, while open desert is smooth at 50-110 m scale even when it is
    as bright as concrete.
    """
    idx = indices(red, nir, green, swir16)
    fill = lambda a: np.nan_to_num(a, nan=0.0).astype("float32")  # noqa: E731
    bright = (blue + green + red + nir + swir16 + swir22) / 6
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(swir16 > 0, swir22 / swir16, 0)
    ndbi = fill(idx["ndbi"])
    feats = [
        blue, green, red, nir, swir16, swir22,
        fill(idx["ndvi"]), fill(idx["ndwi"]), ndbi, ratio, bright,
        _local_std(nir, 5), _local_std(nir, 11), _local_std(red, 5), _local_std(ndbi, 5), _box_mean(bright, 11),
    ]
    return np.stack([np.asarray(f, dtype="float32") for f in feats], axis=-1)


# Lowest NDVI counted as (sparse) vegetation. 0.20 by default; 0.15 in the
# south-west, where grass and shrubs on the Sarawat escarpment and the Tihama
# plain are sparse and 0.20 missed a third to a half of the plant cover that
# ESA WorldCover maps. Chosen on leave-one-region-out cross-validation and
# confirmed on other dates: see machine-learning/land_classification/EVALUATION_VEG.md.
SPARSE_NDVI = 0.20
SPARSE_NDVI_BY_REGION = {"Asir": 0.15, "Al-Baha": 0.15, "Jazan": 0.15, "Makkah": 0.15}


def sparse_ndvi_threshold(region: str | None) -> float:
    return SPARSE_NDVI_BY_REGION.get(region or "", SPARSE_NDVI)


def classify(ndvi: np.ndarray, ndwi: np.ndarray, ndbi: np.ndarray, valid: np.ndarray | None = None,
             veg_min: float = SPARSE_NDVI) -> np.ndarray:
    """Per-pixel class ids from index thresholds (order matters: first match wins)."""
    cls = np.full(ndvi.shape, 4, dtype=np.uint8)  # default bare / desert
    built = (ndbi > 0.10) & (ndvi < veg_min) & (ndwi < 0.0)
    cls[built] = 3
    cls[(ndvi >= veg_min) & (ndvi < 0.40)] = 2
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
    offset_applied: bool = True


def find_scene(lat: float, lon: float, start: date, end: date, max_cloud: float = 20) -> Scene:
    from pystac_client import Client

    try:
        catalog = Client.open(settings.stac_url)
        search = catalog.search(
            collections=["sentinel-2-l2a"],
            intersects={"type": "Point", "coordinates": [lon, lat]},
            datetime=f"{start.isoformat()}/{end.isoformat()}",
            query={"eo:cloud_cover": {"lt": max_cloud}},
            sortby=[{"field": "properties.eo:cloud_cover", "direction": "asc"}],
            max_items=10,
        )
        items = list(search.items())
    except Exception as e:  # network or catalogue errors
        log.warning("Sentinel-2 catalogue search failed: %s", e)
        raise LandUnavailable("The Sentinel-2 satellite catalogue could not be reached. Try again in a few minutes.") from e
    if not items:
        raise LandUnavailable("No Sentinel-2 scene under the cloud limit in that date window.")
    best = min(items, key=lambda it: it.properties.get("eo:cloud_cover", 100))
    hrefs = {k: best.assets[k].href for k in (*BANDS, "scl") if k in best.assets}
    return Scene(best.id, best.properties.get("datetime", ""), best.properties.get("eo:cloud_cover", math.nan), hrefs,
                 bool(best.properties.get("earthsearch:boa_offset_applied", True)))


# GDAL settings for reading small windows of remote COGs quickly: no directory
# listings, merged range requests, HTTP/2 multiplexing and a header cache.
GDAL_ENV = {
    "AWS_NO_SIGN_REQUEST": "YES",
    "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
    "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
    "GDAL_HTTP_MERGE_CONSECUTIVE_RANGES": "YES",
    "GDAL_HTTP_MULTIPLEX": "YES",
    "GDAL_HTTP_VERSION": "2",
    "GDAL_INGESTED_BYTES_AT_OPEN": "32768",
    "VSI_CACHE": "TRUE",
    "GDAL_HTTP_TIMEOUT": "20",
    "GDAL_HTTP_MAX_RETRY": "2",
    "GDAL_HTTP_RETRY_DELAY": "0.5",
}


def _read_window(href: str, lon: float, lat: float, half_m: float, out_shape: tuple[int, int] | None):
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.warp import transform, transform_bounds
    from rasterio.windows import from_bounds

    with rasterio.Env(**GDAL_ENV):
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


def analyse_point(lat: float, lon: float, start: date, end: date, half_size_m: float = 1000, max_cloud: float = 20,
                  region: str | None = None) -> dict:
    t0 = time.monotonic()
    scene = find_scene(lat, lon, start, end, max_cloud)
    t_search = time.monotonic() - t0
    # Every band covers the same ground at 10 m pixels, so the output shape is
    # known up front and the band reads (six bands plus SCL) run in parallel.
    side = max(1, int(round(2 * half_size_m / 10)))
    shape = (side, side)
    keys = [k for k in (*BANDS, "scl") if k in scene.hrefs]
    try:
        with ThreadPoolExecutor(max_workers=len(keys)) as pool:
            futures = {k: pool.submit(_read_window, scene.hrefs[k], lon, lat, half_size_m, shape) for k in keys}
            got = {k: f.result() for k, f in futures.items()}
    except Exception as e:
        log.warning("Reading Sentinel-2 imagery failed: %s", e)
        raise LandUnavailable("Sentinel-2 imagery could not be read. Try again in a few minutes.") from e
    wgs_bounds = got["red"][1]
    scl = got["scl"][0] if "scl" in got else None
    t_read = time.monotonic() - t0 - t_search

    refl = {k: reflectance(got[k][0], scene.datetime, scene.offset_applied) for k in BANDS if k in got}
    valid = valid_mask(got["red"][0], scl)
    idx = indices(refl["red"], refl["nir"], refl["green"], refl["swir16"])
    veg_min = sparse_ndvi_threshold(region)
    cls = classify(idx["ndvi"], idx["ndwi"], idx["ndbi"], valid, veg_min)
    loaded = built_up_model() if all(k in refl for k in BANDS) else None
    if loaded:
        model, meta = loaded
        feats = pixel_features(*(refl[k] for k in BANDS))
        cls = refine_built_up(cls, feats, model, meta["threshold"])
        method = (f"Index thresholds for water (NDWI > 0.20) and vegetation (NDVI ≥ {veg_min:.2f}); a gradient boosted "
                  f"classifier ({meta['version']}) trained on ESA WorldCover labels separates built-up from bare desert.")
    else:
        method = f"Rule-based index thresholds (NDVI ≥ {veg_min:.2f}, NDWI, NDBI). Not a trained classifier."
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
        "method": method,
        "vegetation_ndvi_min": veg_min,
        "timing_s": {"search": round(t_search, 2), "read": round(t_read, 2), "total": round(time.monotonic() - t0, 2)},
    }
