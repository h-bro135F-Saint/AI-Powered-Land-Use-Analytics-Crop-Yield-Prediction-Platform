"""Topsoil salinity at a map point, from the ISRIC 2016 global soil salinity map.

The map (Ivushkin et al. 2019, Remote Sensing of Environment 231, 111260; ~250 m,
CC-BY) gives each pixel an ECe class: <2, 2-4, 4-8, 8-16 and >16 dS/m. The bundled
file ``soil_data/saudi_salinity_2016.npz`` holds, for Saudi Arabia (lon 34-56,
lat 16-32.5), the count of native pixels in each class per block of 8 x 8 pixels
(about 2 km). A point's value is read from the 3 x 3 blocks around it (about
6 km across), and the expected ECe is the share-weighted mean of the class
mid-points, the same rule as the regional defaults in ``region_profiles``.

Rebuild with ``machine-learning/crop_recommendation/build_salinity_grid.py``.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np

GRID = Path(__file__).parent / "soil_data" / "saudi_salinity_2016.npz"
CLASSES = ("<2", "2-4", "4-8", "8-16", ">16")
MIDPOINTS = np.array([1.0, 3.0, 6.0, 12.0, 20.0])
SOURCE = (
    "Global soil salinity map 2016 (Ivushkin et al. 2019, ISRIC, ~250 m): expected topsoil ECe within ~3 km "
    "of the point (coarse, about 70% class accuracy; a lab ECe test is better)"
)


@lru_cache(maxsize=1)
def _grid():
    z = np.load(GRID)
    return z["counts"], float(z["x0"]), float(z["y0"]), float(z["cell"])


def point_salinity(lat: float, lon: float, radius_cells: int = 1) -> dict | None:
    """Expected ECe (dS/m) and class shares around a point, or None outside the map."""
    counts, x0, y0, cell = _grid()
    row = int((y0 - lat) // cell)
    col = int((lon - x0) // cell)
    if not (0 <= row < counts.shape[0] and 0 <= col < counts.shape[1]):
        return None
    win = counts[max(row - radius_cells, 0): row + radius_cells + 1, max(col - radius_cells, 0): col + radius_cells + 1]
    tot = win.reshape(-1, len(CLASSES)).sum(axis=0).astype(float)
    n = tot.sum()
    if n == 0:
        return None
    shares = tot / n
    return {
        "ece": round(float(shares @ MIDPOINTS), 1),
        "class_shares": {c: round(float(s), 3) for c, s in zip(CLASSES, shares)},
        "saline_share": round(float(shares[2:].sum()), 3),  # ECe >= 4 dS/m
        "year": 2016,
        "source": SOURCE,
    }
