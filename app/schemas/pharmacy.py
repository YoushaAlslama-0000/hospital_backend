from datetime import time, datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field
from app.schemas.common import AddressCreate, AddressOut


class PharmacyCreate(BaseModel):
    name_ar: str
    name_en: Optional[str] = None
    phone: Optional[str] = None
    hospital_id: Optional[int] = None
    open_time: Optional[time] = None
    close_time: Optional[time] = None
    address: Optional[AddressCreate] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    # owner will be the current pharmacist or created separately


class PharmacyUpdate(BaseModel):
    name_ar: Optional[str] = None
    name_en: Optional[str] = None
    phone: Optional[str] = None
    is_open: Optional[bool] = None
    open_time: Optional[time] = None
    close_time: Optional[time] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    address: Optional[AddressCreate] = None


class PharmacyOut(BaseModel):
    id: int
    name_ar: str
    name_en: Optional[str] = None
    phone: Optional[str] = None
    is_open: bool
    open_time: Optional[time] = None
    close_time: Optional[time] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    hospital_id: Optional[int] = None
    owner_id: int
    address: Optional[AddressOut] = None

    model_config = ConfigDict(from_attributes=True)


class MedicineCategoryCreate(BaseModel):
    name_ar: str
    name_en: Optional[str] = None
    parent_id: Optional[int] = None


class MedicineCategoryOut(BaseModel):
    id: int
    name_ar: str
    name_en: Optional[str] = None
    parent_id: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class MedicineCreate(BaseModel):
    name_ar: str
    name_en: Optional[str] = None
    scientific_name: Optional[str] = None
    quantity: int = 0
    unit_price: Optional[float] = None
    requires_prescription: bool = False
    description: Optional[str] = None
    category_id: Optional[int] = None


class MedicineUpdate(BaseModel):
    name_ar: Optional[str] = None
    name_en: Optional[str] = None
    scientific_name: Optional[str] = None
    quantity: Optional[int] = None
    unit_price: Optional[float] = None
    requires_prescription: Optional[bool] = None
    description: Optional[str] = None
    is_available: Optional[bool] = None
    category_id: Optional[int] = None


class MedicineOut(BaseModel):
    id: int
    pharmacy_id: int
    name_ar: str
    name_en: Optional[str] = None
    scientific_name: Optional[str] = None
    quantity: int
    unit_price: Optional[float] = None
    requires_prescription: bool
    is_available: bool
    category_id: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class MedicineOrderOut(BaseModel):
    id: int
    pharmacy_id: int
    patient_id: int
    medicine_id: int
    quantity: int
    status: str
    notes: Optional[str] = None
    rejection_reason: Optional[str] = None
    prescription_image: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MedicineOrderAction(BaseModel):
    status: str  # accepted | rejected | ready | delivered
    rejection_reason: Optional[str] = None