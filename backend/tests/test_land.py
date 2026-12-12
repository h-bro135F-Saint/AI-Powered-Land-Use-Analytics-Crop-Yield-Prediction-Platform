import numpy as np

from app.services.land import class_shares, classify, indices, overlay_png


def test_indices_and_classes():
    # columns: water, dense crop, sparse veg, built-up, bare sand
    red = np.array([[0.03, 0.04, 0.10, 0.20, 0.30]])
    nir = np.array([[0.02, 0.40, 0.20, 0.22, 0.35]])
    green = np.array([[0.08, 0.08, 0.10, 0.18, 0.25]])
    swir = np.array([[0.01, 0.20, 0.25, 0.30, 0.40]])
    idx = indices(red, nir, green, swir)
    cls = classify(idx["ndvi"], idx["ndwi"], idx["ndbi"])
    assert cls.tolist() == [[0, 1, 2, 3, 4]]


def test_invalid_pixels_and_shares():
    ndvi = np.array([[0.5, np.nan], [0.1, 0.1]])
    zero = np.zeros_like(ndvi)
    cls = classify(ndvi, zero, zero, valid=np.array([[True, True], [True, False]]))
    assert cls[0, 1] == 255 and cls[1, 1] == 255
    shares = {s["class"]: s["share"] for s in class_shares(cls)}
    assert shares["dense_vegetation"] == 0.5 and shares["bare"] == 0.5
    assert overlay_png(cls).startswith("data:image/png;base64,")


def test_analyse_point_reads_bands_in_parallel(monkeypatch):
    from datetime import date

    from app.services import land

    scene = land.Scene("S2X_TEST", "2026-10-14T07:52:30Z", 0.1, {k: k for k in ("red", "nir", "green", "swir16", "scl")})
    monkeypatch.setattr(land, "find_scene", lambda *a, **k: scene)
    # 0.30 nir, 0.10 red -> dense vegetation everywhere (DN = refl * 10000 + 1000)
    dn = {"red": 2000, "nir": 4000, "green": 1800, "swir16": 2500, "scl": 4}
    seen = []

    def fake_read(href, lon, lat, half, shape):
        seen.append((href, shape))
        return np.full(shape, dn[href], dtype="float32"), (43.9, 26.3, 44.0, 26.4)

    monkeypatch.setattr(land, "_read_window", fake_read)
    out = land.analyse_point(26.33, 43.97, date(2026, 9, 1), date(2026, 11, 1), half_size_m=500)
    assert sorted(h for h, _ in seen) == ["green", "nir", "red", "scl", "swir16"]
    assert all(s == (100, 100) for _, s in seen)
    assert out["vegetation_cover"] == 1.0 and out["valid_pixel_share"] == 1.0
    assert set(out["timing_s"]) == {"search", "read", "total"}
