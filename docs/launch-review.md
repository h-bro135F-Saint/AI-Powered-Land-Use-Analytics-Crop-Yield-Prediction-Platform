# Launch review (21 December 2026)

End-to-end check of the live stack (Vercel function, Supabase database, NASA
POWER, Sentinel-2 on AWS, trained models) before launch. Every feature was run
through the real app on a preview deployment that shares the production
database, for six farms in four regions.

## Results

| Feature | Result | Time |
|---|---|---|
| Health, database, land model | OK | under 0.1 s |
| Water estimate, observed past season | OK, 6 of 6 farms | 0.7 to 1.6 s |
| Water estimate, future season (typical year) | OK, 6 of 6 farms | 0.1 to 1.6 s |
| Land analysis (Sentinel-2) | OK, 6 of 6 farms | 2.6 to 4.9 s |
| Crop recommendation | OK, 4 of 4 farms | 1.0 to 2.2 s |
| Yield prediction | OK, 6 of 6 farms (wheat, barley, potato, date palm, onion, tomato) | under 0.2 s |
| PDF reports, English and Arabic | OK, 16 of 16 | under 0.3 s |
| Excel export, regions PDF, dashboard | OK | under 0.3 s |
| Errors: no token, point outside Saudi Arabia, unknown crop, bad dates, unknown region, another user's analysis | 401, 422, 422, 422, 422, 404 as expected | |

The UI was also walked page by page in English (desktop) and Arabic (phone
width) with no script errors.

## Found and fixed

1. **The database was paused.** Supabase pauses free projects after a week
   without activity, so nobody could log in. It was restored, and a daily
   Vercel cron now calls `/api/health?db=true` to keep it active.
2. **About 30% of Saudi land was placed in the wrong region.** Points were
   matched to the nearest region centroid, so for example Wadi Al-Dawasir
   counted as Asir. That changed soil defaults, the vegetation threshold and
   the regional yield factor. Points are now placed by the region outlines.
3. **The land map opened on town centres** for Qassim, Riyadh and Jazan, so a
   first analysis showed mostly "built-up". It now opens on farmland there
   (Al-Khabra, Wadi Al-Dawasir, the Sabya plain).
4. **Outage messages showed raw proxy errors.** Weather and satellite outages
   now show a short message in the user's language, and the details go to the
   server log.
5. Alfalfa is labelled as one cutting cycle in Arabic too.

## Added for launch

* User guide in English and Arabic, in the app at `/help` (public) and
  `/app/help`, from `frontend/src/guide/`.
* One-click demo login on the login page, and demo links on the landing page.
* Two shared demo accounts with farms and saved analyses:

  | Account | Email | Password | Farms |
  |---|---|---|---|
  | Farmer | demo.farmer@terrayeld.app | TerraDemo2026 | Al-Khabra wheat (Qassim), Wadi Al-Dawasir alfalfa (Riyadh), Qassim potato |
  | Consultant | demo.consultant@terrayeld.app | TerraDemo2026 | Al-Ahsa palm grove, Jazan sorghum, Qatif vegetables |

## Known limits to keep in mind

* Region default sites for crop soil and elevation are still town-centred for
  some regions (Hail, Sakaka, Tabuk, Arar). The soil values come from points
  around them, so they are reasonable, but farm-centred sites would be better.
* Demo accounts are shared: anyone can add or delete their farms and
  analyses. Reseed them if they get messy.
* The rate limit is per Vercel instance, so it is looser than 120 requests a
  minute in practice.
