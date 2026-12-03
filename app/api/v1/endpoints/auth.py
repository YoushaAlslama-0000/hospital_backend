from datetime import timedelta
from typing import Annotated, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.db.session import get_db
from app.core.config import settings
from app.core.security import (
    verify_password, get_password_hash, create_access_token, create_refresh_token, verify_token
)
from app.models.user import User, UserRole, AccountType, VerificationStatus
from app.models.common import Address, Barcode
from app.models.patient import Patient
from app.schemas.user import UserCreate, PatientRegister, UserLogin, UserOut
from app.schemas.common import TokenResponse, MessageResponse
from app.utils.id_generator import generate_hospital_id
from app.utils.barcode_gen import generate_qr_base64, generate_barcode_base64
from app.api.v1.deps import get_current_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register/patient", response_model=TokenResponse, status_code=201)
async def register_patient(
    data: PatientRegister,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Mobile: patient self-registration"""
    # Check national_id uniqueness for patient account
    if data.national_id:
        existing = await db.execute(
            select(User).where(
                User.national_id == data.national_id,
                User.account_type == AccountType.PATIENT,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(400, detail="National ID already registered as patient")

    hospital_id_code = await generate_hospital_id(db, "patient")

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
        role=UserRole.PATIENT,
        account_type=AccountType.PATIENT,
        address_id=address.id if address else None,
        verification_method=data.verification_method,
        verification_status=VerificationStatus.PENDING if data.verification_method else VerificationStatus.NOT_VERIFIED,
    )
    db.add(user)
    await db.flush()

    # Patient profile
    patient = Patient(user_id=user.id)
    db.add(patient)

    # Barcode
    barcode = Barcode(code=hospital_id_code, user_id=user.id)
    db.add(barcode)

    await db.commit()
    await db.refresh(user)

    access = create_access_token(user.id, extra_claims={"role": user.role.value, "code": user.hospital_id_code})
    refresh = create_refresh_token(user.id)

    # توليد QR + باركود تلقائياً عند التسجيل
    qr_b64 = generate_qr_base64(hospital_id_code)
    barcode_b64 = generate_barcode_base64(hospital_id_code)

    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user_id=user.id,
        hospital_id_code=user.hospital_id_code,
        role=user.role.value,
        account_type=user.account_type.value,
        barcode_code=hospital_id_code,
        qr_base64=qr_b64,
        barcode_base64=barcode_b64,
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    data: UserLogin,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Login with hospital_id_code or national_id + password.
    account_type is used when same national_id has multiple accounts.
    """
    user: Optional[User] = None

    if data.hospital_id_code:
        result = await db.execute(
            select(User).where(User.hospital_id_code == data.hospital_id_code)
        )
        user = result.scalar_one_or_none()
    elif data.national_id:
        query = select(User).where(User.national_id == data.national_id)
        if data.account_type:
            query = query.where(User.account_type == data.account_type)
        result = await db.execute(query)
        users = result.scalars().all()
        if len(users) > 1 and not data.account_type:
            raise HTTPException(
                400,
                detail="Multiple accounts found for this national ID. Please specify account_type.",
            )
        user = users[0] if users else None
    else:
        raise HTTPException(400, detail="Provide hospital_id_code or national_id")

    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, detail="Incorrect credentials")

    if not user.is_active:
        raise HTTPException(400, detail="Account is inactive")

    access = create_access_token(
        user.id,
        extra_claims={"role": user.role.value, "code": user.hospital_id_code},
    )
    refresh = create_refresh_token(user.id)

    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user_id=user.id,
        hospital_id_code=user.hospital_id_code,
        role=user.role.value,
        account_type=user.account_type.value,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    refresh_token: str,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    payload = verify_token(refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(401, detail="Invalid refresh token")

    user_id = payload.get("sub")
    result = await db.execute(select(User).where(User.id == int(user_id)))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(401, detail="User not found")

    access = create_access_token(
        user.id,
        extra_claims={"role": user.role.value, "code": user.hospital_id_code},
    )
    new_refresh = create_refresh_token(user.id)

    return TokenResponse(
        access_token=access,
        refresh_token=new_refresh,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user_id=user.id,
        hospital_id_code=user.hospital_id_code,
        role=user.role.value,
        account_type=user.account_type.value,
    )


@router.get("/me", response_model=UserOut)
async def get_me(current_user: Annotated[User, Depends(get_current_user)]):
    return current_user


@router.get("/barcode/{hospital_id_code}")
async def get_barcode(
    hospital_id_code: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Return QR + barcode base64 for a user (own or admin)"""
    if current_user.hospital_id_code != hospital_id_code and not current_user.is_superuser:
        if current_user.role not in (UserRole.HOSPITAL_ADMIN, UserRole.SUPER_ADMIN):
            raise HTTPException(403, detail="Not allowed")

    result = await db.execute(select(User).where(User.hospital_id_code == hospital_id_code))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(404, detail="User not found")

    qr_b64 = generate_qr_base64(hospital_id_code)
    barcode_b64 = generate_barcode_base64(hospital_id_code)
    return {
        "hospital_id_code": hospital_id_code,
        "qr_base64": qr_b64,
        "barcode_base64": barcode_b64,
        "prefix": hospital_id_code[0] if hospital_id_code else None,
        "full_name": user.full_name,
        "role": user.role.value,
    }