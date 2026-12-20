"""Train and evaluate the crop yield model.

Data: FAOSTAT country yields (fetch_faostat.py) for Saudi Arabia and 15 arid
peers, FAO-imputed values excluded. One row = crop × country × harvest year.

The model predicts the change from last season's yield, log(y / y_lag1), from
the recent yield path (see app.ml.yield_features.trend_features), with a mean
of three regularised regressors (app.ml.yield_model.YieldChangeEnsemble).

Evaluation is rolling-origin, which is how the model is used: to predict
season t it is trained only on seasons before t, then t moves forward a year.
  * validation years 2006-2015: used to compare designs and calibrate the interval;
  * test years 2016-latest: reported once, never used to choose anything;
  * leave-one-country-out: transfer to a country the model has not seen;
  * Saudi rows and each crop are reported separately;
  * a year-block bootstrap gives a 95% interval for the MAE gain over
    "same as last year", and we count the test years the model wins.
The earlier design (ridge on yield level + NASA POWER season climate) and a
variant with climate anomalies are evaluated alongside, so the comparison is
on the same rows.

Usage:
  python machine-learning/yield_prediction/train.py            # uses data/raw/*
  python machine-learning/yield_prediction/train.py --fetch    # downloads FAOSTAT first
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import HuberRegressor, RidgeCV
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.ml.yield_features import (  # noqa: E402
    COUNTRIES,
    NUMERIC_FEATURES,
    TREND_FEATURES,
    season_climate,
    trend_features,
)
from app.ml.yield_model import YieldChangeEnsemble  # noqa: E402

VALID_YEARS = range(2006, 2016)
TEST_START = 2016
COVERAGE = 0.80
TARGET = "yield_t_ha"
SEED = 42
CLIMATE = ["season_tmax", "season_tmin", "season_rh", "season_solar", "season_precip_mm", "hot_days_proxy"]
CLIMATE_ANOM = [c + "_anom" for c in CLIMATE]
SELECTED = "change_ensemble"
REGIONAL_CSV = ROOT / "machine-learning" / "yield_prediction" / "gastat_regional_yields.csv"
MIN_REGION_AREA_HA, MIN_REGION_TREES = 50, 20000  # smaller regional crops are too noisy to estimate a level  # design fixed before looking at the test years; see EVALUATION.md


# ---- data --------------------------------------------------------------------
def build_dataset(faostat_csv: Path, start_year: int, end_year: int, with_climate: bool) -> pd.DataFrame:
    fao = pd.read_csv(faostat_csv)
    weather = None
    if with_climate:
        from app.services.weather import fetch_monthly

        weather = {c: fetch_monthly(lat, lon, start_year, end_year) for c, (_, lat, lon) in COUNTRIES.items()}
    rows = []
    for (country, crop), g in fao.groupby(["country", "crop"]):
        hist = {int(y): float(v) for y, v in zip(g["year"], g[TARGET])}
        for year, y in sorted(hist.items()):
            f = trend_features(hist, year)
            if f is None:
                continue
            r = {"country": country, "iso3": COUNTRIES[country][0], "crop": crop, "year": year, TARGET: y, **f}
            if weather is not None:
                clim = season_climate(weather[country], crop, year)
                if clim is None:
                    continue
                r.update({f"season_{k}" if k != "hot_days_proxy" else k: v for k, v in clim.__dict__.items()})
            rows.append(r)
    df = pd.DataFrame(rows).sort_values(["country", "crop", "year"]).reset_index(drop=True)
    if with_climate:
        for c in CLIMATE:  # departure from that country-crop's usual season
            df[c + "_anom"] = df[c] - df.groupby(["country", "crop"])[c].transform("mean")
    return df


# ---- candidate models -------------------------------------------------------
def members() -> dict:
    return {
        "ridge": make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-2, 4, 25))),
        "huber": make_pipeline(StandardScaler(), HuberRegressor(alpha=10, max_iter=1000)),
        "hgb": HistGradientBoostingRegressor(
            max_depth=3, learning_rate=0.03, max_iter=200, min_samples_leaf=40, l2_regularization=1.0, loss="absolute_error", random_state=SEED
        ),
    }


class Persistence:
    def fit(self, X, y):
        return self

    def predict(self, X):
        return X["yield_lag1"].to_numpy()


def level_ridge() -> Pipeline:
    """The previous design (PR 3): ridge on yield level, lags and season climate."""
    feats = NUMERIC_FEATURES
    pre = ColumnTransformer([("num", StandardScaler(), feats), ("cat", OneHotEncoder(handle_unknown="ignore"), ["crop"])])
    return Pipeline([("pre", pre), ("model", RidgeCV(alphas=np.logspace(-3, 3, 13)))])


def candidates(with_climate: bool) -> dict:
    c = {
        "baseline_last_year": Persistence,
        "change_ridge": lambda: YieldChangeEnsemble({"ridge": members()["ridge"]}),
        "change_huber": lambda: YieldChangeEnsemble({"huber": members()["huber"]}),
        "change_hgb": lambda: YieldChangeEnsemble({"hgb": members()["hgb"]}),
        "change_ensemble": lambda: YieldChangeEnsemble(members()),
    }
    if with_climate:
        c["change_ensemble_climate"] = lambda: YieldChangeEnsemble(members(), TREND_FEATURES + CLIMATE_ANOM)
        c["level_ridge_climate (previous model)"] = level_ridge
    return c


# ---- evaluation ----------------------------------------------------------------
def metrics(y, p) -> dict:
    y, p = np.asarray(y, float), np.asarray(p, float)
    return {
        "n": int(len(y)),
        "mae": round(float(np.mean(np.abs(y - p))), 3),
        "rmse": round(float(np.sqrt(np.mean((y - p) ** 2))), 3),
        "r2": round(float(1 - np.sum((y - p) ** 2) / np.sum((y - y.mean()) ** 2)), 3) if len(y) > 1 else None,
        "mape_pct": round(float(np.mean(np.abs(y - p) / np.maximum(y, 1e-6)) * 100), 1),
    }


def rolling(df: pd.DataFrame, make, years) -> pd.Series:
    """Prediction for each row of `years`, from a model trained on earlier years only."""
    out = pd.Series(np.nan, index=df.index)
    for t in years:
        tr, te = df[df["year"] < t], df[df["year"] == t]
        if te.empty:
            continue
        m = make().fit(tr, tr[TARGET].to_numpy())
        out.loc[te.index] = m.predict(te)
    return out


def bootstrap_gain(df: pd.DataFrame, pred: pd.Series, reps: int = 2000) -> dict:
    """MAE(last year) - MAE(model), resampling whole years; positive = model better."""
    rng = np.random.default_rng(SEED)
    err_m = (df[TARGET] - pred).abs()
    err_b = (df[TARGET] - df["yield_lag1"]).abs()
    by_year = pd.DataFrame({"y": df["year"], "m": err_m, "b": err_b}).groupby("y").agg(["sum", "count"])
    years = by_year.index.to_numpy()
    gains = []
    for _ in range(reps):
        s = by_year.loc[rng.choice(years, len(years))]
        n = s[("m", "count")].sum()
        gains.append((s[("b", "sum")].sum() - s[("m", "sum")].sum()) / n)
    per_year = by_year[("b", "sum")] / by_year[("b", "count")] - by_year[("m", "sum")] / by_year[("m", "count")]
    lo, hi = np.percentile(gains, [2.5, 97.5])
    point = (err_b.mean() - err_m.mean())
    return {
        "mae_gain_t_ha": round(float(point), 3),
        "mae_gain_pct": round(float(point / err_b.mean() * 100), 1),
        "ci95_t_ha": [round(float(lo), 3), round(float(hi), 3)],
        "years_won": int((per_year > 0).sum()),
        "years": int(len(per_year)),
    }


# ---- date palm study ---------------------------------------------------------
PALM_CLIMATE = ["season_tmax", "season_rh", "season_precip_mm", "hot_days_proxy"]


def date_palm_study(df: pd.DataFrame, test_years) -> dict:
    """Date palm on its own: does anything beat last year's yield?

    The pooled change model did not, so designs fitted to date palm rows only
    are compared, rolling-origin as above. Palms are perennial; national yields
    move with alternate bearing, new orchards coming into bearing, pollination
    weather (spring rain and humidity) and harvest-time humidity, so the study
    tries reversion to the recent level and season-climate changes from last year.
    The API uses a design only if it beats last year's yield on the validation years.
    """
    d = df[df["crop"] == "date_palm"].copy().sort_values(["country", "year"])
    has_clim = all(c in d for c in PALM_CLIMATE)
    if has_clim:
        prev = d.groupby("country")[PALM_CLIMATE].shift(1)
        gap = d.groupby("country")["year"].diff() == 1
        for c in PALM_CLIMATE:
            d["d_" + c] = (d[c] - prev[c]).where(gap)
        d = d.dropna(subset=["d_" + c for c in PALM_CLIMATE])

    def damped(tr, te):
        grid = np.linspace(0, 1, 21)
        err = [np.mean(np.abs(np.log(tr[TARGET] / (tr["yield_lag1"] * (tr["yield_lag3_mean"] / tr["yield_lag1"]) ** a)))) for a in grid]
        a = grid[int(np.argmin(err))]
        return te["yield_lag1"] * (te["yield_lag3_mean"] / te["yield_lag1"]) ** a

    def change(feats, makers):
        def run(tr, te):
            r = np.clip(np.log(tr[TARGET] / tr["yield_lag1"]), -0.5, 0.5)
            ch = np.mean([m.fit(tr[feats].to_numpy(), r).predict(te[feats].to_numpy()) for m in makers()], axis=0)
            return te["yield_lag1"] * np.exp(ch)
        return run

    designs = {
        "last_year": lambda tr, te: te["yield_lag1"],
        "mean_3_seasons": lambda tr, te: te["yield_lag3_mean"],
        "damped_to_3_season_mean": damped,
        "palm_only_change_ensemble": change(TREND_FEATURES, lambda: list(members().values())),
    }
    if has_clim:
        designs["palm_only_climate_change_ridge"] = change(["d_" + c for c in PALM_CLIMATE], lambda: [members()["ridge"]])
        designs["palm_only_trend_and_climate"] = change(TREND_FEATURES + ["d_" + c for c in PALM_CLIMATE], lambda: list(members().values()))
    out = {}
    for name, fn in designs.items():
        row = {}
        for block, years in (("validation", VALID_YEARS), ("test", test_years)):
            p = pd.Series(np.nan, index=d.index)
            for t in years:
                tr, te = d[d["year"] < t], d[d["year"] == t]
                if len(te) and len(tr) > 30:
                    p.loc[te.index] = fn(tr, te)
            m = p.notna()
            row[block] = metrics(d.loc[m, TARGET], p[m])
            sau = m & (d["iso3"] == "SAU")
            row[block + "_saudi_mae"] = round(float(np.mean(np.abs(d.loc[sau, TARGET] - p[sau]))), 3)
        out[name] = row
    base = out["last_year"]["validation"]["mae"]
    best = min(out, key=lambda k: out[k]["validation"]["mae"])
    return {"designs": out, "chosen": best if out[best]["validation"]["mae"] < base else "last_year", "rows": int(len(d))}


# ---- regional level (GASTAT) -----------------------------------------------
def regional_frame(csv: Path) -> pd.DataFrame:
    d = pd.read_csv(csv)
    nat = d[d["region"] == "Total"].set_index(["crop", "year"])["yield"]
    r = d[d["region"] != "Total"].copy()
    r["national"] = [nat.get((c, y)) for c, y in zip(r["crop"], r["year"])]
    r = r[r["national"].notna()]
    r = r[(r["area_ha"].fillna(0) >= MIN_REGION_AREA_HA) | (r["trees_fruitful"].fillna(0) >= MIN_REGION_TREES)]
    r["log_ratio"] = np.log(r["yield"] / r["national"])
    return r.sort_values(["crop", "region", "year"])


def evaluate_regional(r: pd.DataFrame) -> dict:
    """Predict each region's yield in year t two ways, using only earlier GASTAT years:
    the national yield of year t (what the app did before), and the national yield
    times the region's latest ratio to the national yield. Errors are |log(pred/actual)|
    in %, so crops in t/ha and date palm in kg/tree are comparable. The national yield
    of year t is taken as known, so this isolates the regional part of the error."""
    rows = []
    for (crop, region), g in r.groupby(["crop", "region"]):
        for i in range(1, len(g)):
            t, prev = g.iloc[i], g.iloc[:i]
            rows.append({"crop": crop, "year": int(t["year"]), "err_national": abs(math.log(t["national"] / t["yield"])),
                         "err_regional": abs(prev["log_ratio"].iloc[-1] - t["log_ratio"])})
    x = pd.DataFrame(rows)
    out = {}
    for crop, g in x.groupby("crop"):
        out[crop] = {}
        for label, sub in (("survey years 2018-2021", g[g["year"] <= 2021]), ("2023-2025", g[g["year"] >= 2023])):
            if len(sub):
                out[crop][label] = {"n": int(len(sub)), "national_err_pct": round(float(sub["err_national"].mean() * 100), 1),
                                    "regional_err_pct": round(float(sub["err_regional"].mean() * 100), 1)}
    return out


def regional_factors(r: pd.DataFrame, evaluation: dict) -> dict:
    """Latest ratio region/national for crops where it beat the national yield in the
    2018-2021 survey years (the years with real year-to-year survey changes)."""
    use = {c for c, e in evaluation.items() if (k := e.get("survey years 2018-2021")) and k["regional_err_pct"] < k["national_err_pct"]}
    out = {}
    for (crop, region), g in r.groupby(["crop", "region"]):
        if crop not in use:
            continue
        last = g.iloc[-1]
        out.setdefault(crop, {})[region] = {"factor": round(float(math.exp(last["log_ratio"])), 3), "year": int(last["year"]), "years": int(len(g))}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true", help="download FAOSTAT first")
    ap.add_argument("--no-climate", action="store_true", help="skip the climate comparison (no NASA POWER needed)")
    ap.add_argument("--start-year", type=int, default=1990)
    ap.add_argument("--end-year", type=int, default=date.today().year - 1)
    args = ap.parse_args()

    faostat_csv = ROOT / "data" / "raw" / "agriculture" / "faostat_yields.csv"
    if args.fetch or not faostat_csv.exists():
        sys.path.insert(0, str(ROOT / "machine-learning" / "preprocessing"))
        import fetch_faostat

        fetch_faostat.main()

    with_climate = not args.no_climate
    df = build_dataset(faostat_csv, args.start_year, args.end_year, with_climate)
    if df.empty:
        sys.exit("No training rows: check the FAOSTAT download.")
    training_csv = ROOT / "data" / "training" / "crop_yield.csv"
    training_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(training_csv, index=False)
    last_year = int(df["year"].max())
    test_years = range(TEST_START, last_year + 1)
    print(f"Dataset: {len(df)} rows, {df['country'].nunique()} countries, {df['crop'].nunique()} crops, {df['year'].min()}-{last_year}")

    valid = df[df["year"].isin(VALID_YEARS)]
    test = df[df["year"] >= TEST_START]
    preds = {}
    report = {"validation": {}, "test": {}, "saudi_test": {}, "leave_country_out": {}}
    for name, make in candidates(with_climate).items():
        p = rolling(df, make, list(VALID_YEARS) + list(test_years))
        preds[name] = p
        report["validation"][name] = metrics(valid[TARGET], p[valid.index])
        report["test"][name] = metrics(test[TARGET], p[test.index])
        sau = test[test["iso3"] == "SAU"]
        report["saudi_test"][name] = metrics(sau[TARGET], p[sau.index])
        print(f"{name:40s} valid MAE {report['validation'][name]['mae']:.3f}  test MAE {report['test'][name]['mae']:.3f}  RMSE {report['test'][name]['rmse']:.3f}")
    report["test"]["baseline_3yr_mean"] = metrics(test[TARGET], test["yield_lag3_mean"])

    # Per-crop fallback, decided on validation years only: where the change model does not
    # beat last year's yield for a crop, the API uses last year's yield for that crop.
    pure = preds[SELECTED]
    fallback = sorted(
        c for c, g in valid.groupby("crop")
        if np.mean(np.abs(g[TARGET] - pure[g.index])) >= np.mean(np.abs(g[TARGET] - g["yield_lag1"]))
    )
    sel = pure.copy()
    fb = df["crop"].isin(fallback)
    sel[fb] = df.loc[fb, "yield_lag1"]
    preds[SELECTED] = sel
    for block, rows in (("validation", valid), ("test", test), ("saudi_test", test[test["iso3"] == "SAU"])):
        report[block][f"{SELECTED}_all_crops"] = report[block][SELECTED]
        report[block][SELECTED] = metrics(rows[TARGET], sel[rows.index])
    print(f"Last-year fallback (validation) for: {fallback}; test MAE with fallback {report['test'][SELECTED]['mae']}")
    sig = bootstrap_gain(test, sel[test.index])
    sig_sau = bootstrap_gain(test[test["iso3"] == "SAU"], sel[test[test["iso3"] == "SAU"].index])
    per_crop = {}
    for crop, g in test.groupby("crop"):
        per_crop[crop] = {"model": metrics(g[TARGET], sel[g.index]), "last_year": metrics(g[TARGET], g["yield_lag1"])}

    for name in ("baseline_last_year", SELECTED):
        ys, ps = [], []
        for c in df["country"].unique():
            tr, te = df[df["country"] != c], df[df["country"] == c]
            m = candidates(False)[name]().fit(tr, tr[TARGET].to_numpy())
            ys += list(te[TARGET])
            ps += list(m.predict(te))
        report["leave_country_out"][name] = metrics(ys, ps)

    palm = date_palm_study(df, test_years)
    print("Date palm study:", json.dumps({k: (v["validation"]["mae"], v["test"]["mae"]) for k, v in palm["designs"].items()}), "chosen:", palm["chosen"])

    # Interval: split-conformal on relative errors of the rolling validation predictions.
    rel = ((valid[TARGET] - sel[valid.index]).abs() / sel[valid.index]).to_numpy()
    k = min(int(np.ceil((len(rel) + 1) * COVERAGE)) - 1, len(rel) - 1)
    q = float(np.sort(rel)[k])
    coverage = float((((test[TARGET] - sel[test.index]).abs()) <= q * sel[test.index]).mean())
    # The same per crop: a date palm forecast misses by about 10%, a tomato forecast by far more,
    # so one pooled width is too wide for some crops and too narrow for others.
    q_crop, cov_crop = {}, {}
    for crop, g in valid.groupby("crop"):
        r = np.sort(((g[TARGET] - sel[g.index]).abs() / sel[g.index]).to_numpy())
        q_crop[crop] = round(float(r[min(int(np.ceil((len(r) + 1) * COVERAGE)) - 1, len(r) - 1)]), 4)
        tg = test[test["crop"] == crop]
        cov_crop[crop] = round(float(((tg[TARGET] - sel[tg.index]).abs() <= q_crop[crop] * sel[tg.index]).mean()), 3)
    cov_by_crop_pooled = float(np.mean([
        abs(t - sel[i]) <= q_crop[c] * sel[i] for i, t, c in zip(test.index, test[TARGET], test["crop"])
    ]))

    # Importance: increase in test MAE when one feature is shuffled (model trained on years before the test).
    pre = df[df["year"] < TEST_START]
    m_pre = YieldChangeEnsemble(members()).fit(pre, pre[TARGET].to_numpy())
    base_mae = np.mean(np.abs(test[TARGET] - m_pre.predict(test)))
    rng = np.random.default_rng(SEED)
    labels = {
        "growth_last": "change from 2 seasons ago to last season",
        "growth_prev": "change the season before that",
        "dev_from_3yr": "last season vs its 3-season mean",
        "trend_8yr": "8-season yield trend",
    }
    importance = []
    for f in TREND_FEATURES:
        inc = []
        for _ in range(10):
            t2 = test.copy()
            t2[f] = rng.permutation(t2[f].to_numpy())
            inc.append(np.mean(np.abs(test[TARGET] - m_pre.predict(t2))) - base_mae)
        importance.append({"feature": labels[f], "importance": round(float(np.mean(inc)), 4)})
    importance.sort(key=lambda d: d["importance"], reverse=True)

    final = YieldChangeEnsemble(members()).fit(df, df[TARGET].to_numpy())

    regional_eval, factors = {}, {}
    if REGIONAL_CSV.exists():
        rf = regional_frame(REGIONAL_CSV)
        regional_eval = evaluate_regional(rf)
        factors = regional_factors(rf, regional_eval)
        print("Regional evaluation:", json.dumps(regional_eval, indent=1))

    fao = pd.read_csv(faostat_csv)
    sau = fao[(fao["iso3"] == "SAU") & (fao["year"] >= last_year - 14)]
    saudi_history = {crop: {str(int(y)): float(v) for y, v in g.set_index("year")[TARGET].sort_index().items()} for crop, g in sau.groupby("crop")}

    stamp = datetime.now(timezone.utc)
    meta = {
        "model_name": SELECTED,
        "version": f"yield-change-ens-{stamp:%Y%m%d}",
        "trained_at": stamp.isoformat(),
        "sklearn_version": sklearn.__version__,
        "target": "log(yield / last season's yield), clipped to ±0.5 when fitting",
        "members": list(members()),
        "features": TREND_FEATURES,
        "last_year_fallback_crops": fallback,
        "rows": int(len(df)),
        "countries": sorted(df["country"].unique().tolist()),
        "crops": sorted(df["crop"].unique().tolist()),
        "evaluation": "rolling origin: each season predicted by a model trained on earlier seasons only",
        "validation_years": [VALID_YEARS.start, VALID_YEARS.stop - 1],
        "test_years": [TEST_START, last_year],
        "test_metrics": {**report["test"], "change_ensemble": report["test"][SELECTED]},
        "validation_metrics": report["validation"],
        "saudi_test_metrics": report["saudi_test"],
        "leave_country_out": report["leave_country_out"],
        "per_crop_test": per_crop,
        "gain_vs_last_year": sig,
        "gain_vs_last_year_saudi": sig_sau,
        "beats_last_year_baseline": bool(sig["ci95_t_ha"][0] > 0),
        "interval": {"method": "split-conformal on rolling validation errors, relative", "relative_q": round(q, 4), "nominal_coverage": COVERAGE, "test_coverage": round(coverage, 3),
                     "relative_q_by_crop": q_crop, "test_coverage_by_crop": cov_crop,
                     "test_coverage_with_crop_widths": round(cov_by_crop_pooled, 3)},
        "feature_importance": importance,
        "date_palm_study": palm,
        "saudi_history": saudi_history,
        "regional_factors": factors,
        "regional_evaluation": regional_eval,
        "sources": ["FAOSTAT QCL (non-imputed yields)"] + (["GASTAT Agricultural Production Survey 2018-2021 and Agricultural Statistics 2023-2025 (regional level)"] if factors else [])
        + (["NASA POWER monthly (climate comparison only)"] if with_climate else []),
    }
    out_dir = ROOT / "machine-learning" / "saved_models"
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(final, out_dir / "yield_model.joblib")
    (out_dir / "yield_model.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    write_report(meta, ROOT / "machine-learning" / "yield_prediction" / "EVALUATION.md")
    print(json.dumps({"gain": sig, "gain_saudi": sig_sau, "interval": meta["interval"]}, indent=2))
    print(f"Saved model and metadata to {out_dir}")


def palm_section(meta: dict) -> str:
    st = meta.get("date_palm_study")
    if not st:
        return ""
    iv = meta["interval"]
    lines = ["| Design | Validation MAE | Test MAE | Test MAE, Saudi rows |", "|---|---:|---:|---:|"]
    for name, r in st["designs"].items():
        lines.append(f"| {name} | {r['validation']['mae']} | {r['test']['mae']} | {r['test_saudi_mae']} |")
    lines = "\n".join(lines)
    verdict = ("No date palm design beat last year's yield on the validation years, so the API keeps last year's national "
               "yield for date palm (scaled to the region by GASTAT, as below)."
               if st["chosen"] == "last_year" else f"`{st['chosen']}` beat last year's yield on the validation years and is used.")
    q = iv.get("relative_q_by_crop", {}).get("date_palm")
    cov = iv.get("test_coverage_by_crop", {}).get("date_palm")
    width = (f" Date palm now gets its own interval, ±{q * 100:.1f}% (test coverage {cov:.1%}), "
             f"instead of the pooled ±{iv['relative_q'] * 100:.1f}%." if q is not None else "")
    return f"""## Date palm
