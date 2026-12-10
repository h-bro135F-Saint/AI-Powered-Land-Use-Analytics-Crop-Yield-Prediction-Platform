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
