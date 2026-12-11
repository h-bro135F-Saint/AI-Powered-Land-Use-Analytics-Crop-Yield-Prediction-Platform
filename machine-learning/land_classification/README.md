# Land classification

**Current state:** `backend/app/services/land.py` reads a 2 km × 2 km Sentinel-2 L2A
window (10 m pixels) from the public Earth Search STAC catalogue and classifies
pixels with fixed thresholds on NDVI, NDWI and NDBI into water, dense
vegetation, sparse vegetation, likely built-up and bare soil/desert. Cloud and
shadow pixels are masked with the Sen2Cor scene classification (SCL) band.

Thresholds cannot separate irrigated crops from natural vegetation, or bare
farmland from desert, so the plan's six classes need a trained model.

## Path to a trained model
1. Label sample points in Al-Qassim (pivots, palm groves, urban, sand, sabkha)
   on high-resolution imagery, as a GeoJSON with a `class` property.
2. Extract per-pixel features for a few dates (bands B02-B12, NDVI, NDWI, NDBI,
   seasonal NDVI amplitude, which separates pivots from palms).
3. Train a Random Forest, evaluate with a spatially blocked split (whole tiles
   held out), and report accuracy, per-class precision, recall and F1.
