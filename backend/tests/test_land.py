from pathlib import Path

import numpy as np
import pytest

from app.services.land import (
    BANDS,
    _box_mean,
    built_up_model,
    class_shares,
    classify,
    indices,
    overlay_png,
    pixel_features,
    reflectance,
    refine_built_up,
)

PATCHES = Path(__file__).with_name("data_land_patches.npz")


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

    scene = land.Scene("S2X_TEST", "2026-10-14T07:52:30Z", 0.1, {k: k for k in (*BANDS, "scl")})
    monkeypatch.setattr(land, "find_scene", lambda *a, **k: scene)
    # NDVI 0.33 -> vegetation everywhere (Earth Search DN = reflectance * 10000)
    dn = {"blue": 1600, "red": 2000, "nir": 4000, "green": 1800, "swir16": 2500, "swir22": 2200, "scl": 4}
    seen = []

    def fake_read(href, lon, lat, half, shape):
        seen.append((href, shape))
        return np.full(shape, dn[href], dtype="float32"), (43.9, 26.3, 44.0, 26.4)

    monkeypatch.setattr(land, "_read_window", fake_read)
    out = land.analyse_point(26.33, 43.97, date(2026, 9, 1), date(2026, 11, 1), half_size_m=500)
    assert sorted(h for h, _ in seen) == sorted((*BANDS, "scl"))
    assert all(s == (100, 100) for _, s in seen)
    assert out["vegetation_cover"] == 1.0 and out["valid_pixel_share"] == 1.0
    assert set(out["timing_s"]) == {"search", "read", "total"}


def test_box_mean_matches_direct_mean():
    a = np.arange(49, dtype="float32").reshape(7, 7)
    assert np.isclose(_box_mean(a, 3)[3, 3], a[2:5, 2:5].mean())
    assert pixel_features(*(np.full((5, 5), 0.2, "float32") for _ in BANDS)).shape == (5, 5, 16)


@pytest.fixture
def repo_built_model(monkeypatch):
    """The committed built-up model (tests otherwise point models_dir at a temp dir)."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "models_dir", Path(__file__).resolve().parents[2] / "machine-learning" / "saved_models")
    built_up_model.cache_clear()
    yield built_up_model()
    built_up_model.cache_clear()


def _built_share(name: str, refine: bool) -> float:
    z = np.load(PATCHES)
    refl = {b: reflectance(z[f"{name}_{b}"].astype("float32"), str(z[f"{name}_date"])) for b in BANDS}
    idx = indices(refl["red"], refl["nir"], refl["green"], refl["swir16"])
    cls = classify(idx["ndvi"], idx["ndwi"], idx["ndbi"])
    if refine:
        model, meta = built_up_model()
        cls = refine_built_up(cls, pixel_features(*(refl[b] for b in BANDS)), model, meta["threshold"])
    return float((cls == 3).mean())


def test_built_up_model_fixes_bright_desert(repo_built_model):
    assert repo_built_model is not None
    # Real 640 m Sentinel-2 patches (16 June 2026) that the model never saw in training.
    # Open desert south-west of Buraydah: WorldCover says 100% bare.
    assert _built_share("desert", refine=False) > 0.5  # the old NDBI rule calls it built-up
    assert _built_share("desert", refine=True) < 0.05
    # Town centre (WorldCover >99% built-up): the model must still find it.
    assert _built_share("town", refine=True) > 0.7


def test_health_reports_built_up_model(repo_built_model):
    from fastapi.testclient import TestClient

    from app.main import app

    body = TestClient(app).get("/api/health?models=true").json()
    assert body["land_built_up_model"].startswith("built-hgb-")


def test_earth_search_offset_already_applied():
    dn = np.array([326.0, 180.0])  # open sea, green and NIR, scene S2B_38QKD_20261001
    assert np.allclose(reflectance(dn, "2026-10-01"), [0.0326, 0.018])
    # Data that still carries the baseline 04.00 offset
    assert np.allclose(reflectance(np.array([1326.0]), "2026-10-01", offset_applied=False), [0.0326])
    assert np.allclose(reflectance(np.array([326.0]), "2021-10-01", offset_applied=False), [0.0326])


def test_sea_is_water():
    # Red Sea off Jazan: low green, lower NIR. The double offset made these negative.
    g, n, r, s = (reflectance(np.array([[v]]), "2026-10-01") for v in (326.0, 180.0, 232.0, 120.0))
    idx = indices(r, n, g, s)
    assert classify(idx["ndvi"], idx["ndwi"], idx["ndbi"])[0, 0] == 0


def test_south_west_counts_sparser_vegetation():
    from app.services.land import sparse_ndvi_threshold

    ndvi = np.array([[0.17, 0.25]], dtype="float32")
    zero = np.zeros_like(ndvi)
    assert sparse_ndvi_threshold("Asir") == 0.15 and sparse_ndvi_threshold("Riyadh") == 0.20
    assert sparse_ndvi_threshold(None) == 0.20
    default = classify(ndvi, zero, zero)
    south_west = classify(ndvi, zero, zero, veg_min=sparse_ndvi_threshold("Al-Baha"))
    assert default[0, 0] != 2 and default[0, 1] == 2
    assert south_west[0, 0] == 2 and south_west[0, 1] == 2
