from typing import Annotated, List, Optional, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from pydantic import BaseModel, ConfigDict
from app.db.session import get_db
from app.models.user import User, UserRole, AccountType, VerificationStatus
from app.models.common import Address, Barcode
from app.models.staff import Doctor
from app.models.patient import Patient
from app.core.security import get_password_hash
from app.schemas.user import UserCreate, StaffCreate, UserOut, UserUpdate, UserBrief, LiveLocationUpdate
from app.schemas.common import MessageResponse
from app.utils.id_generator import generate_hospital_id
from app.utils.barcode_gen import generate_qr_base64, generate_barcode_base64
from app.api.v1.deps import get_current_user, require_roles

router = APIRouter(prefix="/users", tags=["Users"])


class StaffCreateResponse(BaseModel):
    """رد إنشاء مستخدم من الداشبورد مع الباركود"""
    user: UserOut
    hospital_id_code: str
    barcode_code: str
    qr_base64: str          # صورة QR جاهزة للعرض/الطباعة
    barcode_base64: str     # صورة باركود Code128 جاهزة للطباعة
    prefix: str             # a / d / s / o / w / p / r
    role: str

    model_config = ConfigDict(from_attributes=True)


@router.post("/staff", response_model=StaffCreateResponse, status_code=201)
async def create_staff(
    data: StaffCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN))],
):
    """
    Hospital Admin / Super Admin ينشئ مستخدم جديد (طبيب، موظف، حارس، سائق، مريض...).
    يتم توليد hospital_id_code باللاحقة المناسبة + باركود/QR تلقائياً.
    """
    account_type_map = {
        UserRole.DOCTOR: AccountType.DOCTOR,
        UserRole.ASSISTANT_DOCTOR: AccountType.DOCTOR,
        UserRole.HOSPITAL_ADMIN: AccountType.ADMIN,
        UserRole.OFFICER: AccountType.OFFICER,
        UserRole.WARD: AccountType.WARD,
        UserRole.PHARMACIST: AccountType.PHARMACIST,
        UserRole.DRIVER: AccountType.DRIVER,
        UserRole.PATIENT: AccountType.PATIENT,
        UserRole.SUPER_ADMIN: AccountType.ADMIN,
        UserRole.STAFF: AccountType.OFFICER,
    }
    account_type = account_type_map.get(data.role, AccountType.OFFICER)

    if data.national_id:
        existing = await db.execute(
            select(User).where(
                User.national_id == data.national_id,
                User.account_type == account_type,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(400, detail="National ID already used for this account type")

    role_key = data.role.value
    hospital_id_code = await generate_hospital_id(db, role_key)
    prefix = hospital_id_code[0] if hospital_id_code else "?"

    address = None
    if data.address:
        address = Address(**data.address.model_dump())
        db.add(address)
        await db.flush()

    user = User(
        hospital_id_code=hospital_id_code,
        national_id=data.national_id,
        email=data.email,
        phone=data.phone,
        phone_relative=data.phone_relative,
        password_hash=get_password_hash(data.password),
        first_name=data.first_name,
        father_name=data.father_name,
        mother_name=data.mother_name,
        last_name=data.last_name,
        birth_date=data.birth_date,
        gender=data.gender,
        role=data.role,
        account_type=account_type,
        hospital_id=data.hospital_id,
        address_id=address.id if address else None,
    )
    db.add(user)
    await db.flush()

    if data.role in (UserRole.DOCTOR, UserRole.ASSISTANT_DOCTOR):
        doctor = Doctor(
            user_id=user.id,
            specialty_id=data.specialty_id,
            clinic_id=data.clinic_id,
            is_assistant=data.is_assistant or data.role == UserRole.ASSISTANT_DOCTOR,
        )
        db.add(doctor)

    if data.role == UserRole.PATIENT:
        db.add(Patient(user_id=user.id))

    # --- توليد الباركود تلقائياً ---
    barcode = Barcode(code=hospital_id_code, user_id=user.id)
    db.add(barcode)

    await db.commit()
    await db.refresh(user)

    # توليد صور QR + Code128 فوراً لإرجاعها للداشبورد
    qr_b64 = generate_qr_base64(hospital_id_code)
    barcode_b64 = generate_barcode_base64(hospital_id_code)

    return StaffCreateResponse(
        user=user,
        hospital_id_code=hospital_id_code,
        barcode_code=hospital_id_code,
        qr_base64=qr_b64,
        barcode_base64=barcode_b64,
        prefix=prefix,
        role=user.role.value,
    )


@router.get("/{user_id}/barcode")
async def get_user_barcode(
    user_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """جلب باركود/QR لأي مستخدم (للداشبورد أو الطباعة لاحقاً)"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(404, detail="User not found")

    # صلاحية: نفسه أو أدمن
    if (
        current_user.id != user.id
        and current_user.role not in (UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.OFFICER)
        and not current_user.is_superuser
    ):
        raise HTTPException(403, detail="Not allowed")

    qr_b64 = generate_qr_base64(user.hospital_id_code)
    barcode_b64 = generate_barcode_base64(user.hospital_id_code)

    return {
        "user_id": user.id,
        "hospital_id_code": user.hospital_id_code,
        "barcode_code": user.hospital_id_code,
        "qr_base64": qr_b64,
        "barcode_base64": barcode_b64,
        "prefix": user.hospital_id_code[0] if user.hospital_id_code else None,
        "role": user.role.value,
        "full_name": user.full_name,
    }


@router.get("", response_model=List[UserBrief])
async def list_users(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN))],
    hospital_id: Optional[int] = None,
    role: Optional[UserRole] = None,
    search: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
):
    query = select(User)
    if hospital_id:
        query = query.where(User.hospital_id == hospital_id)
    if role:
        query = query.where(User.role == role)
    if search:
        like = f"%{search}%"
        query = query.where(
            or_(
                User.first_name.ilike(like),
                User.last_name.ilike(like),
                User.hospital_id_code.ilike(like),
                User.phone.ilike(like),
                User.national_id.ilike(like),
            )
        )
    result = await db.execute(query.offset(skip).limit(limit))
    return result.scalars().all()


@router.get("/{user_id}", response_model=UserOut)
async def get_user(
    user_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(404, detail="User not found")
    return user


@router.patch("/me", response_model=UserOut)
async def update_me(
    data: UserUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    update_data = data.model_dump(exclude_unset=True, exclude={"address"})
    for k, v in update_data.items():
        setattr(current_user, k, v)

    if data.address:
        if current_user.address_id:
            # update existing
            result = await db.execute(
                select(Address).where(Address.id == current_user.address_id)
            )
            addr = result.scalar_one_or_none()
            if addr:
                for k, v in data.address.model_dump(exclude_unset=True).items():
                    setattr(addr, k, v)
        else:
            addr = Address(**data.address.model_dump())
            db.add(addr)
            await db.flush()
            current_user.address_id = addr.id

    await db.commit()
    await db.refresh(current_user)
    return current_user


@router.post("/me/live-location", response_model=MessageResponse)
async def update_live_location(
    data: LiveLocationUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    from datetime import datetime, timezone
    current_user.live_latitude = data.latitude
    current_user.live_longitude = data.longitude
    current_user.live_location_updated_at = datetime.now(timezone.utc)
    await db.commit()
    return MessageResponse(message="Location updated", message_ar="تم تحديث الموقع")