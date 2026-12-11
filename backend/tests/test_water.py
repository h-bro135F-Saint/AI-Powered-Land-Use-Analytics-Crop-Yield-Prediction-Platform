from datetime import date

import pytest

from app.services import water
from app.services.crops import CROPS
from conftest import fake_days


def test_saturation_vapour_pressure_matches_fao56_annex_table():
    # FAO-56 Annex 2, Table 2.3
    assert water.sat_vapour_pressure(20) == pytest.approx(2.338, abs=1e-3)
    assert water.sat_vapour_pressure(35) == pytest.approx(5.623, abs=1e-3)


def test_psychrometric_constant_example_2():
    # FAO-56 Example 2: z = 1800 m -> gamma = 0.054 kPa/°C
    assert water.psychrometric_constant(1800) == pytest.approx(0.054, abs=1e-3)


def test_extraterrestrial_radiation_example_18():
    # FAO-56 Example 18: Brussels (50°48'N), 6 July (day 187) -> Ra = 41.09 MJ/m²/day
    assert water.extraterrestrial_radiation(50.8, 187) == pytest.approx(41.09, abs=0.05)


def test_actual_vapour_pressure_example_18():
    w = water.DailyWeather(date(1998, 7, 6), t_max=21.5, t_min=12.3, rs=22.07, u2=2.078, rh_max=84, rh_min=63)
    assert water.actual_vapour_pressure(w) == pytest.approx(1.409, abs=0.002)


def test_wind_conversion_example_14():
    # FAO-56 Example 14: 3.2 m/s at 10 m -> 2.4 m/s at 2 m
    assert water.wind_at_2m(3.2, 10) == pytest.approx(2.4, abs=0.05)


def test_et0_example_18_brussels():
    # FAO-56 Example 18: Brussels, 6 July, ET0 = 3.9 mm/day
    w = water.DailyWeather(date(1998, 7, 6), t_max=21.5, t_min=12.3, rs=22.07, u2=2.078, rh_max=84, rh_min=63)
    assert water.reference_et0(w, 50.8, 100) == pytest.approx(3.9, abs=0.1)


def test_kc_curve_follows_stages():
    wheat = CROPS["wheat"]
    assert water.kc_for_day(wheat, 0) == (wheat.kc_ini, "initial")
    mid_dev = wheat.stage_days[0] + wheat.stage_days[1] // 2
    kc, stage = water.kc_for_day(wheat, mid_dev)
    assert stage == "development" and wheat.kc_ini < kc < wheat.kc_mid
    assert water.kc_for_day(wheat, 60)[0] == wheat.kc_mid
    assert water.kc_for_day(wheat, sum(wheat.stage_days) - 1)[0] == pytest.approx(wheat.kc_end, abs=0.05)


def test_water_budget_totals_are_consistent():
    crop = CROPS["tomato"]
    start = date(2023, 10, 1)
    days = fake_days(start, date(2024, 3, 1))
    b = water.crop_water_budget(crop, days, start, 26.33, 650, irrigation_efficiency=0.9, area_ha=10)
    assert len(b.daily) == sum(crop.stage_days)
    assert b.net_irrigation_mm == pytest.approx(b.seasonal_etc_mm - b.seasonal_eff_rain_mm, abs=0.5)
    assert b.gross_irrigation_mm == pytest.approx(b.net_irrigation_mm / 0.9, abs=0.5)
    assert b.gross_irrigation_m3_total == pytest.approx(b.gross_irrigation_m3_per_ha * 10, abs=10)


def test_water_budget_rejects_gaps():
    crop = CROPS["onion"]
    days = fake_days(date(2023, 10, 1), date(2023, 11, 1))
    with pytest.raises(ValueError):
        water.crop_water_budget(crop, days, date(2023, 10, 1), 26.33, 650)


def test_effective_rain_ignores_light_showers():
    assert water.effective_rainfall_daily(3) == 0
    assert water.effective_rainfall_daily(10) == pytest.approx(8)
