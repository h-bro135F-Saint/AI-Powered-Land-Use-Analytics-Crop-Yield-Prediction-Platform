# Database

Tables are created by SQLAlchemy on startup (`app/database/session.py`).

| Table | Purpose |
|---|---|
| users | email, bcrypt hash, role (`farmer`, `consultant`, `researcher`, `admin`) |
| farms | owner, name, area, latitude/longitude (+ PostGIS `geom` point) |
| feedback | messages from the in-app feedback form: rating 1-5, category, message, optional contact, page, language, status (`new`/`read`/`done`), optional user |
| analyses | one saved run of recommendation / water / yield / land: JSON inputs and outputs, model version, location (+ `geom`) |

On PostgreSQL the app enables PostGIS, adds `geom geometry(Point, 4326)` to
`farms` and `analyses`, keeps it in sync with a trigger and adds GiST indexes.
The plan's separate soil, weather and prediction tables are covered by the
`analyses` JSON for the MVP; they can be split out when real farm records
arrive. Migrations (Alembic) are planned once the schema settles.
