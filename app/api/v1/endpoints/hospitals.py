from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.db.session import get_db
from app.models.user import User, UserRole
from app.models.hospital import Hospital
from app.models.common import Address
from app.models.department import Department, Clinic, Floor, Room, Bed, RoomType
from app.schemas.hospital import (
    HospitalCreate, HospitalUpdate, HospitalOut,
    DepartmentCreate, DepartmentOut, ClinicCreate, ClinicOut,
    FloorCreate, FloorOut, RoomCreate, RoomOut, BedCreate, BedOut,
)
from app.schemas.common import MessageResponse
from app.api.v1.deps import get_current_user, require_roles

router = APIRouter(prefix="/hospitals", tags=["Hospitals (Dashboard)"])


@router.post("", response_model=HospitalOut, status_code=201)
async def create_hospital(
    data: HospitalCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.SUPER_ADMIN))],
):
    """Super Admin creates a new hospital"""
    existing = await db.execute(select(Hospital).where(Hospital.code == data.code))
    if existing.scalar_one_or_none():
        raise HTTPException(400, detail="Hospital code already exists")

    address = None
    if data.address:
        address = Address(**data.address.model_dump())
        db.add(address)
        await db.flush()

    hospital = Hospital(
        name_ar=data.name_ar,
        name_en=data.name_en,
        code=data.code,
        phone=data.phone,
        email=data.email,
        website=data.website,
        description_ar=data.description_ar,
        description_en=data.description_en,
        address_id=address.id if address else None,
        created_by_id=current_user.id,
    )
    db.add(hospital)
    await db.commit()
    await db.refresh(hospital)
    return hospital


@router.get("", response_model=List[HospitalOut])
async def list_hospitals(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    skip: int = 0,
    limit: int = 50,
):
    result = await db.execute(select(Hospital).offset(skip).limit(limit))
    return result.scalars().all()


@router.get("/{hospital_id}", response_model=HospitalOut)
async def get_hospital(
    hospital_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(select(Hospital).where(Hospital.id == hospital_id))
    hospital = result.scalar_one_or_none()
    if not hospital:
        raise HTTPException(404, detail="Hospital not found")
    return hospital


# ---------- Departments ----------
@router.post("/{hospital_id}/departments", response_model=DepartmentOut, status_code=201)
async def create_department(
    hospital_id: int,
    data: DepartmentCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN))],
):
    dept = Department(hospital_id=hospital_id, **data.model_dump())
    db.add(dept)
    await db.commit()
    await db.refresh(dept)
    return dept


@router.get("/{hospital_id}/departments", response_model=List[DepartmentOut])
async def list_departments(
    hospital_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(
        select(Department).where(Department.hospital_id == hospital_id)
    )
    return result.scalars().all()


# ---------- Clinics ----------
@router.post("/{hospital_id}/clinics", response_model=ClinicOut, status_code=201)
async def create_clinic(
    hospital_id: int,
    data: ClinicCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN))],
):
    clinic = Clinic(hospital_id=hospital_id, **data.model_dump())
    db.add(clinic)
    await db.commit()
    await db.refresh(clinic)
    return clinic


@router.get("/{hospital_id}/clinics", response_model=List[ClinicOut])
async def list_clinics(
    hospital_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(select(Clinic).where(Clinic.hospital_id == hospital_id))
    return result.scalars().all()


# ---------- Floors ----------
@router.post("/{hospital_id}/floors", response_model=FloorOut, status_code=201)
async def create_floor(
    hospital_id: int,
    data: FloorCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN))],
):
    floor = Floor(hospital_id=hospital_id, **data.model_dump())
    db.add(floor)
    await db.commit()
    await db.refresh(floor)
    return floor


@router.get("/{hospital_id}/floors", response_model=List[FloorOut])
async def list_floors(
    hospital_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(
        select(Floor).where(Floor.hospital_id == hospital_id).order_by(Floor.number)
    )
    return result.scalars().all()


# ---------- Rooms ----------
@router.post("/floors/{floor_id}/rooms", response_model=RoomOut, status_code=201)
async def create_room(
    floor_id: int,
    data: RoomCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN))],
):
    try:
        room_type = RoomType(data.room_type)
    except ValueError:
        room_type = RoomType.OTHER

    room = Room(
        floor_id=floor_id,
        room_number=data.room_number,
        name_ar=data.name_ar,
        name_en=data.name_en,
        room_type=room_type,
        capacity=data.capacity,
    )
    db.add(room)
    await db.commit()
    await db.refresh(room)
    return room


@router.get("/floors/{floor_id}/rooms", response_model=List[RoomOut])
async def list_rooms(
    floor_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(select(Room).where(Room.floor_id == floor_id))
    return result.scalars().all()


# ---------- Beds ----------
@router.post("/rooms/{room_id}/beds", response_model=BedOut, status_code=201)
async def create_bed(
    room_id: int,
    data: BedCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN))],
):
    bed = Bed(room_id=room_id, bed_number=data.bed_number)
    db.add(bed)
    await db.commit()
    await db.refresh(bed)
    return bed


@router.get("/rooms/{room_id}/beds", response_model=List[BedOut])
async def list_beds(
    room_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(select(Bed).where(Bed.room_id == room_id))
    return result.scalars().all()