from app.ml.regions import REGIONS
from app.services.region_profiles import REGION_PROFILES, all_profiles, usda_texture
from conftest import auth_headers


def test_every_region_has_a_profile():
    assert set(REGION_PROFILES) == set(REGIONS)
    profiles = all_profiles()
    assert len(profiles) == 13
    for p in profiles:
        assert p["elevation_m"] is not None
        assert {"soil_ph", "soil_texture", "soil_ece"} <= set(p["defaults"])
    zones = {p["zone"] for p in profiles}
    assert zones == {"north", "south", "east", "west", "central"}


def test_usda_texture_classes():
    assert usda_texture(92, 5, 3) == "sand"
    assert usda_texture(82, 10, 8) == "loamy_sand"
    assert usda_texture(65, 22, 13) == "sandy_loam"
    assert usda_texture(40, 40, 20) == "loam"
    assert usda_texture(20, 65, 15) == "loam"  # silt loam
    assert usda_texture(33, 35, 32) == "clay_loam"
    assert usda_texture(55, 15, 30) == "clay_loam"  # sandy clay loam
    assert usda_texture(20, 25, 55) == "clay"


def test_crop_regions_endpoint(client):
    r = client.get("/api/crops/regions")
    assert r.status_code == 200
    names = [p["name"] for p in r.json()["regions"]]
    assert "Jazan" in names and "Al-Jouf" in names


def test_recommend_uses_region_defaults_and_elevation(client):
    h = auth_headers(client, "region@example.com")
    r = client.post("/api/crops/recommend", headers=h, json={"region": "Asir", "latitude": 18.22, "longitude": 42.51, "save": False})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["region"]["name"] == "Asir" and d["region"]["chosen_by"] == "chosen"
    assert d["site_used"]["elevation_m"] == REGION_PROFILES["Asir"]["elevation_m"]
    # pH and texture come from the region; salinity from the salinity map at the point.
    assert set(d["site_used"]["from_region_defaults"]) == {"soil_ph", "soil_texture"}
    assert "salinity map" in d["site_used"]["salinity_source"]
    assert len(d["results"]) == 11
    # Abha sits ~1,600 m above the (fake) 600 m grid cell: about 10 °C cooler.
    assert d["site_used"]["temperature_correction_c"] == round(-0.0065 * (REGION_PROFILES["Asir"]["elevation_m"] - 600), 1)

    # A user's own soil values win over the regional defaults.
    r2 = client.post("/api/crops/recommend", headers=h, json={"region": "Asir", "soil_ph": 6.5, "soil_ece": 1, "soil_texture": "loam", "save": False})
    s = r2.json()["site_used"]
    assert (s["soil_ph"], s["soil_ece"], s["soil_texture"], s["from_region_defaults"]) == (6.5, 1, "loam", [])


def test_recommend_region_from_point_and_unknown_region(client):
    h = auth_headers(client, "region2@example.com")
    r = client.post("/api/crops/recommend", headers=h, json={"latitude": 17.15, "longitude": 42.63, "save": False})
    assert r.json()["region"]["name"] == "Jazan"
    assert client.post("/api/crops/recommend", headers=h, json={"region": "Atlantis", "save": False}).status_code == 422


def test_best_planting_month_is_chosen(client):
    """Potato allows winter and late-summer sowing; the scorer keeps the better one."""
    h = auth_headers(client, "region3@example.com")
    r = client.post("/api/crops/recommend", headers=h, json={"region": "Qassim", "crops": ["potato"], "save": False})
    res = r.json()["results"][0]
    assert int(res["planting_date"][5:7]) in (1, 2, 8, 9, 10)


def test_lapse_correction():
    from app.services.elevation import lapse_correction_c

    assert lapse_correction_c(2200, 1200) == -6.5
    assert lapse_correction_c(None, 1200) == 0.0


def test_regional_salinity_default_from_map():
    from app.services.region_profiles import REGION_PROFILES, profile

    for region in REGION_PROFILES:
        p = profile(region)
        sal = p["salinity"]
        assert sal and 0.5 <= sal["ece"] <= 20
        assert abs(sum(sal["class_shares"].values()) - 1) < 0.01
        assert p["defaults"]["soil_ece"] == sal["ece"]
        assert "ISRIC" in p["sources"]["salinity"]


def test_point_salinity_matches_regional_default_over_the_same_area():
    from app.ml.regions import REGION_SITES
    from app.services.salinity_map import point_salinity

    for region, (_, lat, lon) in REGION_SITES.items():
        wide = point_salinity(lat, lon, radius_cells=3)  # ~13 km box, the regional default's window
        assert abs(wide["ece"] - REGION_PROFILES[region]["salinity"]["ece"]) <= 0.15, region
        near = point_salinity(lat, lon)
        assert 1.0 <= near["ece"] <= 20.0 and abs(sum(near["class_shares"].values()) - 1) < 0.01
    assert point_salinity(40.0, 45.0) is None  # outside the Saudi grid


def test_site_endpoint_and_recommend_use_point_salinity(client):
    r = client.get("/api/crops/site", params={"latitude": 26.33, "longitude": 43.97})
    assert r.status_code == 200, r.text
    ece = r.json()["salinity"]["ece"]
    assert r.json()["region"] == "Qassim" and ece > 0
    h = auth_headers(client, "pointsal@example.com")
    d = client.post("/api/crops/recommend", headers=h, json={"latitude": 26.33, "longitude": 43.97, "save": False}).json()
    assert d["site_used"]["soil_ece"] == ece
    assert "salinity map" in d["site_used"]["salinity_source"]
    assert "soil_ece" not in d["site_used"]["from_region_defaults"]
    d = client.post("/api/crops/recommend", headers=h, json={"latitude": 26.33, "longitude": 43.97, "soil_ece": 7.5, "save": False}).json()
    assert d["site_used"]["soil_ece"] == 7.5 and d["site_used"]["salinity_source"] == "user input"
