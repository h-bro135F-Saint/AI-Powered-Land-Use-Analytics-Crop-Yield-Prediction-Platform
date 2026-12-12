"""Download and parse GASTAT regional crop statistics for all 13 Saudi regions.

Source: General Authority for Statistics (GASTAT), Agricultural Production
Survey 2018-2021 and Agricultural Statistics 2023-2025 table workbooks
(https://www.stats.gov.sa, category "Agricultural Statistics"). Together they
give cultivated/harvested area and production by administrative region for
reference years 2017, 2018, 2020, 2021 and 2023-2025.

Output: machine-learning/yield_prediction/gastat_regional_yields.csv with
columns region, crop, year, area_ha, production_t, trees_fruitful, yield,
yield_unit, source. Yield is t/ha for field crops and kg per fruitful tree
for date palm (GASTAT does not publish palm area).

Usage:
  python machine-learning/preprocessing/fetch_gastat.py            # download into data/raw/gastat, then parse
  python machine-learning/preprocessing/fetch_gastat.py --parse-only
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "gastat"
OUT = ROOT / "machine-learning" / "yield_prediction" / "gastat_regional_yields.csv"
BASE = "https://www.stats.gov.sa/documents/20117"

# file -> (url, {crop: [sheet names]}). Sheets were read from each workbook's index.
FILES = {
    "s2018.xlsx": (
        f"{BASE}/2435259/Agriculture_Production_Survey_2018_EN.xlsx_fixed_2469705/cfea804c-5738-002c-c80f-fb5f669c4672",
        {"wheat": ["4"], "barley": ["5"], "tomato": ["13"], "potato": ["16"], "date_palm": ["24"]},
    ),
    "s2019.xlsx": (
        f"{BASE}/2435259/Agriculture_Production_Survey_2019_EN.xlsx_fixed_2469759/b25588a0-4469-6376-8b10-745ae4c6b713",
        {"wheat": ["4"], "barley": ["3"], "tomato": ["12"], "potato": ["15"], "date_palm": ["23"]},
    ),
    "s2020.xls": (
        f"{BASE}/2435259/Agricultural_Production_Survey_Publication_2020_EN_0.xls_fixed_2469783/116b9c39-d5e1-5f85-ee4d-c6964db0950c",
        {"wheat": ["3 "], "barley": ["4"], "potato": ["11"], "tomato": ["12", "16"], "date_palm": ["21"]},
    ),
    "s2021.xls": (
        f"{BASE}/2435259/Agricultural_Production_Survey_Publication_2021_EN_0.xls_fixed_2469609/8e8acd92-25f4-cac5-c084-71d628bba8a1",
        {"wheat": ["3"], "barley": ["4"], "potato": ["11"], "tomato": ["12", "16"], "date_palm": ["21"]},
    ),
    "s2023.xlsx": (
        f"{BASE}/2435259/Agriculture_Statistics_2023EN.xlsx_fixed_2469633/0d0ccc92-c777-76fe-2d52-b973aefbe9c4",
        {"wheat": ["1-3"], "potato": ["2-4"], "tomato": ["2-5"], "date_palm": ["5-1"]},
    ),
    "s2024.xlsx": (
        f"{BASE}/2435281/Agricultural_Statistics_2024__-_EN_%281%29.xlsx_fixed_9772471/6f736e19-245e-fda1-08bf-2aec5c9e3089",
        {"wheat": ["1-3"], "potato": ["2-3"], "tomato": ["2-5"], "date_palm": ["5-1"]},
    ),
    "s2025.xlsx": (
        f"{BASE}/2435281/Agricultural+Statistics+2025+-+EN+%282%29.xlsx/da9438b5-e363-c669-cf0a-f58491ce6d81",
        {"wheat": ["1-3"], "potato": ["2-3"], "tomato": ["2-5"], "date_palm": ["5-1"]},
    ),
}
# Newer workbooks repeat earlier years; the newest publication wins for a year.
PRIORITY = list(FILES)

REGIONS = {
    "riyadh": "Riyadh", "makkah": "Makkah", "madinah": "Madinah", "qassim": "Qassim",
    "eastern": "Eastern Province", "asir": "Asir", "aseer": "Asir", "tabuk": "Tabuk", "hail": "Hail",
    "northern borders": "Northern Borders", "jazan": "Jazan", "jizan": "Jazan", "najran": "Najran",
    "al-baha": "Al-Baha", "baha": "Al-Baha", "al-jouf": "Al-Jouf", "jouf": "Al-Jouf", "total": "Total",
}
# Where each region sits, as Hima asked for coverage of every side of the country.
ZONE = {
    "Riyadh": "central", "Qassim": "central", "Eastern Province": "east", "Makkah": "west", "Madinah": "west",
    "Tabuk": "north", "Hail": "north", "Al-Jouf": "north", "Northern Borders": "north",
    "Asir": "south", "Jazan": "south", "Najran": "south", "Al-Baha": "south",
}


def region_of(v) -> str | None:
    if not isinstance(v, str):
        return None
    s = v.strip().lower()
    if len(s) > 30:
        return None
    if s.startswith("total"):
        return "Total" if s in ("total", "total kingdom", "kingdom total") else None
    for k, name in REGIONS.items():
        if s == k or s.startswith(k) or (k != "total" and k in s and len(s) < 30):
            return name
    return None


def parse_sheet(path: Path, sheet: str) -> list[dict]:
    g = pd.read_excel(path, sheet_name=sheet, header=None)
    cells = [str(v) for v in g.values.flatten() if isinstance(v, str)]
    text = " ".join(cells).lower()
    dunum = bool(re.search(r"dunum|dunam|1000 m2|1000 square", text))
    title = next((c for c in cells if len(c) > 40 and ("region" in c.lower())), "")
    title_year = re.findall(r"(20\d\d)", title)

    reg_rows = {}
    for i in range(len(g)):
        for j in range(g.shape[1]):
            r = region_of(g.iat[i, j])
            if r:
                reg_rows[i] = (j, r)
                break
    if not reg_rows:
        return []
    first = min(reg_rows)
    # Column labels: header cells above the first region row; year cells fill rightwards (merged cells).
    labels = {j: "" for j in range(g.shape[1])}
    years = {j: None for j in range(g.shape[1])}
    for i in range(max(0, first - 6), first):
        cur_year = None
        for j in range(g.shape[1]):
            v = g.iat[i, j]
            if isinstance(v, (int, float)) and not pd.isna(v) and 2000 < v < 2100:
                cur_year = int(v)
            elif isinstance(v, str) and re.fullmatch(r"\s*20\d\d\s*", v):
                cur_year = int(v)
            elif isinstance(v, str):
                labels[j] += " " + v.lower()
            if cur_year:
                years[j] = cur_year
    cols_by_year: dict[int, dict] = {}
    for j, lab in labels.items():
        y = years[j] or (int(title_year[-1]) if title_year else None)
        if y is None:
            continue
        d = cols_by_year.setdefault(y, {})
        if "sold" in lab or "value" in lab or "productiv" in lab or "yield" in lab:
            continue
        if "fruitful" in lab:
            d["trees"] = j
        elif "harvest" in lab:
            d["harvested"] = j
        elif "cultivated" in lab and "number" not in lab:
            d["cultivated"] = j
        elif "production" in lab:
            d["production"] = j
    out = []
    for y, d in cols_by_year.items():
        if "production" not in d:
            continue
        area_col = d.get("harvested", d.get("cultivated"))
        for i, (_, region) in reg_rows.items():
            def num(c):
                if c is None:
                    return None
                v = pd.to_numeric(g.iat[i, c], errors="coerce")
                return None if pd.isna(v) else float(v)

            prod = num(d["production"])
            area = num(area_col)
            if area is not None and dunum:
                area /= 10.0
            out.append({"region": region, "year": y, "area_ha": area, "production_t": prod, "trees_fruitful": num(d.get("trees"))})
    return out


def download() -> None:
    import httpx

    RAW.mkdir(parents=True, exist_ok=True)
    for name, (url, _) in FILES.items():
        p = RAW / name
        if p.exists():
            continue
        print(f"Downloading {name} ...")
        r = httpx.get(url, timeout=120, follow_redirects=True)
        r.raise_for_status()
        p.write_bytes(r.content)


def parse() -> pd.DataFrame:
    rows = []
    for name, (_, sheets) in FILES.items():
        for crop, names in sheets.items():
            parts = [pd.DataFrame(parse_sheet(RAW / name, s)) for s in names]
            parts = [p for p in parts if not p.empty]
            if not parts:
                print(f"  {name} {crop}: nothing parsed")
                continue
            df = pd.concat(parts).groupby(["region", "year"], as_index=False).sum(min_count=1)
            df["crop"], df["source"] = crop, name
            rows.append(df)
    df = pd.concat(rows, ignore_index=True)
    df["rank"] = df["source"].map(PRIORITY.index)
    df = df.sort_values("rank").groupby(["region", "crop", "year"], as_index=False).last().drop(columns="rank")
    palm = df["crop"] == "date_palm"
    df["yield"] = (df["production_t"] / df["area_ha"]).where(~palm, df["production_t"] * 1000 / df["trees_fruitful"])
    df["yield_unit"] = ["kg/fruitful tree" if p else "t/ha" for p in palm]
    df = df[(df["yield"] > 0) & (df["production_t"] > 0)].copy()
    df["zone"] = df["region"].map(ZONE).fillna("national")
    df = df.sort_values(["crop", "region", "year"])
    cols = ["region", "zone", "crop", "year", "area_ha", "production_t", "trees_fruitful", "yield", "yield_unit", "source"]
    return df[cols].round(4)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parse-only", action="store_true")
    a = ap.parse_args()
    if not a.parse_only:
        download()
    df = parse()
    OUT.write_text(df.to_csv(index=False), encoding="utf-8")
    print(f"Wrote {len(df)} rows to {OUT}")
    print(df.pivot_table(index=["crop", "region"], columns="year", values="yield").round(2).to_string())


if __name__ == "__main__":
    main()
