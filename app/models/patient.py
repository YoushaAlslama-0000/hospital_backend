from typing import Optional
from datetime import date
from sqlalchemy import String, Boolean, ForeignKey, Integer, Text, Date
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base
from app.models.common import TimestampMixin


class Patient(Base, TimestampMixin):
    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )

    blood_type: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)
    allergies: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    chronic_diseases: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Current admission
    is_admitted: Mapped[bool] = mapped_column(Boolean, default=False)
    admission_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    user = relationship("User", back_populates="patient_profile")
    current_bed = relationship("Bed", back_populates="patient", uselist=False)
    appointments = relationship("Appointment", back_populates="patient")
    emergency_requests = relationship("EmergencyRequest", back_populates="patient")
    medicine_orders = relationship("MedicineOrder", back_populates="patient")