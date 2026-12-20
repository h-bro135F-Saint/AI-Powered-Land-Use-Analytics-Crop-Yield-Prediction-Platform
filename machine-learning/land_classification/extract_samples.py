"""Build a labelled pixel sample for the built-up vs bare-desert model.

Reads windows of Sentinel-2 L2A (Earth Search COGs on AWS) and the matching
ESA WorldCover 2021 v200 map (10 m, AWS open data), and saves per-window
arrays to an .npz file. WorldCover is the label source: class 50 built-up,
60 bare / sparse vegetation, 80 water, 10-40 and 90 vegetation.

Usage:
    python extract_samples.py --out samples.npz --scene S2B_38RLQ_20261014 --scene S2B_38RLP_20261014

The windows are picked on the WorldCover map so that towns are well covered
(about a third of the windows) and the rest fall at random in the tile.
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject, transform_bounds
from rasterio.windows import Window

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.services.land import BANDS, GDAL_ENV  # noqa: E402

COG = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs"
WORLDCOVER = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{tile}_Map.tif"
ASSET_FILE = {"blue": "B02", "green": "B03", "red": "B04", "nir": "B08", "swir16": "B11", "swir22": "B12", "scl": "SCL"}


def scene_prefix(scene: str) -> str:
    sat, tile, day = scene.split("_")[:3]
    return f"{COG}/{tile[:2]}/{tile[2]}/{tile[3:]}/{day[:4]}/{int(day[4:6])}/{scene}_0_L2A"


def worldcover_tile(lat: float, lon: float) -> str:
    la = int(np.floor(lat / 3) * 3)
    lo = int(np.floor(lon / 3) * 3)
    return f"{'N' if la >= 0 else 'S'}{abs(la):02d}{'E' if lo >= 0 else 'W'}{abs(lo):03d}"


def read_worldcover(dst_crs, dst_transform, shape) -> np.ndarray:
    """WorldCover resampled (nearest) onto a Sentinel-2 window grid."""
    h, w = shape
    left, top = dst_transform * (0, 0)
    right, bottom = dst_transform * (w, h)
    west, south, east, north = transform_bounds(dst_crs, "EPSG:4326", left, bottom, right, top)
    out = np.zeros(shape, dtype=np.uint8)
    tiles = {worldcover_tile(la, lo) for la in (south, north) for lo in (west, east)}
    with rasterio.Env(**GDAL_ENV):
        for t in sorted(tiles):
            part = np.zeros(shape, dtype=np.uint8)
            with rasterio.open(WORLDCOVER.format(tile=t)) as src:
                win = rasterio.windows.from_bounds(west - 0.01, south - 0.01, east + 0.01, north + 0.01, src.transform)
                win = win.round_offsets().round_lengths()
                data = src.read(1, window=win, boundless=True, fill_value=0)
                reproject(data, part, src_transform=src.window_transform(win), src_crs=src.crs,
                          dst_transform=dst_transform, dst_crs=dst_crs, resampling=Resampling.nearest)
            out = np.where(out == 0, part, out)
    return out


VEG_CLASSES = (10, 20, 30, 40, 90, 95)  # tree, shrub, grass, cropland, wetland, mangrove


def pick_windows(scene: str, n: int, size: int, rng: np.random.Generator, focus: str = "built") -> list[tuple[int, int]]:
    """Window offsets (10 m pixels) in the 10980 x 10980 tile: a third on towns
    (focus="built") or on vegetation (focus="veg"), the rest at random."""
    prefix = scene_prefix(scene)
    with rasterio.Env(**GDAL_ENV), rasterio.open(f"{prefix}/B04.tif") as src:
        crs, tr = src.crs, src.transform
    # WorldCover sampled on a 100 m grid, then built-up fraction per 1 km cell.
    wc = read_worldcover(crs, rasterio.Affine(tr.a * 10, 0, tr.c, 0, tr.e * 10, tr.f), (1098, 1098))
    hit = (wc[:1090, :1090] == 50) if focus == "built" else np.isin(wc[:1090, :1090], VEG_CLASSES)
    share = hit.reshape(109, 10, 109, 10).mean(axis=(1, 3))
    cells = np.argwhere(share > 0.15)
    k = size // 100  # window side in 1 km cells
    towns = []
    for idx in rng.permutation(len(cells))[: n // 3]:
        r, c = cells[idx]
        towns.append((int(min(max(r - k // 2, 0), 109 - k)) * 100, int(min(max(c - k // 2, 0), 109 - k)) * 100))
    rand = [(int(rng.integers(0, 10980 - size)), int(rng.integers(0, 10980 - size))) for _ in range(n - len(towns))]
    return towns + rand


def read_window(scene: str, row: int, col: int, size: int) -> dict[str, np.ndarray]:
    prefix = scene_prefix(scene)

    def one(key):
        with rasterio.Env(**GDAL_ENV), rasterio.open(f"{prefix}/{ASSET_FILE[key]}.tif") as src:
            scale = 10 / src.res[0]  # 1 for 10 m bands, 0.5 for 20 m bands
            win = Window(col * scale, row * scale, size * scale, size * scale)
            data = src.read(1, window=win, out_shape=(size, size), resampling=Resampling.nearest)
            return key, data, src.crs, src.window_transform(win) if scale == 1 else None

    with ThreadPoolExecutor(max_workers=len(ASSET_FILE)) as pool:
        got = list(pool.map(one, list(ASSET_FILE)))
    out = {k: d for k, d, _, _ in got}
    crs, tr = next((c, t) for k, _, c, t in got if t is not None)
    out["worldcover"] = read_worldcover(crs, tr, (size, size))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", action="append", required=True, help="e.g. S2B_38RLQ_20261014")
    ap.add_argument("--windows", type=int, default=30, help="windows per scene")
    ap.add_argument("--size", type=int, default=300, help="window side in 10 m pixels")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--focus", choices=("built", "veg"), default="built", help="what a third of the windows centre on")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    assert set(ASSET_FILE) - {"scl"} == set(BANDS), "band list out of step with land.py"

    rng = np.random.default_rng(args.seed)
    arrays, meta = {}, []
    for scene in args.scene:
        for i, (r, c) in enumerate(pick_windows(scene, args.windows, args.size, rng, args.focus)):
            w = read_window(scene, r, c, args.size)
            if (w["red"] == 0).mean() > 0.5:
                continue
            for k, v in w.items():
                arrays[f"{scene}_{i}_{k}"] = v
            meta.append(f"{scene}_{i}")
            print(scene, i, r, c, "built-up share (WorldCover):", round(float((w["worldcover"] == 50).mean()), 3), flush=True)
    np.savez_compressed(args.out, windows=np.array(meta), **arrays)


if __name__ == "__main__":
    main()