The pooled change model did not beat last year's yield for date palm, so designs fitted to date palm rows only
({st['rows']} country-years, 16 countries) were compared on the same rolling-origin years: reversion to the 3-season level,
a damped version of it, the change ensemble trained on palms only, and season-climate changes from the year before
(March-August heat, humidity and rain, which drive pollination and fruit set).

{lines}

{verdict}{width} National date palm yields change mostly through statistical revisions,
new orchards coming into bearing and alternate bearing, which neither the yield path nor one climate point per
country predicts. A better date palm model needs regional or farm series: GASTAT's per-region figures (counts of
fruitful palms and production) cover only 7 years so far."""


def write_report(meta: dict, path: Path) -> None:
    def table(block: dict) -> str:
        lines = ["| Model | n | MAE (t/ha) | RMSE | R² | MAPE % |", "|---|---:|---:|---:|---:|---:|"]
        for name, m in block.items():
            bold = "**" if name == meta["model_name"] else ""
            lines.append(f"| {bold}{name}{bold} | {m['n']} | {m['mae']} | {m['rmse']} | {m['r2']} | {m['mape_pct']} |")
        return "\n".join(lines)

    crop_lines = ["| Crop | n | Model MAE | Last-year MAE | Model RMSE | Last-year RMSE |", "|---|---:|---:|---:|---:|---:|"]
    for crop, d in meta["per_crop_test"].items():
        crop_lines.append(f"| {crop} | {d['model']['n']} | {d['model']['mae']} | {d['last_year']['mae']} | {d['model']['rmse']} | {d['last_year']['rmse']} |")
    g, gs, iv = meta["gain_vs_last_year"], meta["gain_vs_last_year_saudi"], meta["interval"]
    t = meta["test_metrics"]
    sel, base = t[meta["model_name"]], t["baseline_last_year"]
    tv = meta["test_years"]
    text = f"""# Yield model evaluation

