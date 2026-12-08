from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# --- Auth Schemas ---
class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=6, max_length=100)
    role: Literal["resident", "researcher"] = "resident"


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: str
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# --- Location Schemas (UC3) ---
class GeocodeResult(BaseModel):
    name: Optional[str] = None
    country: Optional[str] = None
    admin1: Optional[str] = None
    latitude: float
    longitude: float
    timezone: str


class LocationCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    timezone: str = "America/Chicago"
    is_default: bool = False


class LocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    latitude: float
    longitude: float
    timezone: str
    is_default: bool
    created_at: datetime


# --- Simulation & Prediction Schemas (UC1, UC2, UC4) ---
class LivePredictionRequest(BaseModel):
    location_id: int
    hours: int = Field(default=72, ge=12, le=168)
    initial_ratio: float = Field(default=0.55, gt=0.0, le=2.0)


class WhatIfRequest(BaseModel):
    location_id: int
    preset_id: Optional[str] = Field(
        default=None,
        description="Optional preset key: baseline, scenario_a..scenario_e",
    )
    scenario_name: Optional[str] = None
    k_base: Optional[float] = Field(default=None, ge=0.0, le=5.0)
    c_w: Optional[float] = Field(default=None, ge=0.0, le=2.0)
    c_h: Optional[float] = Field(default=None, ge=0.0, le=0.1)
    alpha_source: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    beta_purifier: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    initial_ratio: float = Field(default=0.55, gt=0.0, le=2.0)
    hours: int = Field(default=72, ge=12, le=168)


class SimulationRunListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    location_id: Optional[int]
    run_type: str
    scenario_name: Optional[str]
    station_name: Optional[str]
    parameters_json: Dict[str, Any]
    summary_json: Optional[Dict[str, Any]]
    created_at: datetime


class SimulationPointResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    timestamp: datetime
    outdoor_pm25: float
    forecast_outdoor_pm25: Optional[float] = None
    rh: Optional[float] = None
    wind: Optional[float] = None
    physics_indoor_pm25: Optional[float] = None
    ai_a1_indoor_pm25: Optional[float] = None
    hybrid_a3_indoor_pm25: Optional[float] = None
    forecast_hybrid_indoor_pm25: Optional[float] = None
    baseline_indoor_pm25: Optional[float] = None
    scenario_indoor_pm25: Optional[float] = None


class SimulationRunDetail(SimulationRunListItem):
    points: List[SimulationPointResponse]