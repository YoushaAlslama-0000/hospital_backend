from typing import Optional
from sqlalchemy import String, Boolean, ForeignKey, Integer, Text, Date
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base
from app.models.common import TimestampMixin


class DoctorSpecialty(Base, TimestampMixin):
    __tablename__ = "doctor_specialties"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name_ar: Mapped[str] = mapped_column(String(100), nullable=False)
    name_en: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class Doctor(Base, TimestampMixin):
    __tablename__ = "doctors"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    specialty_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("doctor_specialties.id", ondelete="SET NULL"), nullable=True
    )
    clinic_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("clinics.id", ondelete="SET NULL"), nullable=True
    )
    is_assistant: Mapped[bool] = mapped_column(Boolean, default=False)

    license_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    years_of_experience: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    bio_ar: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    bio_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Working hours can be extended later
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)

    user = relationship("User", back_populates="doctor_profile")
    specialty = relationship("DoctorSpecialty")
    clinic = relationship("Clinic", back_populates="doctors")
    appointments = relationship("Appointment", back_populates="doctor")


class Officer(Base, TimestampMixin):
    """موظف إداري"""
    __tablename__ = "officers"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    position: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    department_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )

    user = relationship("User")


class WardStaff(Base, TimestampMixin):
    """حراسة"""
    __tablename__ = "ward_staff"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    shift: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # morning/evening/night
    floor_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("floors.id", ondelete="SET NULL"), nullable=True
    )

    user = relationship("User")


class Driver(Base, TimestampMixin):
    """سائق سيارة إسعاف"""
    __tablename__ = "drivers"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    license_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)

    user = relationship("User")
    ambulance = relationship("Ambulance", back_populates="driver", uselist=False)