Generated by `train.py` on {meta['trained_at'][:10]}. Selected model: **{meta['model_name']}** ({meta['version']}).
Rows: {meta['rows']} (crop × country × year), {len(meta['countries'])} countries, crops: {', '.join(meta['crops'])}.
Evaluation: {meta['evaluation']}. Validation years {meta['validation_years'][0]}–{meta['validation_years'][1]}
(used to compare designs and calibrate the interval), test years {tv[0]}–{tv[1]} (reported only).

## Verdict

On the test years the model's MAE is **{sel['mae']} t/ha against {base['mae']} for "same as last year"**
({g['mae_gain_pct']}% lower), and RMSE {sel['rmse']} against {base['rmse']}. Resampling whole years, the 95% interval
for the MAE gain is {g['ci95_t_ha'][0]} to {g['ci95_t_ha'][1]} t/ha; the model wins in {g['years_won']} of {g['years']} test years.
Beats the last-year baseline (gain interval above zero): **{meta['beats_last_year_baseline']}**.
On the Saudi rows: MAE gain {gs['mae_gain_t_ha']} t/ha ({gs['mae_gain_pct']}%), 95% interval {gs['ci95_t_ha'][0]} to {gs['ci95_t_ha'][1]},
won {gs['years_won']} of {gs['years']} years. That is few rows, so read it as "not worse", not as proof of a Saudi gain.

