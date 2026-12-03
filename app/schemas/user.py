from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field, EmailStr, field_validator
from app.models.user import UserRole, AccountType, VerificationStatus
from app.schemas.common import AddressCreate, AddressOut


class UserBase(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=100)
    father_name: Optional[str] = None
    mother_name: Optional[str] = None
    last_name: str = Field(..., min_length=1, max_length=100)
    phone: str = Field(..., min_length=8, max_length=20)
    phone_relative: Optional[str] = None
    email: Optional[EmailStr] = None
    birth_date: Optional[date] = None
    gender: Optional[str] = None
    national_id: Optional[str] = Field(None, min_length=8, max_length=20)


class UserCreate(UserBase):
    password: str = Field(..., min_length=6)
    role: UserRole
    account_type: AccountType
    hospital_id: Optional[int] = None
    address: Optional[AddressCreate] = None
    verification_method: Optional[str] = None  # identity | face


class PatientRegister(UserBase):
    """Mobile patient self-registration"""
    password: str = Field(..., min_length=6)
    address: Optional[AddressCreate] = None
    verification_method: Optional[str] = None


class StaffCreate(UserBase):
    """Dashboard: create doctor / officer / etc by admin"""
    password: str = Field(..., min_length=6)
    role: UserRole
    hospital_id: int
    specialty_id: Optional[int] = None
    clinic_id: Optional[int] = None
    is_assistant: bool = False
    address: Optional[AddressCreate] = None


class UserLogin(BaseModel):
    hospital_id_code: Optional[str] = None
    national_id: Optional[str] = None
    password: str
    account_type: Optional[AccountType] = None  # to switch accounts


class UserUpdate(BaseModel):
    first_name: Optional[str] = None
    father_name: Optional[str] = None
    mother_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    phone_relative: Optional[str] = None
    email: Optional[EmailStr] = None
    birth_date: Optional[date] = None
    gender: Optional[str] = None
    national_id: Optional[str] = None
    address: Optional[AddressCreate] = None


class LiveLocationUpdate(BaseModel):
    latitude: float
    longitude: float


class UserOut(BaseModel):
    id: int
    hospital_id_code: str
    national_id: Optional[str] = None
    first_name: str
    father_name: Optional[str] = None
    mother_name: Optional[str] = None
    last_name: str
    full_name: str
    phone: str
    phone_relative: Optional[str] = None
    email: Optional[str] = None
    birth_date: Optional[date] = None
    gender: Optional[str] = None
    role: UserRole
    account_type: AccountType
    is_active: bool
    verification_status: VerificationStatus
    hospital_id: Optional[int] = None
    address: Optional[AddressOut] = None
    live_latitude: Optional[float] = None
    live_longitude: Optional[float] = None
    profile_image: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserBrief(BaseModel):
    id: int
    hospital_id_code: str
    full_name: str
    role: UserRole
    phone: str

    model_config = ConfigDict(from_attributes=True)