import pytest

from app.services.crops import CROPS
from app.services.suitability import SiteConditions, band, recommend, salinity_yield_potential, score_crop


def test_maas_hoffman_wheat():
    # threshold 6.0 dS/m, slope 7.1 %/dS/m -> ECe 10 gives 71.6 %
    assert salinity_yield_potential(CROPS["wheat"], 10) == pytest.approx(0.716)
    assert salinity_yield_potential(CROPS["wheat"], 4) == 1.0


def test_bands_match_spec():
    assert band(85) == "Highly Suitable"
    assert band(60) == "Suitable"
    assert band(45) == "Moderately Suitable"
    assert band(25) == "Low Suitability"
    assert band(5) == "Unsuitable"


def test_salt_tolerant_crops_rank_first_on_saline_soil():
    site = SiteConditions(soil_ph=7.8, soil_ece=9, season_temp_c=18, soil_texture="sandy_loam")
    ranked = [r["crop"] for r in recommend(site)]
    assert ranked[0] in {"barley", "date_palm", "wheat"}
    assert ranked.index("barley") < ranked.index("potato")
    assert ranked.index("barley") < ranked.index("onion")


def test_lethal_salinity_scores_zero():
    r = score_crop(CROPS["onion"], SiteConditions(soil_ph=7, soil_ece=12, season_temp_c=18))
    assert r["score"] == 0 and r["class"] == "Unsuitable"
    assert any("salinity" in lim.lower() for lim in r["limitations"])


def test_water_shortage_lowers_score():
    base = SiteConditions(soil_ph=7.5, soil_ece=2, season_temp_c=18)
    short = SiteConditions(soil_ph=7.5, soil_ece=2, season_temp_c=18, water_available_m3_ha=3000)
    a = score_crop(CROPS["wheat"], base, 6000)
    b = score_crop(CROPS["wheat"], short, 6000)
    assert b["score"] < a["score"]
    assert b["factors"]["water"] == pytest.approx(0.5)
