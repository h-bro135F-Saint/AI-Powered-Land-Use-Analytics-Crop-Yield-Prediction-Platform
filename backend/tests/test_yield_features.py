from app.ml.yield_features import season_climate


def _monthly(years):
    return {
        (y, m): {"T2M_MAX": 20 + m, "T2M_MIN": 8 + m, "RH2M": 40, "ALLSKY_SFC_SW_DWN": 18, "PRECTOTCORR": 0.5}
        for y in years
        for m in range(1, 13)
    }


def test_winter_crop_season_spans_two_calendar_years():
    c = season_climate(_monthly([2019, 2020]), "wheat", 2020)
    # Nov, Dec 2019 + Jan-Mar 2020 -> months 11, 12, 1, 2, 3
    assert c.tmax == (31 + 32 + 21 + 22 + 23) / 5
    assert round(c.precip_mm, 1) == round(5 * 0.5 * 30.4, 1)


def test_missing_month_returns_none():
    assert season_climate(_monthly([2020]), "wheat", 2020) is None


def test_trend_features_use_only_earlier_years():
    import math

    from app.ml.yield_features import trend_features

    hist = {2015 + i: 4.0 * (1.05**i) for i in range(10)}  # steady +5%/yr
    f = trend_features(hist, 2022)
    assert f["yield_lag1"] == hist[2021]
    assert math.isclose(f["growth_last"], math.log(1.05))
    assert math.isclose(f["trend_8yr"], math.log(1.05), rel_tol=1e-9)
    hist[2022] = 999.0  # the target year must not leak into its own features
    assert trend_features(hist, 2022) == f
    assert trend_features({2020: 1.0, 2021: 1.0}, 2022) is None


def test_trained_model_predicts_near_last_year():
    from pathlib import Path

    import joblib
    import pandas as pd

    from app.ml.yield_features import trend_features

    path = Path(__file__).resolve().parents[2] / "machine-learning" / "saved_models" / "yield_model.joblib"
    if not path.exists():
        return
    model = joblib.load(path)
    hist = {2015 + i: 5.0 for i in range(10)}
    p = model.predict(pd.DataFrame([trend_features(hist, 2025)]))[0]
    assert 4.0 < p < 6.0  # flat history -> close to last year's 5 t/ha
