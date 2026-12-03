from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, ConfigDict, Field


class NotificationCreate(BaseModel):
    user_id: int
    title_ar: str
    title_en: Optional[str] = None
    body_ar: str
    body_en: Optional[str] = None
    type: str = "general"
    data: Optional[Dict[str, Any]] = None
    floor_id: Optional[int] = None
    room_id: Optional[int] = None


class AlarmCreate(BaseModel):
    """طلب إنذار من غرفة التنظيم"""
    floor_id: int
    room_id: Optional[int] = None
    room_number: Optional[str] = None
    target_department_id: Optional[int] = None
    target_clinic_id: Optional[int] = None
    message_ar: str = "طلب إنذار عاجل"
    message_en: Optional[str] = "Urgent alarm request"
    doctor_ids: Optional[list[int]] = None  # specific doctors to notify


class NotificationOut(BaseModel):
    id: int
    user_id: int
    title_ar: str
    title_en: Optional[str] = None
    body_ar: str
    body_en: Optional[str] = None
    type: str
    is_read: bool
    data: Optional[Dict[str, Any]] = None
    floor_id: Optional[int] = None
    room_id: Optional[int] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)