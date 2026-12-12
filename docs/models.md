# Models and methods

## Water requirement (FAO-56)
Daily ET0 with the FAO Penman-Monteith equation (Eq. 6) from NASA POWER Tmax,
Tmin, RH, 2 m wind and all-sky solar radiation; net radiation from Eq. 37-39;
G = 0. ETc = Kc × ET0 with the FAO-56 single crop coefficient curve. Effective
rain: 80% of daily rain above 5 mm. Gross irrigation = net / application
efficiency (drip 0.90, centre pivot 0.80, sprinkler 0.75, surface 0.60).
Future seasons use a typical year: the per-calendar-day mean of the last 10 years.

## Crop suitability (rule-based)
Weighted geometric mean of factor scores (salinity, temperature, pH, water,
texture), scaled to 0-100 and banded as in the plan (80+ Highly Suitable,
60-79 Suitable, 40-59 Moderately Suitable, 20-39 Low, below 20 Unsuitable).
A factor at zero (for example soil far too saline) makes the crop Unsuitable.

## Yield (trained)
Rows: crop × country × harvest year. Target: FAOSTAT yield (t/ha), excluding
FAO-imputed values. Features: crop, year, yields of the previous year and
previous three years, and growing-season climate (mean Tmax, Tmin, RH, solar
radiation, total rain, heat above 35 °C). Candidates: ridge, random forest,
XGBoost; compared with last-year and 3-year-mean baselines on a temporal
holdout, on Saudi rows only, and leave-one-country-out. Interval: split
conformal on relative residuals (80% nominal), with coverage checked on the
test years. The API applies the Maas-Hoffman salinity factor after the model
when the user gives soil ECe.

## Land analysis
NDVI ≥ 0.40 dense vegetation; 0.20-0.40 sparse vegetation; NDWI > 0.20 water.
SCL mask removes cloud, shadow and no-data pixels. The remaining pixels are
split into built-up and bare soil/desert by a gradient boosted classifier
(`saved_models/built_up_model.joblib`) on six Sentinel-2 bands, NDVI, NDWI,
NDBI, a SWIR ratio, brightness and local texture (5 and 11 pixel windows).
It was trained on ESA WorldCover 2021 labels (50 built-up vs 60 bare) in 60
windows of two October 2026 scenes and checked on 70 unseen windows from June
2026 scenes and another tile (38RMP). Details:
`machine-learning/land_classification/EVALUATION.md`.

Why: the old rule (NDBI > 0.10 with NDVI < 0.20 = built-up) fires on bright
desert soil, whose SWIR is well above NIR. On the unseen test windows it agreed
with WorldCover's built-up class with F1 0.14 and labelled 95% of open land
built-up; the model scores F1 0.75 with 0.2% false built-up in open land. In a
10 km window south of Buraydah (24 Oct 2026 scene) built-up fell from 66.8% to
15.2% (WorldCover: 11.2%).

If the model file is missing or cannot be loaded, the service falls back to
the NDBI rule and says so in the `method` field.

Speed on Vercel (fra1): the STAC search takes about 0.6 s and the seven band
windows (six bands plus SCL) are read in parallel. The built-up model adds about
0.1 s for a 2 km window and about 3-4 s for the largest 10 km window.
