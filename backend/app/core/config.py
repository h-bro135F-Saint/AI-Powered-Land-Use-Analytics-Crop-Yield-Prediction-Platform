"""Application settings, read from environment variables (or a .env file)."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="TY_", extra="ignore")

    app_name: str = "TerraYeld 2 API"
    # SQLite keeps local development dependency-free; docker-compose sets a PostGIS URL.
    database_url: str = f"sqlite:///{REPO_ROOT / 'terrayeld.db'}"
    # Create tables on startup. Turn off where the schema is managed by
    # migrations (Supabase: supabase/migrations) and the role cannot run DDL.
    db_init_on_startup: bool = True
    # Serverless hosts (Vercel) behind a transaction pooler should not keep
    # their own connection pool between invocations.
    db_null_pool: bool = False
    # Must be overridden in any shared deployment (TY_JWT_SECRET).
    jwt_secret: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60 * 12
    # Accounts that can read the feedback inbox, as a JSON list:
    # TY_ADMIN_EMAILS='["you@example.com"]'. Users with role "admin" can too.
    admin_emails: list[str] = []
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    data_dir: Path = REPO_ROOT / "data"
    models_dir: Path = REPO_ROOT / "machine-learning" / "saved_models"
    reports_dir: Path = REPO_ROOT / "reports"

    nasa_power_url: str = "https://power.larc.nasa.gov/api/temporal"
    stac_url: str = "https://earth-search.aws.element84.com/v1"
    http_timeout_s: float = 60.0

    # Pilot region: Al-Qassim, centred on Buraydah.
    pilot_region: str = "Al-Qassim"
    pilot_lat: float = 26.33
    pilot_lon: float = 43.97
    pilot_elevation_m: float = 650.0


settings = Settings()
