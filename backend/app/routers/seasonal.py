from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..auth import get_current_user  # same as in simulations.py
from ..config import settings
from ..database import get_db
from ..ml.seasonal import run_seasonal_impact_analysis
from ..models import Location, User

router = APIRouter(prefix="/api/predictions", tags=["Seasonal Analysis (Researcher)"])


class SeasonalAnalysisRequest(BaseModel):
    location_id: int
    start_date: date
    end_date: date
    initial_ratio: float = Field(default=0.55, ge=0.1, le=1.5)


@router.post("/seasonal")
def seasonal_impact_analysis(
    payload: SeasonalAnalysisRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Csak Researcher szerepkör használhatja
    if getattr(current_user, "role", None) != "researcher":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only researchers can run seasonal / historical date-range impact analysis.",
        )

    if payload.start_date > payload.end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A kezdő dátum nem lehet későbbi a záró dátumnál.",
        )

    if (payload.end_date - payload.start_date).days > 92:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Egyszerre legfeljebb 92 napos (egy teljes évszaknyi) időszak kérdezhető le.",
        )

    if payload.end_date > datetime.utcnow().date():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A záró dátum nem lehet a mai napnál későbbi.",
        )

    # Csak OLVASÁS a DB-ből (a helyszín koordinátáihoz) – semmilyen mentés nem történik!
    location = (
        db.query(Location)
        .filter(Location.id == payload.location_id, Location.user_id == current_user.id)
        .first()
    )
    if not location:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Location not found.")

    try:
        result = run_seasonal_impact_analysis(
            lat=location.latitude,
            lon=location.longitude,
            timezone_str=location.timezone,
            start_date=payload.start_date,
            end_date=payload.end_date,
            initial_ratio=payload.initial_ratio,
            api_key=getattr(settings, "OPENAQ_API_KEY", None),
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"External API error during seasonal analysis: {exc}",
        ) from exc

    return {
        "location": {
            "id": location.id,
            "name": location.name,
            "timezone": location.timezone,
        },
        "is_validated": False,
        "persisted": False,
        **result,
    }