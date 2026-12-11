"""Train and evaluate the crop yield model.

Data: FAOSTAT country yields (fetch_faostat.py) joined with NASA POWER monthly
climate over each crop's growing season at a reference point per country
(fetch_nasa_power.py). One row = crop × country × harvest year.

Evaluation, all on data the model never saw:
  * temporal holdout: train on harvest years <= SPLIT_YEAR, test on later years;
  * leave-one-country-out: how well the model transfers to a country it has
    not seen, which is the realistic case for a new region;
  * Saudi rows of the temporal test set reported separately.
Every model is compared with two simple baselines (last year's yield, and the
3-year mean). Prediction intervals come from split-conformal calibration on
relative residuals, and their coverage is checked on the test years.

Usage:
  python machine-learning/yield_prediction/train.py            # uses data/raw/*
  python machine-learning/yield_prediction/train.py --fetch    # downloads first
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import RidgeCV
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBRegressor

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.ml.yield_features import (  # noqa: E402
    CATEGORICAL_FEATURES,
    COUNTRIES,
    NUMERIC_FEATURES,
    feature_row,
    season_climate,
)
from app.services.weather import fetch_monthly  # noqa: E402

SPLIT_YEAR = 2015  # train <= 2015, test 2016+
CALIB_YEARS = (2011, 2015)  # calibration slice for the interval (inside training years)
COVERAGE = 0.80
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
TARGET = "yield_t_ha"
SEED = 42


def build_dataset(faostat_csv: Path, start_year: int, end_year: int) -> pd.DataFrame:
    fao = pd.read_csv(faostat_csv)
    rows = []
    for country, (iso3, lat, lon) in COUNTRIES.items():
        monthly = fetch_monthly(lat, lon, start_year, end_year)
        sub = fao[fao["country"] == country]
        for crop, g in sub.groupby("crop"):
            series = g.set_index("year")[TARGET].sort_index()
            for year, y in series.items():
                prev = [series.get(year - k) for k in (1, 2, 3)]
                if prev[0] is None or any(p is None for p in prev) or any(pd.isna(p) for p in prev):
                    continue  # need three previous non-imputed years
                clim = season_climate(monthly, crop, int(year))
                if clim is None:
                    continue
                r = feature_row(crop, int(year), float(prev[0]), float(np.mean(prev)), clim)
                r.update({"country": country, "iso3": iso3, TARGET: float(y)})
                rows.append(r)
    return pd.DataFrame(rows)


def make_models() -> dict[str, Pipeline]:
    def pipe(est, scale: bool) -> Pipeline:
        pre = ColumnTransformer(
            [
                ("num", StandardScaler() if scale else "passthrough", NUMERIC_FEATURES),
                ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
            ]
        )
        return Pipeline([("pre", pre), ("model", est)])

    return {
        "ridge": pipe(RidgeCV(alphas=np.logspace(-3, 3, 13)), True),
        "random_forest": pipe(RandomForestRegressor(n_estimators=500, min_samples_leaf=3, random_state=SEED, n_jobs=-1), False),
        "xgboost": pipe(
            XGBRegressor(n_estimators=400, max_depth=4, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8, random_state=SEED),
            False,
        ),
    }


def metrics(y, p) -> dict:
    y, p = np.asarray(y), np.asarray(p)
    return {
        "n": int(len(y)),
        "mae": round(float(mean_absolute_error(y, p)), 3),
        "rmse": round(float(np.sqrt(mean_squared_error(y, p))), 3),
        "r2": round(float(r2_score(y, p)), 3) if len(y) > 1 else None,
        "mape_pct": round(float(np.mean(np.abs(y - p) / np.maximum(y, 1e-6)) * 100), 1),
    }


def baselines(df: pd.DataFrame) -> dict:
    return {"baseline_last_year": metrics(df[TARGET], df["yield_lag1"]), "baseline_3yr_mean": metrics(df[TARGET], df["yield_lag3_mean"])}


def conformal_q(model: Pipeline, train: pd.DataFrame) -> float:
    lo, hi = CALIB_YEARS
    fit = train[train["year"] < lo]
    cal = train[(train["year"] >= lo) & (train["year"] <= hi)]
    m = make_models()[model]
    m.fit(fit[FEATURES], fit[TARGET])
    pred = m.predict(cal[FEATURES])
    rel = np.abs(cal[TARGET].to_numpy() - pred) / np.maximum(pred, 1e-6)
    n = len(rel)
    k = min(int(np.ceil((n + 1) * COVERAGE)) - 1, n - 1)
    return float(np.sort(rel)[k])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true", help="download FAOSTAT first")
    ap.add_argument("--start-year", type=int, default=1990)
    ap.add_argument("--end-year", type=int, default=date.today().year - 1)
    args = ap.parse_args()

    faostat_csv = ROOT / "data" / "raw" / "agriculture" / "faostat_yields.csv"
    if args.fetch or not faostat_csv.exists():
        sys.path.insert(0, str(ROOT / "machine-learning" / "preprocessing"))
        import fetch_faostat

        fetch_faostat.main()

    df = build_dataset(faostat_csv, args.start_year, args.end_year)
    if df.empty:
        sys.exit("No training rows: check the FAOSTAT and NASA POWER downloads.")
    training_csv = ROOT / "data" / "training" / "crop_yield.csv"
    training_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(training_csv, index=False)
    print(f"Dataset: {len(df)} rows, {df['country'].nunique()} countries, {df['crop'].nunique()} crops -> {training_csv}")

    train, test = df[df["year"] <= SPLIT_YEAR], df[df["year"] > SPLIT_YEAR]
    if len(test) < 20:
        sys.exit("Too few test rows after the temporal split.")
    saudi_test = test[test["iso3"] == "SAU"]

    report: dict = {"temporal_test": baselines(test), "saudi_temporal_test": baselines(saudi_test) if len(saudi_test) else {}, "leave_country_out": {}}
    fitted = {}
    for name, model in make_models().items():
        model.fit(train[FEATURES], train[TARGET])
        fitted[name] = model
        report["temporal_test"][name] = metrics(test[TARGET], model.predict(test[FEATURES]))
        if len(saudi_test):
            report["saudi_temporal_test"][name] = metrics(saudi_test[TARGET], model.predict(saudi_test[FEATURES]))
        # Leave-one-country-out: pooled out-of-country predictions.
        ys, ps = [], []
        for c in df["country"].unique():
            tr, te = df[df["country"] != c], df[df["country"] == c]
            m = make_models()[name]
            m.fit(tr[FEATURES], tr[TARGET])
            ys += list(te[TARGET])
            ps += list(m.predict(te[FEATURES]))
        report["leave_country_out"][name] = metrics(ys, ps)

    ys, ps = [], []
    for c in df["country"].unique():
        te = df[df["country"] == c]
        ys += list(te[TARGET])
        ps += list(te["yield_lag1"])
    report["leave_country_out"]["baseline_last_year"] = metrics(ys, ps)

    best = min(fitted, key=lambda n: report["temporal_test"][n]["mae"])
    beats_baseline = report["temporal_test"][best]["mae"] < report["temporal_test"]["baseline_last_year"]["mae"]
    print(json.dumps(report, indent=2))
    print(f"Best model on temporal test MAE: {best}. Beats last-year baseline: {beats_baseline}")

    q = conformal_q(best, train)
    p_test = fitted[best].predict(test[FEATURES])
    inside = np.abs(test[TARGET].to_numpy() - p_test) <= q * p_test
    coverage = float(inside.mean())

    # Final model: refit on all years so the API uses the most recent data.
    final = make_models()[best]
    final.fit(df[FEATURES], df[TARGET])
    imp = permutation_importance(fitted[best], test[FEATURES], test[TARGET], n_repeats=10, random_state=SEED, scoring="neg_mean_absolute_error")
    importance = sorted(
        ({"feature": f, "importance": round(float(v), 4)} for f, v in zip(FEATURES, imp.importances_mean)),
        key=lambda d: d["importance"],
        reverse=True,
    )

    fao = pd.read_csv(faostat_csv)
    sau = fao[fao["iso3"] == "SAU"]
    saudi_history = {crop: {str(int(y)): float(v) for y, v in g.set_index("year")[TARGET].sort_index().tail(10).items()} for crop, g in sau.groupby("crop")}

    version = datetime.now(timezone.utc).strftime("%Y%m%d")
    meta = {
        "model_name": best,
        "version": f"yield-{best}-{version}",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "features": FEATURES,
        "rows": int(len(df)),
        "countries": sorted(df["country"].unique().tolist()),
        "crops": sorted(df["crop"].unique().tolist()),
        "split_year": SPLIT_YEAR,
        "test_metrics": report["temporal_test"],
        "saudi_test_metrics": report["saudi_temporal_test"],
        "leave_country_out": report["leave_country_out"],
        "beats_last_year_baseline": bool(beats_baseline),
        "interval": {"method": "split-conformal, relative residuals", "relative_q": round(q, 4), "nominal_coverage": COVERAGE, "test_coverage": round(coverage, 3)},
        "feature_importance": importance,
        "saudi_history": saudi_history,
        "sources": ["FAOSTAT QCL (non-imputed yields)", "NASA POWER monthly (AG community)"],
    }
    out_dir = ROOT / "machine-learning" / "saved_models"
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(final, out_dir / "yield_model.joblib")
    (out_dir / "yield_model.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    write_report(meta, ROOT / "machine-learning" / "yield_prediction" / "EVALUATION.md")
    print(f"Saved model and metadata to {out_dir}")


def write_report(meta: dict, path: Path) -> None:
    def table(block: dict) -> str:
        lines = ["| Model | n | MAE (t/ha) | RMSE | R² | MAPE % |", "|---|---:|---:|---:|---:|---:|"]
        for name, m in block.items():
            lines.append(f"| {name} | {m['n']} | {m['mae']} | {m['rmse']} | {m['r2']} | {m['mape_pct']} |")
        return "\n".join(lines)

    iv = meta["interval"]
    text = f"""# Yield model evaluation

Generated by `train.py` on {meta['trained_at'][:10]}. Selected model: **{meta['model_name']}** ({meta['version']}).
Rows: {meta['rows']} (crop × country × year), crops: {', '.join(meta['crops'])}.

## Temporal holdout (train ≤ {meta['split_year']}, test after)
{table(meta['test_metrics'])}

## Saudi Arabia rows of the temporal test
{table(meta['saudi_test_metrics']) if meta['saudi_test_metrics'] else 'No Saudi rows in the test years.'}

## Leave-one-country-out
{table(meta['leave_country_out'])}

Beats the last-year baseline on the temporal test: **{meta['beats_last_year_baseline']}**.

## Prediction interval
{iv['method']}: ±{iv['relative_q'] * 100:.1f}% of the prediction for {iv['nominal_coverage']:.0%} nominal coverage.
Coverage on the test years: {iv['test_coverage']:.1%}.

## Limitations
* Targets are national yields from FAOSTAT, so the model predicts a regional-level expectation, not a field yield.
* Climate comes from one reference point per country, which is coarse for large countries.
* Lagged yields carry most of the signal; climate adds the season-to-season adjustment.
"""
    path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
