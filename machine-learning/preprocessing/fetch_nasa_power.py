"""Download NASA POWER monthly climate for each reference country point.

Writes cached JSON under data/raw/weather/ (one file per point) through the
same client the API uses.

Usage: python machine-learning/preprocessing/fetch_nasa_power.py [start_year] [end_year]
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.ml.yield_features import COUNTRIES  # noqa: E402
from app.services.weather import fetch_monthly  # noqa: E402


def main() -> None:
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 1990
    end = int(sys.argv[2]) if len(sys.argv) > 2 else date.today().year - 1
    for country, (_, lat, lon) in COUNTRIES.items():
        months = fetch_monthly(lat, lon, start, end)
        print(f"{country:28s} {len(months):4d} months")


if __name__ == "__main__":
    main()
