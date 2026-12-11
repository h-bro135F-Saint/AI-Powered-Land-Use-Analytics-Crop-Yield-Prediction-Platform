"""SQLAlchemy engine and session factory."""
from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import settings


class Base(DeclarativeBase):
    pass


_connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
_pool_args = {"poolclass": NullPool} if settings.db_null_pool else {"pool_pre_ping": True}
engine = create_engine(settings.database_url, connect_args=_connect_args, **_pool_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create tables. On PostgreSQL, also add PostGIS point geometries."""
    from app import models  # noqa: F401  (registers tables)

    if not settings.db_init_on_startup:
        return
    Base.metadata.create_all(engine)
    if engine.dialect.name == "postgresql":
        _add_postgis_columns()


def _add_postgis_columns() -> None:
    # Farms and analyses keep lat/lon for portability; on PostGIS we add a
    # geometry column kept in sync by a trigger, so spatial queries can use it.
    stmts = [
        "CREATE EXTENSION IF NOT EXISTS postgis",
        "ALTER TABLE farms ADD COLUMN IF NOT EXISTS geom geometry(Point, 4326)",
        "ALTER TABLE analyses ADD COLUMN IF NOT EXISTS geom geometry(Point, 4326)",
        """
        CREATE OR REPLACE FUNCTION ty_set_geom() RETURNS trigger AS $$
        BEGIN
          IF NEW.latitude IS NOT NULL AND NEW.longitude IS NOT NULL THEN
            NEW.geom := ST_SetSRID(ST_MakePoint(NEW.longitude, NEW.latitude), 4326);
          END IF;
          RETURN NEW;
        END; $$ LANGUAGE plpgsql
        """,
        "DROP TRIGGER IF EXISTS farms_geom ON farms",
        "CREATE TRIGGER farms_geom BEFORE INSERT OR UPDATE ON farms FOR EACH ROW EXECUTE FUNCTION ty_set_geom()",
        "DROP TRIGGER IF EXISTS analyses_geom ON analyses",
        "CREATE TRIGGER analyses_geom BEFORE INSERT OR UPDATE ON analyses FOR EACH ROW EXECUTE FUNCTION ty_set_geom()",
        "CREATE INDEX IF NOT EXISTS farms_geom_idx ON farms USING GIST (geom)",
        "CREATE INDEX IF NOT EXISTS analyses_geom_idx ON analyses USING GIST (geom)",
    ]
    with engine.begin() as conn:
        for s in stmts:
            conn.execute(text(s))
