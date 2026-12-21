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


def test_region_resolution_covers_every_side():
    import pytest

    from app.ml.regions import REGIONS, nearest_region, resolve_region

    assert {z for _, z, _, _ in REGIONS.values()} == {"central", "east", "west", "north", "south"}
    assert nearest_region(26.33, 43.97) == "Qassim"  # Buraydah
    assert nearest_region(24.71, 46.67) == "Riyadh"
    assert nearest_region(25.38, 49.59) == "Eastern Province"  # Al-Ahsa
    assert nearest_region(16.89, 42.55) == "Jazan"
    assert nearest_region(29.97, 40.21) == "Al-Jouf"
    # By outline, not centroid: Wadi Al-Dawasir is in Riyadh region although
    # the Asir centroid is closer.
    assert nearest_region(20.45, 44.95) == "Riyadh"
    assert nearest_region(21.42, 39.83) == "Makkah"
    assert resolve_region("الجوف", 0, 0) == ("Al-Jouf", "chosen")
    with pytest.raises(KeyError):
        resolve_region("Atlantis", 0, 0)


def test_predict_applies_regional_factor(monkeypatch):
    from pathlib import Path

    from app.core.config import settings
    from app.services import yield_service

    models = Path(__file__).resolve().parents[2] / "machine-learning" / "saved_models"
    if not (models / "yield_model.json").exists():
        return
    monkeypatch.setattr(settings, "models_dir", models)
    yield_service._load.cache_clear()
    try:
        jouf = yield_service.predict("wheat", 0, 0, 10, region="Al-Jouf")
        jazan = yield_service.predict("wheat", 0, 0, 10, region="Jazan")
        assert jouf["national_yield_t_ha"] == jazan["national_yield_t_ha"]
        assert jouf["yield_t_ha"] > jazan["yield_t_ha"]  # northern pivots out-yield Jazan in GASTAT
        onion = yield_service.predict("onion", 26.33, 43.97, 10)
        assert onion["region"]["name"] == "Qassim" and onion["region"]["factor"] == 1.0
    finally:
        yield_service._load.cache_clear()


def test_yield_interval_uses_crop_width():
    import json
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "machine-learning" / "saved_models" / "yield_model.json"
    meta = json.loads(path.read_text(encoding="utf-8"))
    by_crop = meta["interval"].get("relative_q_by_crop", {})
    assert "date_palm" in by_crop and 0 < by_crop["date_palm"] < 1


def test_date_palm_per_palm_production(monkeypatch):
    from pathlib import Path

    from app.core.config import settings
    from app.services import yield_service

    models = Path(__file__).resolve().parents[2] / "machine-learning" / "saved_models"
    if not (models / "date_palm_per_tree.json").exists():
        return
    monkeypatch.setattr(settings, "models_dir", models)
    yield_service._load.cache_clear()
    yield_service._palm_table.cache_clear()
    try:
        plain = yield_service.predict("date_palm", 26.33, 43.97, 10)
        assert plain["production_basis"] == "area" and 40 < plain["per_palm"]["kg_per_palm"] < 80
        assert plain["per_palm"]["level"] == "region" and "palms" not in plain["per_palm"]
        counted = yield_service.predict("date_palm", 26.33, 43.97, 10, palms=1000)
        kg = counted["per_palm"]["kg_per_palm"]
        assert counted["production_basis"] == "palms"
        assert counted["production_t"] == round(1000 * kg / 1000, 1)
        lo, hi = counted["production_interval_t"]
        assert lo < counted["production_t"] < hi
        assert counted["per_palm"]["yield_t_ha_from_palms"] == round(counted["production_t"] / 10, 2)
        assert "per_palm" not in yield_service.predict("wheat", 26.33, 43.97, 10)
    finally:
        yield_service._load.cache_clear()
        yield_service._palm_table.cache_clear()
