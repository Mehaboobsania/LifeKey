"""Location tracking: which hospital / clinic / lab care + checkups happened."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routers.patients import patient_for_user
from app.core.db import get_db
from app.core.rbac import Principal, require_patient_access
from app.models import LaboratoryResult, Location, MedicalEvent

router = APIRouter(tags=["locations"])


class LocationCreate(BaseModel):
    name: str
    type: str = "hospital"
    address: str = ""
    city: str = ""
    country: str = ""
    phone: str = ""
    geo_lat: float | None = None
    geo_lon: float | None = None


def _loc(l: Location) -> dict:
    return {"id": l.id, "name": l.name, "type": l.type, "address": l.address, "city": l.city, "country": l.country,
            "phone": l.phone, "geo_lat": l.geo_lat, "geo_lon": l.geo_lon, "created_at": l.created_at.isoformat()}


@router.get("/locations")
def list_locations(patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    # locations are patient-curated; visible to anyone with timeline access
    if patient_id:
        require_patient_access(db, principal, patient_id, scope="timeline")
    return [_loc(l) for l in db.query(Location).order_by(Location.name).all()]


@router.post("/locations", status_code=201)
def create_location(payload: LocationCreate, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    patient_for_user(db, principal.user)  # any patient can add locations to their world
    loc = Location(**payload.model_dump())
    db.add(loc); db.commit(); db.refresh(loc)
    return _loc(loc)


@router.get("/memory/by-location/{location_id}")
def by_location(location_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Show which consultations/checkups happened at a given hospital/clinic/lab."""
    patient_id = patient_for_user(db, principal.user).id
    events = db.query(MedicalEvent).filter(MedicalEvent.patient_id == patient_id, MedicalEvent.location_id == location_id).order_by(MedicalEvent.event_date.asc().nullslast()).all()
    labs = db.query(LaboratoryResult).filter(LaboratoryResult.patient_id == patient_id, LaboratoryResult.location_id == location_id).all()
    loc = db.get(Location, location_id)
    return {"location": _loc(loc) if loc else None,
            "events": [{"type": e.event_type, "title": e.title, "date": e.event_date.isoformat() if e.event_date else None, "verification_status": e.verification_status} for e in events],
            "lab_results": [{"test": r.test_name, "value": r.value, "unit": r.unit, "date": r.result_date.isoformat() if r.result_date else None} for r in labs]}


@router.get("/memory/by-hospital")
def by_hospital(name: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Match on documented hospital string + structured location name."""
    patient_id = patient_for_user(db, principal.user).id
    events = db.query(MedicalEvent).filter(MedicalEvent.patient_id == patient_id).all()
    match = [e for e in events if name.lower() in (e.hospital or "").lower()]
    return {"hospital": name, "events": [{"type": e.event_type, "title": e.title, "date": e.event_date.isoformat() if e.event_date else None, "hospital": e.hospital} for e in match]}
