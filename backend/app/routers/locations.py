from typing import List
import requests
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..ml.external_apis import search_locations
from ..models import Location, User
from ..schemas import GeocodeResult, LocationCreate, LocationResponse

router = APIRouter(prefix="/api/locations", tags=["Locations (UC3)"])


@router.get("/search", response_model=List[GeocodeResult])
def geocode_city(
    q: str = Query(..., min_length=2, description="City name to search"),
    current_user: User = Depends(get_current_user),
):
    try:
        return search_locations(q)
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"Geocoding API error: {exc}")


@router.get("", response_model=List[LocationResponse])
def list_locations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(Location)
        .filter(Location.user_id == current_user.id)
        .order_by(Location.is_default.desc(), Location.created_at.desc())
        .all()
    )


@router.post("", response_model=LocationResponse, status_code=status.HTTP_201_CREATED)
def create_location(
    payload: LocationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.is_default:
        db.query(Location).filter(Location.user_id == current_user.id).update({"is_default": False})

    loc = Location(user_id=current_user.id, **payload.model_dump())
    db.add(loc)
    db.commit()
    db.refresh(loc)
    return loc


@router.patch("/{location_id}/default", response_model=LocationResponse)
def set_default_location(
    location_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    loc = db.query(Location).filter(Location.id == location_id, Location.user_id == current_user.id).first()
    if not loc:
        raise HTTPException(status_code=404, detail="Location not found.")

    db.query(Location).filter(Location.user_id == current_user.id).update({"is_default": False})
    loc.is_default = True
    db.commit()
    db.refresh(loc)
    return loc


@router.delete("/{location_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_location(
    location_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    loc = db.query(Location).filter(Location.id == location_id, Location.user_id == current_user.id).first()
    if not loc:
        raise HTTPException(status_code=404, detail="Location not found.")

    db.delete(loc)
    db.commit()