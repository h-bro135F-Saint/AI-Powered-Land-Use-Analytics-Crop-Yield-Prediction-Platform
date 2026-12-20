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
Rows: crop × country × harvest year (Saudi Arabia + 15 arid peers). Target:
the change from last season, log(yield / last yield), on FAOSTAT yields with
FAO-imputed values excluded. Features (yield path only): last season's change,
the change before it, last season vs its 3-season mean, and the 8-season log
trend. Model: mean of ridge, Huber and gradient boosting
(`app/ml/yield_model.py`), so with no signal it falls back to last year's
yield. Evaluation is rolling origin (each season predicted from earlier
seasons only): validation 2006-2015 to compare designs, test 2016-latest,
plus Saudi rows, per crop, leave-one-country-out and a year-block bootstrap of
the gain over last year's yield. Season climate (NASA POWER) was tested and
did not reduce held-out error, so it is not used. Interval: split conformal on
relative validation errors (80% nominal), coverage checked on test years,
widened by sqrt(steps) when forecasting more than one season ahead. The API
applies the Maas-Hoffman salinity factor after the model when the user gives
soil ECe. Regional level: the national forecast is scaled to the field's
region (all 13 regions; chosen, or nearest to the map point) by the region's
latest GASTAT yield divided by GASTAT's national yield, for wheat, barley and
date palm, where that ratio beat the national yield in a 2018-2021 backtest.
Tomato and potato regional figures did not, so those stay national. Data:
`machine-learning/preprocessing/fetch_gastat.py` →
`yield_prediction/gastat_regional_yields.csv`. See
`machine-learning/yield_prediction/EVALUATION.md`.

## Land analysis
Works anywhere in Saudi Arabia; the Land page has a picker for all 13 regions
and the API reports the region of the point (nearest region centre, or the one
passed as `region`).

NDVI ≥ 0.40 dense vegetation; 0.20-0.40 sparse vegetation; NDWI > 0.20 water.
SCL mask removes cloud, shadow and no-data pixels. The remaining pixels are
split into built-up and bare soil/desert by a gradient boosted classifier
(`saved_models/built_up_model.joblib`) on six Sentinel-2 bands, NDVI, NDWI,
NDBI, a SWIR ratio, brightness and local texture (5 and 11 pixel windows).
It is trained on ESA WorldCover 2021 labels (50 built-up vs 60 bare) in 210
windows from 18 Sentinel-2 scenes covering all 13 regions, including coast,
escarpment mountains and sand seas, and checked on 150 windows from other dates
and with leave-one-region-out cross-validation. Details:
`machine-learning/land_classification/EVALUATION.md`.

Reflectance: Earth Search COGs already have the processing baseline 04.00
offset removed (`earthsearch:boa_offset_applied`). Until December 2026 the
service subtracted it a second time, which turned open sea into negative
reflectance (missed as water on every coast) and made dark rock and shade read
as vegetation in the mountains and lava fields. Fixed in the same change that
added all regions.

Why a model for built-up: the NDBI rule (NDBI > 0.10 with NDVI < 0.20) fires
on bright desert soil. On the 150 test windows it agrees with WorldCover's
built-up class with F1 0.14 and labels 66% of open land built-up; the model
scores F1 0.72 with 0.8% false built-up in open land.

If the model file is missing or cannot be loaded, the service falls back to
the NDBI rule and says so in the `method` field.

Speed on Vercel (fra1): the STAC search takes about 0.6 s and the seven band
windows (six bands plus SCL) are read in parallel. The built-up model adds about
0.1 s for a 2 km window and about 3-4 s for the largest 10 km window.
