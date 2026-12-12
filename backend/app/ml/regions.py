"""Saudi administrative regions, grouped by side of the country.

Centroids are approximate geographic centres, used only to pick the region
for a map point when the user does not choose one. Points near a border can
land in the neighbouring region; the API reports which region it used.
"""
from __future__ import annotations

import math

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


def nearest_region(lat: float, lon: float) -> str:
    def d(c):
        _, _, la, lo = REGIONS[c]
        return math.hypot(lat - la, (lon - lo) * math.cos(math.radians(lat)))

    return min(REGIONS, key=d)


def resolve_region(region: str | None, lat: float, lon: float) -> tuple[str, str]:
    """(region name, how it was chosen)."""
    if region:
        for name, (ar, *_rest) in REGIONS.items():
            if region.strip().lower() in (name.lower(), ar):
                return name, "chosen"
        raise KeyError(f"Unknown region '{region}'. Use one of: {', '.join(REGIONS)}")
    return nearest_region(lat, lon), "nearest region to the map point"
