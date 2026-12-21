"""Request and response models."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

Texture = Literal["sand", "loamy_sand", "sandy_loam", "loam", "clay_loam", "clay"]
Irrigation = Literal["drip", "center_pivot", "sprinkler", "surface"]


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=150)
    role: Literal["farmer", "consultant", "researcher"] = "farmer"


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str | None
    role: str
    created_at: datetime
    # True for accounts that may read the feedback inbox (role "admin" or an
    # email listed in TY_ADMIN_EMAILS). Filled in by the /me endpoint.
    is_admin: bool = False


# Saudi Arabia's bounding box, with a small margin. Every model, region table
# and data source here covers the Kingdom only, so a point outside it would
# silently borrow the nearest region's numbers.
SAUDI_LAT = (16.0, 32.5)
SAUDI_LON = (34.0, 56.0)
OUTSIDE_SAUDI = "The point is outside Saudi Arabia. TerraYeld covers the 13 Saudi regions only."


class FarmIn(BaseModel):
    farm_name: str = Field(min_length=1, max_length=150)
    location_name: str | None = Field(default=None, max_length=150)
    area_hectares: float | None = Field(default=None, gt=0, le=100000)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)

    @model_validator(mode="after")
    def _in_saudi(self):
        _check_saudi(self.latitude, self.longitude)
        return self


class FarmOut(FarmIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime

    @model_validator(mode="after")
    def _in_saudi(self):  # stored rows are returned as they are
        return self


class Location(BaseModel):
    latitude: float = Field(26.33, ge=-90, le=90)
    longitude: float = Field(43.97, ge=-180, le=180)
    farm_id: int | None = None

    @model_validator(mode="after")
    def _in_saudi(self):
        _check_saudi(self.latitude, self.longitude)
        return self


def _check_saudi(lat: float, lon: float) -> None:
    if not (SAUDI_LAT[0] <= lat <= SAUDI_LAT[1] and SAUDI_LON[0] <= lon <= SAUDI_LON[1]):
        raise ValueError(OUTSIDE_SAUDI)


class RecommendIn(Location):
    region: str | None = Field(default=None, max_length=40, description="Saudi administrative region; default: nearest to the point")
    soil_ph: float | None = Field(default=None, ge=3, le=11, description="Leave empty to use the region's SoilGrids topsoil pH")
    soil_ece: float | None = Field(default=None, ge=0, le=60, description="Soil salinity, ECe in dS/m; leave empty for the generic default")
    soil_texture: Texture | None = Field(default=None, description="Leave empty to use the region's SoilGrids texture")
    season_temp_c: float | None = Field(default=None, ge=-10, le=50, description="Leave empty to use NASA POWER climate per crop season")
    water_available_m3_ha: float | None = Field(default=None, ge=0, le=100000)
    irrigation: Irrigation = "center_pivot"
    nitrogen: float | None = Field(default=None, ge=0)
    phosphorus: float | None = Field(default=None, ge=0)
    potassium: float | None = Field(default=None, ge=0)
    crops: list[str] | None = None
    save: bool = True


class WaterIn(Location):
    crop: str
    planting_date: date
    irrigation: Irrigation = "center_pivot"
    area_ha: float | None = Field(default=None, gt=0, le=100000)
    elevation_m: float | None = Field(default=None, ge=-100, le=5000)
    save: bool = True


class YieldIn(Location):
    crop: str
    area_ha: float = Field(gt=0, le=100000)
    harvest_year: int | None = Field(default=None, ge=2001, le=2100)
    soil_ece: float | None = Field(default=None, ge=0, le=60)
    region: str | None = Field(default=None, max_length=40, description="Saudi administrative region; default: nearest to the point")
    palms: int | None = Field(default=None, ge=1, le=2_000_000, description="Date palm only: number of fruitful palms on the farm")
    save: bool = True


class LandIn(Location):
    start: date | None = None
    end: date | None = None
    half_size_m: float = Field(1000, ge=100, le=5000)
    max_cloud: float = Field(20, ge=0, le=100)
    region: str | None = Field(None, description="Saudi region name (English or Arabic). Empty: nearest to the point.")
    save: bool = True


class AnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    kind: str
    title: str
    latitude: float | None
    longitude: float | None
    farm_id: int | None
    inputs: dict
    outputs: dict
    model_version: str | None
    created_at: datetime


class AnalysisSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    kind: str
    title: str
    latitude: float | None
    longitude: float | None
    created_at: datetime


FeedbackCategory = Literal["bug", "idea", "accuracy", "other"]


class FeedbackIn(BaseModel):
    rating: int | None = Field(default=None, ge=1, le=5)
    category: FeedbackCategory = "other"
    message: str = Field(min_length=3, max_length=2000)
    contact: str | None = Field(default=None, max_length=150)
    page: str | None = Field(default=None, max_length=200)
    lang: Literal["en", "ar"] | None = None
    # Honeypot: a hidden field people never fill in. Bots that do are ignored.
    website: str | None = Field(default=None, max_length=200)


class FeedbackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    rating: int | None
    category: str
    message: str
    contact: str | None
    page: str | None
    lang: str | None
    status: str
    user_email: str | None = None
    user_role: str | None = None


class FeedbackStatusIn(BaseModel):
    status: Literal["new", "read", "done"]
