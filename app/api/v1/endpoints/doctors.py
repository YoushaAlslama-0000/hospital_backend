from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from app.db.session import get_db
from app.models.user import User, UserRole
from app.models.staff import Doctor, DoctorSpecialty
from app.models.department import Clinic
from app.api.v1.deps import get_current_user, require_roles
from pydantic import BaseModel, ConfigDict
from typing import Optional as Opt

router = APIRouter(prefix="/doctors", tags=["Doctors"])


class SpecialtyCreate(BaseModel):
    name_ar: str
    name_en: Optional[str] = None
    description: Optional[str] = None


class SpecialtyOut(BaseModel):
    id: int
    name_ar: str
    name_en: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class DoctorOut(BaseModel):
    id: int
    user_id: int
    hospital_id_code: str
    full_name: str
    specialty_id: Optional[int] = None
    specialty_name: Optional[str] = None
    clinic_id: Optional[int] = None
    clinic_name: Optional[str] = None
    is_assistant: bool
    is_available: bool
    phone: str
    years_of_experience: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


@router.post("/specialties", response_model=SpecialtyOut, status_code=201)
async def create_specialty(
    data: SpecialtyCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(
        UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN
    ))],
):
    spec = DoctorSpecialty(**data.model_dump())
    db.add(spec)
    await db.commit()
    await db.refresh(spec)
    return spec


@router.get("/specialties", response_model=List[SpecialtyOut])
async def list_specialties(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(select(DoctorSpecialty))
    return result.scalars().all()


@router.get("", response_model=List[DoctorOut])
async def list_doctors(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    hospital_id: Optional[int] = None,
    clinic_id: Optional[int] = None,
    specialty_id: Optional[int] = None,
    available_only: bool = False,
    search: Optional[str] = None,
):
    query = (
        select(Doctor, User, DoctorSpecialty, Clinic)
        .join(User, Doctor.user_id == User.id)
        .outerjoin(DoctorSpecialty, Doctor.specialty_id == DoctorSpecialty.id)
        .outerjoin(Clinic, Doctor.clinic_id == Clinic.id)
    )
    if hospital_id:
        query = query.where(User.hospital_id == hospital_id)
    if clinic_id:
        query = query.where(Doctor.clinic_id == clinic_id)
    if specialty_id:
        query = query.where(Doctor.specialty_id == specialty_id)
    if available_only:
        query = query.where(Doctor.is_available == True)
    if search:
        like = f"%{search}%"
        query = query.where(
            or_(
                User.first_name.ilike(like),
                User.last_name.ilike(like),
                User.hospital_id_code.ilike(like),
            )
        )

    result = await db.execute(query)
    items = []
    for doc, user, spec, clinic in result.all():
        items.append(DoctorOut(
            id=doc.id,
            user_id=user.id,
            hospital_id_code=user.hospital_id_code,
            full_name=user.full_name,
            specialty_id=doc.specialty_id,
            specialty_name=spec.name_ar if spec else None,
            clinic_id=doc.clinic_id,
            clinic_name=clinic.name_ar if clinic else None,
            is_assistant=doc.is_assistant,
            is_available=doc.is_available,
            phone=user.phone,
            years_of_experience=doc.years_of_experience,
        ))
    return items


@router.get("/{doctor_id}", response_model=DoctorOut)
async def get_doctor(
    doctor_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(
        select(Doctor, User, DoctorSpecialty, Clinic)
        .join(User, Doctor.user_id == User.id)
        .outerjoin(DoctorSpecialty, Doctor.specialty_id == DoctorSpecialty.id)
        .outerjoin(Clinic, Doctor.clinic_id == Clinic.id)
        .where(Doctor.id == doctor_id)
    )
    row = result.one_or_none()
    if not row:
        raise HTTPException(404, detail="Doctor not found")
    doc, user, spec, clinic = row
    return DoctorOut(
        id=doc.id,
        user_id=user.id,
        hospital_id_code=user.hospital_id_code,
        full_name=user.full_name,
        specialty_id=doc.specialty_id,
        specialty_name=spec.name_ar if spec else None,
        clinic_id=doc.clinic_id,
        clinic_name=clinic.name_ar if clinic else None,
        is_assistant=doc.is_assistant,
        is_available=doc.is_available,
        phone=user.phone,
        years_of_experience=doc.years_of_experience,
    )


@router.patch("/{doctor_id}/availability")
async def set_availability(
    doctor_id: int,
    is_available: bool,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(select(Doctor).where(Doctor.id == doctor_id))
    doctor = result.scalar_one_or_none()
    if not doctor:
        raise HTTPException(404, detail="Doctor not found")

    # Own profile or admin
    if doctor.user_id != current_user.id and current_user.role not in (
        UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN
    ):
        raise HTTPException(403, detail="Not allowed")

    doctor.is_available = is_available
    await db.commit()
    return {"id": doctor.id, "is_available": doctor.is_available}