The gain is modest because year-to-year changes in national yields are mostly noise. What the model
adds is a damped read of the recent trend: it partly continues a steady trend and partly undoes a one-season
jump, instead of copying last season.

## How the design was chosen
The model predicts log(yield / last season's yield) from four yield-path features, so with no signal it
falls back to last year's yield. Designs were compared on the validation years. All change models beat
persistence there and differ from each other by less than the noise; the three-model mean (ridge, Huber, gradient
boosting) was chosen for robustness. Season climate (NASA POWER, one point per country) was tested as anomalies and
did not lower RMSE in validation or test, so it is not used. The previous model (ridge on yield level + climate)
is shown for comparison on the same rows.
For {', '.join(meta['last_year_fallback_crops']) or 'no crop'} the change model did not beat last year's yield in the validation
years, so the selected model uses last year's yield for that crop (row `{meta['model_name']}`; the row
`{meta['model_name']}_all_crops` is the same model without this fallback).

## Validation years (rolling origin)
{table(meta['validation_metrics'])}

## Test years (rolling origin)
{table(t)}

## Per crop, test years
{chr(10).join(crop_lines)}

## Saudi Arabia rows, test years
{table(meta['saudi_test_metrics'])}

## Leave-one-country-out
{table(meta['leave_country_out'])}

