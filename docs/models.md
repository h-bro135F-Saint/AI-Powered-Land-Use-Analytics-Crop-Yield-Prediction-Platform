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

## Land analysis (rule-based)
NDVI ≥ 0.40 dense vegetation; 0.20-0.40 sparse vegetation; NDWI > 0.20 water;
NDBI > 0.10 with NDVI < 0.20 likely built-up; otherwise bare soil/desert.
SCL mask removes cloud, shadow and no-data pixels.

Known weakness (checked on the 2026-10-14 scene, tile 38RLQ): bright desert
soil around Buraydah has SWIR well above NIR, so NDBI passes 0.10 and much
open desert is labelled built-up (64% of a 10 km window south of the city).
Built-up pixels in the city centre are darker (median red 0.16 against 0.29 for
the misclassified desert), but the ranges overlap, so a single brightness cut
does not fix it. A reference layer such as ESA WorldCover (10 m, open on AWS)
would be the next step.

Speed on Vercel (fra1): the STAC search takes about 0.6 s and the five band
windows are read in parallel, so a 10 km window finishes in about 3 s.
