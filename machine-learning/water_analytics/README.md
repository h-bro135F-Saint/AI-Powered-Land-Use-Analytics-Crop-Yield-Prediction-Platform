# Water analytics

Implemented in `backend/app/services/water.py` (FAO-56 Penman-Monteith ET0 and
single crop coefficient ETc = Kc × ET0), with crop coefficients and stage lengths
in `backend/app/services/crops.py`.

Validated in `backend/tests/test_water.py` against FAO-56 worked examples
(saturation vapour pressure table, Example 2 γ, Example 14 wind height,
Example 18 Ra, ea and ET0 = 3.9 mm/day).

Still to validate: comparison with lysimeter or station-based ET0 for Al-Qassim,
and Kc values for local date palm and alfalfa practice.