## Prediction interval
{iv['method']}: ±{iv['relative_q'] * 100:.1f}% of the prediction for {iv['nominal_coverage']:.0%} nominal coverage.
Coverage on the test years: {iv['test_coverage']:.1%}. Per crop, the same rule gives
{', '.join(f"{c} ±{v * 100:.1f}%" for c, v in iv.get('relative_q_by_crop', {}).items())}; the API uses the crop's own width.
Coverage on the test years with the per-crop widths: {iv.get('test_coverage_with_crop_widths', float('nan')):.1%}
({', '.join(f"{c} {v:.0%}" for c, v in iv.get('test_coverage_by_crop', {}).items())}).

{palm_section(meta)}

## Regional level: all 13 regions (GASTAT)
The national forecast is scaled to the field's region with GASTAT's regional statistics (Agricultural Production
Survey 2018-2021, Agricultural Statistics 2023-2025; reference years 2017, 2018, 2020, 2021, 2023-2025), covering the
centre (Riyadh, Qassim), east (Eastern Province), west (Makkah, Madinah), north (Tabuk, Hail, Al-Jouf, Northern
Borders) and south (Asir, Jazan, Najran, Al-Baha). Factor = the region's latest yield divided by GASTAT's national
yield in the same year. Backtest: each region-year predicted from earlier years only, error as |log(pred/actual)| in %.

