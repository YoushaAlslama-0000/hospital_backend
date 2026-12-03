from datetime import datetime
from typing import Optional, Generic, TypeVar, List
from pydantic import BaseModel, ConfigDict, Field


class AddressBase(BaseModel):
    country: str = "Syria"
    city: str
    region: Optional[str] = None
    street: Optional[str] = None
    landmark: Optional[str] = None
    full_text: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class AddressCreate(AddressBase):
    pass


class AddressUpdate(BaseModel):
    country: Optional[str] = None
    city: Optional[str] = None
    region: Optional[str] = None
    street: Optional[str] = None
    landmark: Optional[str] = None
    full_text: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class AddressOut(AddressBase):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int
    size: int
    pages: int


class MessageResponse(BaseModel):
    message: str
    message_ar: Optional[str] = None
    success: bool = True


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user_id: int
    hospital_id_code: str
    role: str
    account_type: str
    # باركود عند التسجيل (اختياري)
    barcode_code: Optional[str] = None
    qr_base64: Optional[str] = None
    barcode_base64: Optional[str] = None