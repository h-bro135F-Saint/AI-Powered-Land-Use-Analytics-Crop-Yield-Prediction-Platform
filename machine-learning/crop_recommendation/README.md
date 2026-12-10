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

## Path to a trained model
1. Collect field records (soil test, water EC, crop, yield or farmer rating) from pilot farms.
2. Store them in `data/training/crop_recommendation.csv`.
3. Train a Random Forest and compare it with this rule-based scorer as the baseline,
   using a split by farm so the same field never appears in train and test.