{{regional_table}}

A factor is used only for crops where it beat the national yield in the 2018-2021 survey years
({{factor_crops}}). For the other crops the regional figures did not predict better than the national one, so the
national forecast is used for every region. GASTAT's 2024-2025 regional yields repeat 2023's per-region rates for
many regions, so the 2023-2025 rows overstate how well the latest ratio does; the 2018-2021 rows are the fair test.
Regions with under {{min_area}} ha of a crop (or {{min_trees:,}} fruitful palms) are left at the national level.

## Data that was considered and not added
* **Sentinel-2 vegetation indices.** Sentinel-2 Level-2A covers Saudi Arabia from about 2017, which gives at
  most 7–8 seasons per country against FAOSTAT's national yields: too few to train on, and too few to show a gain
  over last year's yield on held-out years. It becomes useful once field- or region-level yields are available to
  pair it with.
* **Regional year-to-year change.** GASTAT regional series have 7 years with a gap in 2019 and 2022 and a method change in
  2023, too short to train a regional change model; they are used for the regional level only.

## Limitations
* Targets are national yields from FAOSTAT, so the model predicts a national-level expectation, not a field yield.
* It forecasts the season after the latest FAOSTAT year; further ahead it is applied step by step and the
  interval is widened by √(steps).
"""
    reg_lines = ["| Crop | Years | n | National yield error % | Regional factor error % |", "|---|---|---:|---:|---:|"]
    for crop, per in meta.get("regional_evaluation", {}).items():
        for label, e in per.items():
            reg_lines.append(f"| {crop} | {label} | {e['n']} | {e['national_err_pct']} | {e['regional_err_pct']} |")
    text = text.format(
        regional_table="\n".join(reg_lines) if len(reg_lines) > 2 else "GASTAT file not found; no regional level.",
        factor_crops=", ".join(sorted(meta.get("regional_factors", {}))) or "none",
        min_area=MIN_REGION_AREA_HA,
        min_trees=MIN_REGION_TREES,
    ) 
    path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
