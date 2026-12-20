# Crop recommendation

**Current state:** rule-based scorer in `backend/app/services/suitability.py`, not a trained model.

A trained classifier (the plan's Random Forest) needs labelled examples of the
form *site conditions → crop that performed well there*, from Saudi farms. No
open dataset provides that. The popular Kaggle "crop recommendation" dataset is
Indian, contains none of dates, alfalfa or onions under Saudi conditions, and
its labels are partly synthetic, so training on it would give confident but
irrelevant answers for Al-Qassim.

The rule-based scorer combines published, citable relationships:

| Factor | Source |
|---|---|
| Seasonal irrigation need | FAO-56 Penman-Monteith on NASA POWER weather (`services/water.py`) |
| Salinity yield loss | Maas & Hoffman (1977), FAO-29 Table 4 |
| Temperature and pH | ECOCROP-style optimal/absolute ranges (configurable, least certain) |
| Soil texture | Coarse fit table, deliberately mild |

## Regional awareness (all 13 regions)
A region (picked, or the nearest to the map point) supplies site defaults from
`backend/app/services/region_profiles.py`, built by `build_region_profiles.py`:

| Input | Source |
|---|---|
| Elevation (FAO-56 air pressure) | Copernicus GLO-30 DEM read at the map point per request (regional site value as fallback) |
| Topsoil pH and texture | ISRIC SoilGrids 2.0, 0-30 cm depth-weighted, averaged over the site and 4 points ~6 km around it (SoilGrids masks towns) |
| Climate, season temperature, water need | NASA POWER typical year at the map point, per request; temperatures lapse-rate corrected (6.5 °C/km) from the ~50 km grid cell's mean height to the DEM height, which cools Abha and Al-Baha by about 7 °C |
| Salinity (ECe) | ISRIC global soil salinity map 2016 (Ivushkin et al. 2019, ~250 m, CC-BY): expected ECe from class shares within ~6 km of the regional site (1.2-2.5 dS/m); the user's lab value wins |

User-entered soil values always override the regional defaults. Each crop is
scored at every planting month it allows and the best month is kept, so the
highland spring, the Jazan summer and the central winter calendars all follow
from one catalogue. Sorghum, grapes, olive and citrus were added for the south,
the highlands and the northern olive belt.

## Path to a trained model
1. Collect field records (soil test, water EC, crop, yield or farmer rating) from pilot farms.
2. Store them in `data/training/crop_recommendation.csv`.
3. Train a Random Forest and compare it with this rule-based scorer as the baseline,
   using a split by farm so the same field never appears in train and test.

## Salinity defaults: how far to trust them
The salinity map is a global random-forest classification into five ECe classes
(<2, 2-4, 4-8, 8-16, >16 dS/m), 67-70% accurate on held-out WoSIS points worldwide.
Around every regional site it shows non-saline or slightly saline land only, so the
defaults fall between 1.2 dS/m (Madinah, Northern Borders) and 2.5 dS/m (Jazan),
below the old flat 4 dS/m. Field studies find much saltier ground in sabkhas and in
parts of old oases (Al-Ahsa, Qassim), which a 250 m global map smooths over.
Read the default as "typical farmland near the site", not as a field value.
