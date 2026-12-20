import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

import pytest

_tmp = Path(tempfile.mkdtemp(prefix="terrayeld-test-"))
os.environ["TY_DATABASE_URL"] = f"sqlite:///{_tmp / 'test.db'}"
os.environ["TY_DATA_DIR"] = str(_tmp / "data")
os.environ["TY_MODELS_DIR"] = str(_tmp / "models")
os.environ["TY_JWT_SECRET"] = "test-secret-with-at-least-32-bytes-of-length"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.water import DailyWeather  # noqa: E402


def fake_days(start: date, end: date) -> list[DailyWeather]:
    """Smooth synthetic weather for tests only (never used by the app)."""
    import math

    out, d = [], start
    while d <= end:
        doy = d.timetuple().tm_yday
        warm = math.sin(2 * math.pi * (doy - 110) / 365)  # peaks in late July
        out.append(DailyWeather(d, 33 + 11 * warm, 18 + 10 * warm, 22 + 6 * warm, 3.0, rh_mean=30 - 12 * warm, precip=0.0))
        d += timedelta(days=1)
    return out


@pytest.fixture
def offline_weather(monkeypatch):
    from app.services import weather

    from app.services import elevation

    monkeypatch.setattr(weather, "history", lambda lat, lon, s, e: fake_days(s, e))
    monkeypatch.setattr(weather, "grid_elevation", lambda lat, lon, s, e: 600.0)
    monkeypatch.setattr(elevation, "point_elevation", lambda lat, lon: None)
    return weather


@pytest.fixture
def client(offline_weather):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


def auth_headers(client, email="farmer@example.com", password="secret-pass-1"):
    client.post("/api/auth/register", json={"email": email, "password": password, "full_name": "Test"})
    token = client.post("/api/auth/login", json={"email": email, "password": password}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
