"""Request and response models."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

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


class FarmIn(BaseModel):
    farm_name: str = Field(max_length=150)
    location_name: str | None = None
    area_hectares: float | None = Field(default=None, gt=0, le=100000)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class FarmOut(FarmIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


class Location(BaseModel):
    latitude: float = Field(26.33, ge=-90, le=90)
    longitude: float = Field(43.97, ge=-180, le=180)
    farm_id: int | None = None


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
