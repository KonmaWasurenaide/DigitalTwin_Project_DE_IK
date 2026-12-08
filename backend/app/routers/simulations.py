import csv
import io
from datetime import datetime
from typing import List
import requests
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_researcher
from ..config import settings
from ..database import get_db
from ..ml.external_apis import fetch_and_harmonize_live_data
from ..ml.physics import DEFAULT_CALIBRATED_PARAMS, WHAT_IF_SCENARIOS
from ..ml.predictor import predictor
from ..models import Location, SimulationPoint, SimulationRun, User
from ..schemas import (
    LivePredictionRequest,
    SimulationRunDetail,
    SimulationRunListItem,
    WhatIfRequest,
)

router = APIRouter(prefix="/api", tags=["Predictions, What-If & Export (UC1, UC2, UC4)"])


def _get_user_location(db: Session, user_id: int, location_id: int) -> Location:
    loc = db.query(Location).filter(Location.id == location_id, Location.user_id == user_id).first()
    if not loc:
        raise HTTPException(status_code=404, detail="Selected location not found.")
    return loc


def _fetch_live_or_http_error(loc: Location, hours: int):
    try:
        return fetch_and_harmonize_live_data(
            lat=loc.latitude,
            lon=loc.longitude,
            timezone_str=loc.timezone,
            hours=hours,
            api_key=settings.OPENAQ_API_KEY,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"External API request failed: {exc}")


@router.get("/simulations/presets")
def get_what_if_presets(current_user: User = Depends(get_current_user)):
    """Return predefined What-If scenario configurations (Baseline + Scenarios A–E)."""
    return WHAT_IF_SCENARIOS


