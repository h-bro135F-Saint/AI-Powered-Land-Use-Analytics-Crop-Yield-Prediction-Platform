"""Date palm yield per fruitful palm, by region, from GASTAT.

FAOSTAT's national date palm yield (t/ha) swings by 20% or more between years
(12.9 t/ha in 2019, 10.1 in 2020, 8.1 in 2023) because FAO's harvested-area
figure for palms is revised and estimated; GASTAT's own count of fruitful palms
and production gives a steady ~58-60 kg per palm nationally. No model beat
"same as last year" on the FAOSTAT series (see EVALUATION.md, Date palm), so this
script gives the farmer a second, steadier figure: kg of dates per fruitful palm
in their region, which multiplied by their own palm count gives production.

Designs compared, each region-year predicted from earlier GASTAT years only:
  last          the region's latest kg/palm
  mean_last2    mean of the region's two latest years
  mean_all      mean of all earlier years
  national      the latest national kg/palm (no regional detail)
Scored on 2018, 2020, 2021 and 2023, the years with a fresh survey; GASTAT's
2024 and 2025 regional rates repeat 2023's, so scoring them would flatter "last".
The chosen design has the lowest mean |log(pred/actual)|. Its interval is a
percentile of its relative errors, at the lowest percentile whose leave-one-year-out
coverage (width from three years, checked on the fourth) reaches 80%: 2020's survey
moved some regions by 10-40%, so a plain 80th percentile under-covers.

    python machine-learning/yield_prediction/palm_per_tree.py
Writes machine-learning/saved_models/date_palm_per_tree.json.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CSV = HERE / "gastat_regional_yields.csv"
OUT = HERE.parent / "saved_models" / "date_palm_per_tree.json"
REPORT = HERE / "EVALUATION_DATE_PALM.md"
SCORED_YEARS = (2018, 2020, 2021, 2023)
MIN_TREES = 20_000
COVERAGE = 0.80


def main() -> None:
    r = pd.read_csv(CSV)
    r = r[(r["crop"] == "date_palm") & (r["region"] != "Total") & (r["trees_fruitful"] >= MIN_TREES)].copy()
    r["kg_palm"] = r["production_t"] / r["trees_fruitful"] * 1000
    by = r.pivot(index="year", columns="region", values="kg_palm").sort_index()
    nat = r.groupby("year").apply(lambda g: g["production_t"].sum() / g["trees_fruitful"].sum() * 1000)

    def designs(past: pd.DataFrame, t: int) -> dict:
        return {
            "last": past.ffill().iloc[-1],
            "mean_last2": past.tail(2).mean(),
            "mean_all": past.mean(),
            "national": pd.Series(nat[nat.index < t].iloc[-1], index=past.columns),
        }

    errors: dict[str, list[float]] = {}
    per_year: dict[str, dict] = {}
    for t in SCORED_YEARS:
        past, actual = by[by.index < t], by.loc[t]
        for name, pred in designs(past, t).items():
            e = np.abs(np.log(pred / actual)).dropna()
            errors.setdefault(name, []).extend(e.tolist())
            per_year.setdefault(name, {})[t] = round(float(e.mean()) * 100, 1)
    summary = {k: {"mean_error_pct": round(float(np.mean(v)) * 100, 1), "n": len(v), "by_year_pct": per_year[k]} for k, v in errors.items()}
    chosen = min(summary, key=lambda k: summary[k]["mean_error_pct"])
    # Errors of the chosen design per scored year, for leave-one-year-out calibration.
    by_year = {}
    for t in SCORED_YEARS:
        past, actual = by[by.index < t], by.loc[t]
        by_year[t] = np.abs(np.log(designs(past, t)[chosen] / actual)).dropna().to_numpy()

    def held_out_coverage(level: float) -> float:
        hits = n = 0
        for t, e in by_year.items():
            q_t = np.quantile(np.concatenate([v for s, v in by_year.items() if s != t]), level)
            hits += int((e <= q_t).sum()); n += len(e)
        return hits / n

    level = next(lv for lv in np.arange(COVERAGE, 1.0001, 0.01) if held_out_coverage(lv) >= COVERAGE)
    q = float(np.quantile(errors[chosen], level))
    covered = held_out_coverage(level)

    latest = by.ffill().iloc[-1]
    latest_year = {reg: int(by[reg].dropna().index.max()) for reg in by.columns}
    out = {
        "built": date.today().isoformat(),
        "source": "GASTAT Agricultural Production Survey 2018-2021 and Agricultural Statistics 2023-2025: production and fruitful palms by region",
        "chosen": chosen,
        "relative_q": round(q, 3),
        "nominal_coverage": COVERAGE,
        "scored_years": list(SCORED_YEARS),
        "designs": summary,
        "percentile_used": round(float(level), 2),
        "held_out_coverage": round(covered, 3),
        "national": {"kg_per_palm": round(float(nat.iloc[-1]), 1), "year": int(nat.index.max())},
        "by_region": {reg: {"kg_per_palm": round(float(latest[reg]), 1), "year": latest_year[reg], "years": int(by[reg].notna().sum())}
                      for reg in by.columns},
        "national_series": {int(y): round(float(v), 1) for y, v in nat.items()},
    }
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    REPORT.write_text(report(out), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("chosen", "relative_q", "percentile_used", "held_out_coverage", "national")}, indent=1))


def report(o: dict) -> str:
    rows = "\n".join(
        f"| {k}{' (chosen)' if k == o['chosen'] else ''} | {v['n']} | {v['mean_error_pct']} | "
        + " | ".join(str(v["by_year_pct"].get(y, "")) for y in o["scored_years"]) + " |"
        for k, v in sorted(o["designs"].items(), key=lambda kv: kv[1]["mean_error_pct"]))
    regions = "\n".join(f"| {r} | {v['kg_per_palm']} | {v['year']} | {v['years']} |" for r, v in sorted(o["by_region"].items()))
    nat = ", ".join(f"{y}: {v}" for y, v in o["national_series"].items())
    years = " | ".join(str(y) for y in o["scored_years"])
    return f"""# Date palm: dates per fruitful palm

