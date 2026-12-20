"""Sentinel-2 tiles used to train and test land classification, by region.

One or two MGRS tiles per Saudi region, chosen around towns and farms, plus
landscapes where index rules are most likely to slip: coast (sabkha, tidal
flats, mangroves), escarpment mountains (terrain shadow) and sand seas.
"""
from __future__ import annotations

# tile -> (region, landscape, place)
TILES: dict[str, tuple[str, str, str]] = {
    "38RPN": ("Riyadh", "inland", "Riyadh city and farms to the south"),
    "38RLQ": ("Qassim", "inland", "Buraydah"),
    "38RLP": ("Qassim", "inland", "Unaizah"),
    "38RMP": ("Qassim", "inland", "Al-Mithnab"),
    "39RUJ": ("Eastern Province", "inland", "Al-Ahsa oasis"),
    "39RVK": ("Eastern Province", "coast", "Dammam and Qatif coast"),
    "37QED": ("Makkah", "coast", "Jeddah coast"),
    "37QFD": ("Makkah", "mountain", "Taif"),
    "37REH": ("Madinah", "inland", "Madinah"),
    "37RBM": ("Tabuk", "inland", "Tabuk"),
    "37RGL": ("Hail", "inland", "Hail"),
    "37RFP": ("Al-Jouf", "inland", "Sakaka"),
    "37RFM": ("Al-Jouf", "sand", "An Nafud sand sea"),
    "37RFQ": ("Northern Borders", "inland", "Arar"),
    "38QKF": ("Asir", "mountain", "Abha and Khamis Mushait"),
    "38QKD": ("Jazan", "coast", "Jazan coast and plain"),
    "38QME": ("Najran", "inland", "Najran"),
    "38QPF": ("Najran", "sand", "Rub al Khali edge"),
    "37QGC": ("Al-Baha", "mountain", "Al-Baha"),
}


def tile_of(scene: str) -> str:
    return scene.split("_")[1]


def region_of(scene: str) -> str:
    return TILES[tile_of(scene)][0]


def landscape_of(scene: str) -> str:
    return TILES[tile_of(scene)][1]
