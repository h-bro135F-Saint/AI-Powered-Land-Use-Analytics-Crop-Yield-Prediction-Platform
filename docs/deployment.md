# Deployment (Vercel + Supabase)

The live app runs as one Vercel project:

- **Frontend**: the Vite build in `frontend/` is served as static files.
- **API**: `api/index.py` wraps the FastAPI app in `backend/` as a single Python
  function. `vercel.json` sends every `/api/*` request to it and every other
  path to `index.html`, so the React app and the API share one domain and the
  frontend needs no `VITE_API_URL`.
- **Database**: Supabase PostgreSQL with PostGIS, schema `terrayeld`.

`requirements.txt` at the repo root holds the API's runtime packages only
(no XGBoost or pytest), to keep the function bundle under Vercel's 500 MB
Python limit. The trained model in `machine-learning/saved_models/` is
bundled through `includeFiles`.

## Database setup (once per Supabase project)

1. Create the API's login role in the SQL editor, with a long random password:

   ```sql
   create role terrayeld_app login password '<random password>' connection limit 40;
   grant terrayeld_app to postgres;
   grant usage on schema extensions to terrayeld_app;
   ```

2. Run the files in `supabase/migrations/` in name order
   (`20261212000000_terrayeld_schema.sql`, then `20261221000000_feedback.sql`).

The tables live in their own schema, which Supabase's REST API does not
expose, and have row level security on with no policies, so the public
anon key cannot read them. Only `terrayeld_app` (the table owner) can.

## Vercel environment variables

| Name | Value |
| --- | --- |
| `TY_DATABASE_URL` | `postgresql+psycopg2://terrayeld_app.<project-ref>:<password>@<pooler-host>:6543/postgres?sslmode=require` (Supabase transaction pooler) |
| `TY_JWT_SECRET` | a long random string |
| `TY_DB_INIT_ON_STARTUP` | `false` (schema comes from the migration) |
| `TY_DB_NULL_POOL` | `true` (the Supabase pooler does the pooling) |
| `TY_DATA_DIR` | `/tmp/terrayeld-data` (only `/tmp` is writable on Vercel) |
| `TY_CORS_ORIGINS` | `[]` (same origin, no CORS needed) |
| `TY_ADMIN_EMAILS` | JSON list of accounts that can read the feedback inbox, e.g. `["you@example.com"]` |

Pushes to `main` deploy to production; other branches get preview URLs.

## Usage analytics and feedback

- **Vercel Web Analytics** (`@vercel/analytics`, mounted in `frontend/src/main.jsx`)
  counts page views and visitors without cookies and without storing IP
  addresses. Turn it on once under the project's **Analytics** tab; the numbers
  show there. Query strings are stripped before sending.
- **Feedback**: the floating *Feedback* button (every page, English and
  Arabic) posts to `POST /api/feedback`, which stores rows in
  `terrayeld.feedback`. Accounts in `TY_ADMIN_EMAILS` (or with role `admin`)
  see *Feedback inbox* in the menu (`/app/feedback`): filter, mark read/done,
  download CSV.

## Limits to know

- Functions stop after 120 s (`maxDuration`). A Sentinel-2 land analysis reads
  remote imagery and is the slowest call.
- The rate limiter in `app/main.py` is per instance, so it is looser on Vercel
  than on a single server.
- NASA POWER responses are cached in `/tmp`, which is cleared when an
  instance is recycled.
