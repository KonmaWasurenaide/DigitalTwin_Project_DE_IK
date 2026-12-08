from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import relationship

from .database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="resident")  # "resident" or "researcher"
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    locations = relationship("Location", back_populates="user", cascade="all, delete-orphan")
    simulation_runs = relationship("SimulationRun", back_populates="user", cascade="all, delete-orphan")


class Location(Base):
    __tablename__ = "locations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(150), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    timezone = Column(String(64), nullable=False, default="America/Chicago")
    is_default = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="locations")
    simulation_runs = relationship("SimulationRun", back_populates="location")


class SimulationRun(Base):
    __tablename__ = "simulation_runs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    location_id = Column(Integer, ForeignKey("locations.id", ondelete="SET NULL"), nullable=True)
    run_type = Column(String(32), nullable=False)  # "live_prediction" or "what_if"
    scenario_name = Column(String(120), nullable=True)
    station_name = Column(String(150), nullable=True)
    parameters_json = Column(JSON, nullable=False)
    summary_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="simulation_runs")
    location = relationship("Location", back_populates="simulation_runs")
    points = relationship("SimulationPoint", back_populates="run", cascade="all, delete-orphan")


class SimulationPoint(Base):
    __tablename__ = "simulation_points"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, ForeignKey("simulation_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False)
    outdoor_pm25 = Column(Float, nullable=False)
    forecast_outdoor_pm25 = Column(Float, nullable=True)
    rh = Column(Float, nullable=True)
    wind = Column(Float, nullable=True)
    physics_indoor_pm25 = Column(Float, nullable=True)
    ai_a1_indoor_pm25 = Column(Float, nullable=True)
    hybrid_a3_indoor_pm25 = Column(Float, nullable=True)
    forecast_hybrid_indoor_pm25 = Column(Float, nullable=True)
    baseline_indoor_pm25 = Column(Float, nullable=True)
    scenario_indoor_pm25 = Column(Float, nullable=True)

    run = relationship("SimulationRun", back_populates="points")