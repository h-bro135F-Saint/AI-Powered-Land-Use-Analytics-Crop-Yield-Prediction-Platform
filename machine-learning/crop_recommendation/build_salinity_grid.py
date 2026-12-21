"""Build backend/app/services/soil_data/saudi_salinity_2016.npz.

Reads the ISRIC 2016 global soil salinity map (Ivushkin et al. 2019, ~250 m, CC-BY)
for Saudi Arabia (lon 34-56, lat 16-32.5) straight from files.isric.org (two
global tiles split at 40.7678 E, same rows and pixel size), and stores, per block
of 8 x 8 native pixels (~2 km), how many pixels fall in each ECe class
(0: <2, 1: 2-4, 2: 4-8, 3: 8-16, 4: >16 dS/m). About 400 KB.

    python machine-learning/crop_recommendation/build_salinity_grid.py
"""
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import from_bounds

URL = "/vsicurl/https://files.isric.org/public/global_soil_salinity/salmap2016/salMap2016-0000000000-{}.tif"
SPLIT = 40.767793381554185
W, S, E, N = 34.0, 16.0, 56.0, 32.5
BLOCK = 8
OUT = Path(__file__).resolve().parents[2] / "backend" / "app" / "services" / "soil_data" / "saudi_salinity_2016.npz"


def main() -> None:
    parts, origin = [], None
    for col, (w, e) in (("0000065536", (W, SPLIT)), ("0000098304", (SPLIT, E))):
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"), rasterio.open(URL.format(col)) as ds:
            win = from_bounds(w, S, e, N, ds.transform).round_offsets().round_lengths()
            parts.append(ds.read(1, window=win).astype(np.int8))
            tr = ds.window_transform(win)
            origin = origin or (tr.c, tr.f, ds.res[0])
    full = np.concatenate(parts, axis=1)
    x0, y0, res = origin
    h, w = (full.shape[0] // BLOCK) * BLOCK, (full.shape[1] // BLOCK) * BLOCK
    f = full[:h, :w].reshape(h // BLOCK, BLOCK, w // BLOCK, BLOCK)
    counts = np.stack([(f == c).sum(axis=(1, 3)) for c in range(5)], axis=-1).astype(np.uint8)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT, counts=counts, x0=x0, y0=y0, cell=res * BLOCK,
                        source="ISRIC global soil salinity map 2016 (Ivushkin et al. 2019), class counts per 8x8 native pixels")
    print(OUT, counts.shape)


if __name__ == "__main__":
    main()