Generated by `palm_per_tree.py` on {o['built']}. Source: {o['source']}.

## Why
No design beat "same as last year" on FAOSTAT's national date palm yield in t/ha (six designs, see
EVALUATION.md). That series jumps by 20% or more between years (12.9 t/ha in 2019, 10.1 in 2020,
8.1 in 2023) mostly because the palm area behind it is revised and estimated. GASTAT's count of fruitful
palms and production gives a much steadier national figure: {nat} kg per palm.
So the app also reports dates per fruitful palm in the farm's region, and production from the farmer's
own palm count when it is given.

## Backtest
Each region-year predicted from earlier GASTAT years only; error = mean |log(predicted / actual)| in %, by region.
Scored on the fresh survey years; 2024 and 2025 repeat 2023's regional rates, so they are left out.

| Design | n | Mean error % | {years} |
|---|---:|---:|{'---:|' * len(o['scored_years'])}
{rows}

Interval: ±{o['relative_q']:.0%}, the {int(round(o['percentile_used'] * 100))}th percentile of the chosen design's errors,
the lowest whose leave-one-year-out coverage reaches {int(o['nominal_coverage'] * 100)}% (it reaches {o['held_out_coverage']:.0%}).
2020's survey cut Al-Baha's figure from 47 to 26 kg; breaks like that fall outside the interval.

## Latest dates per fruitful palm (kg)
| Region | kg/palm | Year | Years of data |
|---|---:|---:|---:|
{regions}

National: {o['national']['kg_per_palm']} kg ({o['national']['year']}). Regions under {MIN_TREES:,} fruitful palms use the national figure.

## Limits
* This is still "same as last year", per palm instead of per hectare: no design forecasts the change better.
* GASTAT's regional per-palm rates barely move after 2023, so they may be carried forward estimates.
* A farm's own yield depends on variety, palm age, pollination and irrigation; the regional figure is a reference.
"""


if __name__ == "__main__":
    main()
