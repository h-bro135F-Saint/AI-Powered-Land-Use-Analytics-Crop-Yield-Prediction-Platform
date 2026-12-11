"""Download FAOSTAT crop yields for the pilot crops and reference countries.

Source: FAOSTAT "Crops and livestock products" (QCL) bulk download, normalized.
Output: data/raw/agriculture/faostat_yields.csv with columns
country, iso3, crop, year, yield_t_ha, flag.

Usage: python machine-learning/preprocessing/fetch_faostat.py
"""
from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import httpx
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.ml.yield_features import COUNTRIES, FAOSTAT_ITEMS  # noqa: E402

URL = "https://bulks-faostat.fao.org/production/Production_Crops_Livestock_E_All_Data_(Normalized).zip"
YIELD_ELEMENTS = {5412: 1000.0, 5419: 10000.0}  # element code -> divisor to t/ha (kg/ha, hg/ha)
# FAOSTAT flags: A official, E estimated, I imputed, M missing, X from international org.
EXCLUDED_FLAGS = {"I", "M"}  # skip FAO's own imputations so we do not learn from model output


def main() -> None:
    out = ROOT / "data" / "raw" / "agriculture" / "faostat_yields.csv"
    print(f"Downloading {URL} ...")
    with httpx.stream("GET", URL, timeout=600, follow_redirects=True) as r:
        r.raise_for_status()
        buf = io.BytesIO(b"".join(r.iter_bytes()))
    with zipfile.ZipFile(buf) as z:
        name = next(n for n in z.namelist() if n.endswith(".csv") and "All_Data" in n)
        df = pd.read_csv(z.open(name), encoding="latin-1", low_memory=False)

    df = df[df["Area"].isin(COUNTRIES) & df["Item Code"].isin(FAOSTAT_ITEMS) & df["Element Code"].isin(YIELD_ELEMENTS)]
    flag = df["Flag"].fillna("A").astype(str)
    df = df[~flag.isin(EXCLUDED_FLAGS)].copy()
    df["yield_t_ha"] = df["Value"] / df["Element Code"].map(YIELD_ELEMENTS)
    df = df[df["yield_t_ha"] > 0]
    tidy = pd.DataFrame(
        {
            "country": df["Area"],
            "iso3": df["Area"].map(lambda a: COUNTRIES[a][0]),
            "crop": df["Item Code"].map(FAOSTAT_ITEMS),
            "year": df["Year"].astype(int),
            "yield_t_ha": df["yield_t_ha"].round(4),
            "flag": df["Flag"].fillna("A"),
        }
    ).sort_values(["crop", "country", "year"])
    out.parent.mkdir(parents=True, exist_ok=True)
    tidy.to_csv(out, index=False)
    print(f"Wrote {len(tidy)} rows to {out}")
    print(tidy.groupby("crop")["country"].nunique().rename("countries").to_string())


if __name__ == "__main__":
    main()