@router.post("/predictions/live")
def run_live_prediction(
    payload: LivePredictionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """UC1: Fetch live OpenAQ + Open-Meteo data, run Physics/A1/A2/A3 models, and persist run."""
    loc = _get_user_location(db, current_user.id, payload.location_id)
    df_current, meta = _fetch_live_or_http_error(loc, payload.hours)

    result = predictor.predict_live(df_current, initial_ratio=payload.initial_ratio)

    run = SimulationRun(
        user_id=current_user.id,
        location_id=loc.id,
        run_type="live_prediction",
        scenario_name="Live Indoor PM2.5 Prediction",
        station_name=meta["station_name"],
        parameters_json=result["assumptions"],
        summary_json={"latest": result["latest"], "record_count": meta["record_count"]},
    )
    db.add(run)
    db.flush()

    points = [
        SimulationPoint(
            run_id=run.id,
            timestamp=datetime.fromisoformat(p["timestamp"]),
            outdoor_pm25=p["outdoor_pm25"],
            forecast_outdoor_pm25=p["forecast_outdoor_pm25"],
            rh=p["rh"],
            wind=p["wind"],
            physics_indoor_pm25=p["physics_indoor_pm25"],
            ai_a1_indoor_pm25=p["ai_a1_indoor_pm25"],
            hybrid_a3_indoor_pm25=p["hybrid_a3_indoor_pm25"],
            forecast_hybrid_indoor_pm25=p["forecast_hybrid_indoor_pm25"],
        )
        for p in result["series"]
    ]
    db.add_all(points)
    db.commit()

    return {
        "run_id": run.id,
        "location": {"id": loc.id, "name": loc.name, "timezone": loc.timezone},
        "station": meta,
        **result,
    }


@router.post("/simulations/what-if")
def run_what_if_simulation(
    payload: WhatIfRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """UC2: Run What-If scenario (preset A–E or custom physical parameters) and persist run."""
    loc = _get_user_location(db, current_user.id, payload.location_id)
    df_current, meta = _fetch_live_or_http_error(loc, payload.hours)

    # Start from calibrated defaults or selected preset
    params = dict(DEFAULT_CALIBRATED_PARAMS)
    scenario_label = payload.scenario_name or "Custom What-If Scenario"

    if payload.preset_id:
        preset = WHAT_IF_SCENARIOS.get(payload.preset_id)
        if not preset:
            raise HTTPException(status_code=400, detail=f"Unknown preset_id: '{payload.preset_id}'.")
        scenario_label = payload.scenario_name or str(preset["name"])
        for key in ("k_base", "c_w", "c_h", "alpha_source", "beta_purifier"):
            params[key] = float(preset[key])

    # Apply any explicit user overrides
    for key in ("k_base", "c_w", "c_h", "alpha_source", "beta_purifier"):
        val = getattr(payload, key)
        if val is not None:
            params[key] = float(val)

    result = predictor.run_what_if(
        df_current,
        k_base=params["k_base"],
        c_w=params["c_w"],
        c_h=params["c_h"],
        alpha_source=params["alpha_source"],
        beta_purifier=params["beta_purifier"],
        initial_ratio=payload.initial_ratio,
    )

    run = SimulationRun(
        user_id=current_user.id,
        location_id=loc.id,
        run_type="what_if",
        scenario_name=scenario_label,
        station_name=meta["station_name"],
        parameters_json=result["parameters"],
        summary_json=result["summary"],
    )
    db.add(run)
    db.flush()

    points = [
        SimulationPoint(
            run_id=run.id,
            timestamp=datetime.fromisoformat(p["timestamp"]),
            outdoor_pm25=p["outdoor_pm25"],
            baseline_indoor_pm25=p["baseline_indoor_pm25"],
            scenario_indoor_pm25=p["scenario_indoor_pm25"],
        )
        for p in result["series"]
    ]
    db.add_all(points)
    db.commit()

    return {
        "run_id": run.id,
        "scenario_name": scenario_label,
        "location": {"id": loc.id, "name": loc.name, "timezone": loc.timezone},
        "station": meta,
        **result,
    }


@router.get("/simulations", response_model=List[SimulationRunListItem])
def list_simulation_runs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List saved simulation runs for the logged-in user."""
    return (
        db.query(SimulationRun)
        .filter(SimulationRun.user_id == current_user.id)
        .order_by(SimulationRun.created_at.desc())
        .all()
    )


@router.get("/simulations/{run_id}", response_model=SimulationRunDetail)
def get_simulation_run(
    run_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run = (
        db.query(SimulationRun)
        .filter(SimulationRun.id == run_id, SimulationRun.user_id == current_user.id)
        .first()
    )
    if not run:
        raise HTTPException(status_code=404, detail="Simulation run not found.")
    return run


@router.get("/simulations/{run_id}/export")
def export_simulation_csv(
    run_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """UC4: Export a saved simulation run's time series as a downloadable CSV file."""
    run = (
        db.query(SimulationRun)
        .filter(SimulationRun.id == run_id, SimulationRun.user_id == current_user.id)
        .first()
    )
    if not run:
        raise HTTPException(status_code=404, detail="Simulation run not found.")

    points = (
        db.query(SimulationPoint)
        .filter(SimulationPoint.run_id == run.id)
        .order_by(SimulationPoint.timestamp.asc())
        .all()
    )

    output = io.StringIO()
    writer = csv.writer(output)

    if run.run_type == "live_prediction":
        writer.writerow([
            "timestamp",
            "outdoor_pm25",
            "forecast_outdoor_pm25",
            "rh",
            "wind",
            "physics_indoor_pm25",
            "ai_a1_indoor_pm25",
            "hybrid_a3_indoor_pm25",
            "forecast_hybrid_indoor_pm25",
        ])
        for p in points:
            writer.writerow([
                p.timestamp.isoformat(),
                p.outdoor_pm25,
                p.forecast_outdoor_pm25,
                p.rh,
                p.wind,
                p.physics_indoor_pm25,
                p.ai_a1_indoor_pm25,
                p.hybrid_a3_indoor_pm25,
                p.forecast_hybrid_indoor_pm25,
            ])
    else:
        writer.writerow([
            "timestamp",
            "outdoor_pm25",
            "baseline_indoor_pm25",
            "scenario_indoor_pm25",
        ])
        for p in points:
            writer.writerow([
                p.timestamp.isoformat(),
                p.outdoor_pm25,
                p.baseline_indoor_pm25,
                p.scenario_indoor_pm25,
            ])

    output.seek(0)
    filename = f"simulation_run_{run.id}_{run.run_type}.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/analytics/metrics", tags=["Researcher Analytics"])
def get_historical_model_metrics(current_user: User = Depends(require_researcher)):
    """Researcher-only endpoint: returns June 2024 held-out RMSE, MAE, R² and feature importances."""
    return predictor.metrics