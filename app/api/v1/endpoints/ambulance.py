from typing import Annotated, List, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.db.session import get_db
from app.models.user import User, UserRole
from app.models.ambulance import Ambulance, AmbulanceStatus, EmergencyRequest, EmergencyRequestStatus
from app.models.staff import Driver
from app.api.v1.deps import get_current_user, require_roles
from pydantic import BaseModel

router = APIRouter(prefix="/ambulances", tags=["Ambulances"])


class AmbulanceCreate(BaseModel):
    hospital_id: int
    plate_number: str
    model: Optional[str] = None
    driver_id: Optional[int] = None


class LocationUpdate(BaseModel):
    latitude: float
    longitude: float


@router.post("", status_code=201)
async def create_ambulance(
    data: AmbulanceCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN))],
):
    amb = Ambulance(
        hospital_id=data.hospital_id,
        plate_number=data.plate_number,
        model=data.model,
        driver_id=data.driver_id,
        status=AmbulanceStatus.AVAILABLE,
    )
    db.add(amb)
    await db.commit()
    await db.refresh(amb)
    return {"id": amb.id, "plate_number": amb.plate_number, "status": amb.status.value}


@router.get("")
async def list_ambulances(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    hospital_id: Optional[int] = None,
):
    query = select(Ambulance)
    if hospital_id:
        query = query.where(Ambulance.hospital_id == hospital_id)
    result = await db.execute(query)
    return [
        {
            "id": a.id,
            "plate_number": a.plate_number,
            "status": a.status.value,
            "latitude": a.latitude,
            "longitude": a.longitude,
            "driver_id": a.driver_id,
            "hospital_id": a.hospital_id,
        }
        for a in result.scalars().all()
    ]


@router.post("/{ambulance_id}/location")
async def update_ambulance_location(
    ambulance_id: int,
    data: LocationUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Driver or system updates live location"""
    result = await db.execute(select(Ambulance).where(Ambulance.id == ambulance_id))
    amb = result.scalar_one_or_none()
    if not amb:
        raise HTTPException(404, detail="Ambulance not found")

    amb.latitude = data.latitude
    amb.longitude = data.longitude
    amb.location_updated_at = datetime.now(timezone.utc)
    await db.commit()
    return {"message": "Location updated"}


@router.get("/emergency-requests")
async def list_emergency_requests(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(
        UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.DRIVER, UserRole.OFFICER
    ))],
    status: Optional[str] = None,
):
    query = select(EmergencyRequest).order_by(EmergencyRequest.created_at.desc())
    if status:
        query = query.where(EmergencyRequest.status == status)
    result = await db.execute(query.limit(50))
    return [
        {
            "id": r.id,
            "patient_id": r.patient_id,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "phone": r.phone,
            "status": r.status.value,
            "ambulance_id": r.ambulance_id,
            "created_at": r.created_at.isoformat(),
        }
        for r in result.scalars().all()
    ]


@router.post("/emergency-requests/{request_id}/accept")
async def accept_emergency(
    request_id: int,
    ambulance_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.DRIVER, UserRole.HOSPITAL_ADMIN))],
):
    result = await db.execute(select(EmergencyRequest).where(EmergencyRequest.id == request_id))
    req = result.scalar_one_or_none()
    if not req:
        raise HTTPException(404, detail="Request not found")
    if req.status != EmergencyRequestStatus.PENDING:
        raise HTTPException(400, detail="Request already handled")

    req.ambulance_id = ambulance_id
    req.status = EmergencyRequestStatus.ACCEPTED
    req.accepted_at = datetime.now(timezone.utc)

    amb_result = await db.execute(select(Ambulance).where(Ambulance.id == ambulance_id))
    amb = amb_result.scalar_one_or_none()
    if amb:
        amb.status = AmbulanceStatus.ON_MISSION

    await db.commit()
    return {"message": "Accepted", "status": req.status.value}