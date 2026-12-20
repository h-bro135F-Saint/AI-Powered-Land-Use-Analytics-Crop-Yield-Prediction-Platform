# Land classification

**Current state:** works in all 13 Saudi regions. `backend/app/services/land.py` reads a Sentinel-2 L2A window
(10 m pixels) from the public Earth Search STAC catalogue. Water and vegetation
come from fixed NDWI and NDVI thresholds (vegetation from NDVI 0.15 in Asir, Al-Baha,
Jazan and Makkah, 0.20 elsewhere; see `EVALUATION_VEG.md`); the rest is split into built-up and
bare soil/desert by a gradient boosted classifier trained on ESA WorldCover
labels (`train.py`, results in `EVALUATION.md`). Cloud and shadow pixels are
masked with the Sen2Cor scene classification (SCL) band. Training tiles per
region are listed in `sites.py`.

Thresholds cannot separate irrigated crops from natural vegetation, or bare
farmland from desert, so the plan's six classes need a trained model.

## Path to a trained model
1. Label sample points in each region (pivots, palm groves, urban, sand, sabkha)
   on high-resolution imagery, as a GeoJSON with a `class` property.
2. Extract per-pixel features for a few dates (bands B02-B12, NDVI, NDWI, NDBI,
   seasonal NDVI amplitude, which separates pivots from palms).
3. Train a Random Forest, evaluate with a spatially blocked split (whole tiles
   held out), and report accuracy, per-class precision, recall and F1.
