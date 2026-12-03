from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field
from app.schemas.common import AddressCreate, AddressOut


class HospitalCreate(BaseModel):
    name_ar: str = Field(..., min_length=2)
    name_en: Optional[str] = None
    code: str = Field(..., min_length=2, max_length=50)
    phone: Optional[str] = None
    email: Optional[str] = None
    website: Optional[str] = None
    description_ar: Optional[str] = None
    description_en: Optional[str] = None
    address: Optional[AddressCreate] = None


class HospitalUpdate(BaseModel):
    name_ar: Optional[str] = None
    name_en: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    website: Optional[str] = None
    description_ar: Optional[str] = None
    description_en: Optional[str] = None
    is_active: Optional[bool] = None
    address: Optional[AddressCreate] = None


class HospitalOut(BaseModel):
    id: int
    name_ar: str
    name_en: Optional[str] = None
    code: str
    phone: Optional[str] = None
    email: Optional[str] = None
    is_active: bool
    address: Optional[AddressOut] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DepartmentCreate(BaseModel):
    name_ar: str
    name_en: Optional[str] = None
    code: Optional[str] = None
    description_ar: Optional[str] = None
    description_en: Optional[str] = None
    expected_duration_minutes: Optional[int] = None
    floor_id: Optional[int] = None


class DepartmentOut(BaseModel):
    id: int
    hospital_id: int
    name_ar: str
    name_en: Optional[str] = None
    expected_duration_minutes: Optional[int] = None
    is_active: bool
    floor_id: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class ClinicCreate(BaseModel):
    name_ar: str
    name_en: Optional[str] = None
    specialty: Optional[str] = None
    expected_duration_minutes: Optional[int] = None
    floor_id: Optional[int] = None


class ClinicOut(BaseModel):
    id: int
    hospital_id: int
    name_ar: str
    name_en: Optional[str] = None
    specialty: Optional[str] = None
    expected_duration_minutes: Optional[int] = None
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class FloorCreate(BaseModel):
    number: int
    name_ar: Optional[str] = None
    name_en: Optional[str] = None
    description: Optional[str] = None
    max_admin_staff: Optional[int] = None
    max_doctors: Optional[int] = None


class FloorOut(BaseModel):
    id: int
    hospital_id: int
    number: int
    name_ar: Optional[str] = None
    name_en: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class RoomCreate(BaseModel):
    room_number: str
    name_ar: Optional[str] = None
    name_en: Optional[str] = None
    room_type: str = "other"
    capacity: Optional[int] = None


class RoomOut(BaseModel):
    id: int
    floor_id: int
    room_number: str
    name_ar: Optional[str] = None
    room_type: str
    is_occupied: bool
    capacity: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class BedCreate(BaseModel):
    bed_number: str


class BedOut(BaseModel):
    id: int
    room_id: int
    bed_number: str
    is_occupied: bool
    patient_id: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)