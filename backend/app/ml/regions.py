"""Saudi administrative regions, grouped by side of the country.

A map point is placed in a region by its outline (Natural Earth admin-1,
simplified, in services/report_assets/saudi_regions.json). Points just outside
every outline (the coast, simplification slivers) take the region whose outline
is closest. Centroids are a last resort when the outlines are missing. The
outlines are simplified, so points within a few km of a border can still land
in the neighbouring region; the API reports which region it used.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

_OUTLINES = Path(__file__).resolve().parents[1] / "services" / "report_assets" / "saudi_regions.json"

# name -> (Arabic name, zone, centroid lat, centroid lon)
REGIONS: dict[str, tuple[str, str, float, float]] = {
    "Riyadh": ("الرياض", "central", 23.6, 45.9),
    "Qassim": ("القصيم", "central", 26.1, 43.4),
    "Eastern Province": ("المنطقة الشرقية", "east", 23.5, 50.5),
    "Makkah": ("مكة المكرمة", "west", 21.6, 40.9),
    "Madinah": ("المدينة المنورة", "west", 24.9, 39.4),
    "Tabuk": ("تبوك", "north", 27.9, 37.4),
    "Hail": ("حائل", "north", 27.4, 41.9),
    "Al-Jouf": ("الجوف", "north", 29.9, 39.3),
    "Northern Borders": ("الحدود الشمالية", "north", 30.3, 42.0),
    "Asir": ("عسير", "south", 19.1, 42.9),
    "Jazan": ("جازان", "south", 17.1, 42.8),
    "Najran": ("نجران", "south", 18.4, 46.7),
    "Al-Baha": ("الباحة", "south", 20.1, 41.5),
}


# A representative farming or town area per region: where the map goes when a
# region is chosen on the Land page. (label, lat, lon)
REGION_SITES: dict[str, tuple[str, float, float]] = {
    "Riyadh": ("Al-Kharj farms", 24.15, 47.30),
    "Qassim": ("Buraydah", 26.33, 43.97),
    "Eastern Province": ("Al-Ahsa oasis", 25.42, 49.62),
    "Makkah": ("Taif", 21.27, 40.42),
    "Madinah": ("Madinah palm groves", 24.47, 39.61),
    "Tabuk": ("Tabuk", 28.38, 36.57),
    "Hail": ("Hail", 27.52, 41.69),
    "Al-Jouf": ("Sakaka", 29.97, 40.20),
    "Northern Borders": ("Arar", 30.97, 41.02),
    "Asir": ("Abha", 18.22, 42.51),
    "Jazan": ("Sabya plain", 17.15, 42.63),
    "Najran": ("Najran", 17.49, 44.13),
    "Al-Baha": ("Al-Baha", 20.01, 41.47),
}


# Where the land-analysis map goes for a region, when the representative site
# above is a town centre. Points checked on Sentinel-2 (December 2026) to sit on
# irrigated farmland, so a first analysis shows fields rather than streets.
LAND_SITES: dict[str, tuple[str, float, float]] = {
    "Qassim": ("Al-Khabra farms", 26.22, 43.62),
    "Riyadh": ("Wadi Al-Dawasir farms", 20.45, 44.95),
    "Jazan": ("Sabya plain farms", 17.00, 42.75),
}


def region_list() -> list[dict]:
    """All 13 regions with their zone and representative site, for pickers."""
    out = []
    for name, (ar, zone, _, _) in REGIONS.items():
        label, lat, lon = REGION_SITES[name]
        land_label, land_lat, land_lon = LAND_SITES.get(name, (label, lat, lon))
        out.append({
            "name": name, "name_ar": ar, "zone": zone,
            "site": {"label": label, "latitude": lat, "longitude": lon},
            "land_site": {"label": land_label, "latitude": land_lat, "longitude": land_lon},
        })
    return out


@lru_cache(maxsize=1)
def _outlines() -> dict[str, list[list[list[float]]]]:
    try:
        regions = json.loads(_OUTLINES.read_text())["regions"]
    except (OSError, ValueError, KeyError):
        return {}
    return {k: v for k, v in regions.items() if k in REGIONS}


def _inside(lon: float, lat: float, ring: list[list[float]]) -> bool:
    """Ray casting point-in-polygon on a ring of [lon, lat] vertices."""
    hit = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            hit = not hit
        j = i
    return hit


def _segment_distance(lon: float, lat: float, a: list[float], b: list[float]) -> float:
    k = math.cos(math.radians(lat))
    ax, ay, bx, by, px = a[0] * k, a[1], b[0] * k, b[1], lon * k
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (lat - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), lat - (ay + t * dy))


def nearest_region(lat: float, lon: float) -> str:
    """The region whose outline contains the point, else the closest outline."""
    shapes = _outlines()
    if not shapes:
        def d(c):
            _, _, la, lo = REGIONS[c]
            return math.hypot(lat - la, (lon - lo) * math.cos(math.radians(lat)))

        return min(REGIONS, key=d)
    for name, rings in shapes.items():
        if any(_inside(lon, lat, ring) for ring in rings):
            return name

    def gap(name: str) -> float:
        return min(
            _segment_distance(lon, lat, ring[i - 1], ring[i]) for ring in shapes[name] for i in range(len(ring))
        )

    return min(shapes, key=gap)


def resolve_region(region: str | None, lat: float, lon: float) -> tuple[str, str]:
    """(region name, how it was chosen)."""
    if region:
        for name, (ar, *_rest) in REGIONS.items():
            if region.strip().lower() in (name.lower(), ar):
                return name, "chosen"
        raise KeyError(f"Unknown region '{region}'. Use one of: {', '.join(REGIONS)}")
    return nearest_region(lat, lon), "nearest region to the map point"
