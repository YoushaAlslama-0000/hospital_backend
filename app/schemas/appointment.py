from datetime import date, time, datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class AppointmentCreate(BaseModel):
    clinic_id: Optional[int] = None
    department_id: Optional[int] = None
    doctor_id: Optional[int] = None
    appointment_date: date
    appointment_time: Optional[time] = None
    notes: Optional[str] = None


class AppointmentUpdateStatus(BaseModel):
    status: str  # scheduled | waiting | in_progress | completed | cancelled | no_show
    estimated_wait_minutes: Optional[int] = None


class AppointmentOut(BaseModel):
    id: int
    patient_id: int
    doctor_id: Optional[int] = None
    clinic_id: Optional[int] = None
    department_id: Optional[int] = None
    appointment_date: date
    appointment_time: Optional[time] = None
    status: str
    queue_number: Optional[int] = None
    estimated_wait_minutes: Optional[int] = None
    notes: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class QueueStatusOut(BaseModel):
    clinic_id: Optional[int] = None
    department_id: Optional[int] = None
    current_serving: int
    total_waiting: int
    my_queue_number: Optional[int] = None
    estimated_wait_minutes: Optional[int] = None