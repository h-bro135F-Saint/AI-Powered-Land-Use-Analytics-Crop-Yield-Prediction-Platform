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
