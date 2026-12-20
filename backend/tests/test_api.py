from conftest import auth_headers


def test_health_and_crops(client):
    assert client.get("/api/health").json()["status"] == "ok"
    crops = client.get("/api/crops").json()
    assert {c["key"] for c in crops} >= {"wheat", "date_palm", "tomato"}
    assert client.get("/api/crops/nope").status_code == 404


def test_auth_flow(client):
    h = auth_headers(client, "a@example.com")
    assert client.get("/api/auth/me", headers=h).json()["email"] == "a@example.com"
    assert client.post("/api/auth/register", json={"email": "a@example.com", "password": "secret-pass-1"}).status_code == 409
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrong-pass"}).status_code == 401
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_recommendation_water_reports_dashboard(client):
    h = auth_headers(client, "b@example.com")
    farm = client.post("/api/farms", headers=h, json={"farm_name": "Test farm", "area_hectares": 12, "latitude": 26.3, "longitude": 43.9}).json()

    r = client.post("/api/crops/recommend", headers=h, json={"soil_ph": 7.9, "soil_ece": 7.5, "farm_id": farm["id"]})
    assert r.status_code == 200, r.text
    rec = r.json()
    assert rec["results"][0]["score"] >= rec["results"][-1]["score"]
    assert all(x["water_need_m3_ha"] for x in rec["results"])

    w = client.post("/api/water/estimate", headers=h, json={"crop": "wheat", "planting_date": "2030-11-15", "area_ha": 10})
    assert w.status_code == 200, w.text
    wat = w.json()
    assert wat["season_days"] == len(wat["daily"]) == 135
    assert abs(wat["gross_irrigation_m3_total"] - wat["gross_irrigation_m3_per_ha"] * 10) <= 10

    pdf = client.get(f"/api/reports/{wat['analysis_id']}/pdf", headers=h)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    pdf2 = client.get(f"/api/reports/{rec['analysis_id']}/pdf", headers=h)
    assert pdf2.status_code == 200
    xl = client.post("/api/reports/excel", headers=h, json={"analysis_ids": [rec["analysis_id"], wat["analysis_id"]]})
    assert xl.status_code == 200 and xl.content[:2] == b"PK"
    for lang in ("en", "ar"):
        p = client.get(f"/api/reports/{rec['analysis_id']}/pdf?lang={lang}", headers=h)
        assert p.status_code == 200 and p.content[:4] == b"%PDF"
        x = client.post("/api/reports/excel", headers=h, json={"analysis_ids": [rec["analysis_id"], wat["analysis_id"]], "lang": lang})
        assert x.status_code == 200 and x.content[:2] == b"PK"
    assert client.get(f"/api/reports/{rec['analysis_id']}/pdf?lang=fr", headers=h).status_code == 422
    assert client.get("/api/reports/regions/pdf?lang=ar", headers=h).content[:4] == b"%PDF"
    assert client.get("/api/reports/regions/pdf").status_code == 401

    d = client.get("/api/dashboard/summary", headers=h).json()
    assert d["farms"] == 1 and d["analyses"] == {"recommendation": 1, "water": 1}
    assert d["avg_gross_irrigation_m3_ha"] == wat["gross_irrigation_m3_per_ha"]

    # Another user cannot read these analyses.
    other = auth_headers(client, "c@example.com")
    assert client.get(f"/api/analyses/{wat['analysis_id']}", headers=other).status_code == 404
    assert client.get(f"/api/reports/{wat['analysis_id']}/pdf", headers=other).status_code == 404


def test_yield_without_trained_model_is_honest(client):
    h = auth_headers(client, "d@example.com")
    assert client.get("/api/yield/model").json()["trained"] is False
    r = client.post("/api/yield/predict", headers=h, json={"crop": "wheat", "area_ha": 10})
    assert r.status_code == 503 and "not been trained" in r.json()["detail"]


def test_validation(client):
    h = auth_headers(client, "e@example.com")
    assert client.post("/api/crops/recommend", headers=h, json={"soil_ph": 20, "soil_ece": 1}).status_code == 422
    assert client.post("/api/water/estimate", headers=h, json={"crop": "rice", "planting_date": "2030-01-01"}).status_code == 422
    assert client.get("/api/weather/forecast").status_code == 501


def test_land_regions_and_region_in_result(client, monkeypatch):
    from app.services import land

    regions = client.get("/api/land/regions").json()["regions"]
    assert len(regions) == 13
    assert {r["zone"] for r in regions} == {"central", "east", "west", "north", "south"}
    assert all(16 < r["site"]["latitude"] < 33 and 34 < r["site"]["longitude"] < 56 for r in regions)

    fake = {"overlay": {"png": "x", "bounds": [[0, 0], [1, 1]]}, "classes": []}
    monkeypatch.setattr(land, "analyse_point", lambda *a, **k: dict(fake))
    h = auth_headers(client, "land@example.com")
    out = client.post("/api/land/analyze", headers=h, json={"latitude": 18.22, "longitude": 42.51}).json()
    assert out["region"]["name"] == "Asir" and out["region"]["zone"] == "south"
    out = client.post("/api/land/analyze", headers=h, json={"latitude": 18.22, "longitude": 42.51, "region": "جازان"}).json()
    assert out["region"]["name"] == "Jazan" and out["region"]["how"] == "chosen"
    assert client.post("/api/land/analyze", headers=h, json={"region": "Atlantis"}).status_code == 422


def test_points_outside_saudi_are_rejected(client):
    h = auth_headers(client, "f@example.com")
    for path, body in [
        ("/api/yield/predict", {"crop": "wheat", "area_ha": 5, "latitude": 51.5, "longitude": -0.1}),
        ("/api/crops/recommend", {"soil_ph": 7.8, "soil_ece": 2, "latitude": 30.0, "longitude": 31.2}),
        ("/api/water/estimate", {"crop": "wheat", "planting_date": "2030-11-15", "latitude": 26.3, "longitude": 60.0}),
        ("/api/farms", {"farm_name": "Cairo", "latitude": 30.0, "longitude": 31.2}),
    ]:
        r = client.post(path, headers=h, json=body)
        assert r.status_code == 422, path
        assert "outside Saudi Arabia" in r.text


def test_farm_gets_region_name(client):
    h = auth_headers(client, "g@example.com")
    farm = client.post("/api/farms", headers=h, json={"farm_name": "Abha farm", "latitude": 18.2, "longitude": 42.5}).json()
    assert farm["location_name"] == "Asir"
    farm = client.post("/api/farms", headers=h, json={"farm_name": "Named", "location_name": "Wadi X", "latitude": 26.3, "longitude": 43.9}).json()
    assert farm["location_name"] == "Wadi X"
