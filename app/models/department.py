import enum
from typing import Optional, List
from sqlalchemy import (
    String, Boolean, ForeignKey, Integer, Text, Time, Enum, Float
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base
from app.models.common import TimestampMixin


class RoomType(str, enum.Enum):
    PATIENT_ROOM = "patient_room"          # غرفة إقامة
    ICU = "icu"                            # عناية مشددة
    OPERATION = "operation"                # غرفة عمليات
    ORGANIZATION = "organization"          # غرفة تنظيم
    RECEPTION = "reception"                # استقبال
    WAITING = "waiting"                    # انتظار
    ADMIN = "admin"                        # إدارة
    REST = "rest"                          # استراحة
    MEETING = "meeting"                    # اجتماع
    LAB = "lab"
    XRAY = "xray"
    MRI = "mri"
    CT = "ct"
    DIALYSIS = "dialysis"
    OTHER = "other"


class Department(Base, TimestampMixin):
    """
    أقسام: الاستقبال، التنظيم، الأشعة، الإسعاف، المخبر، التخدير،
    الرنين، الطبقي، غسيل الكلى ...
    """
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    hospital_id: Mapped[int] = mapped_column(ForeignKey("hospitals.id", ondelete="CASCADE"))

    name_ar: Mapped[str] = mapped_column(String(150), nullable=False)
    name_en: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    description_ar: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    description_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Expected visit duration per patient (minutes)
    expected_duration_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    floor_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("floors.id", ondelete="SET NULL"), nullable=True
    )

    hospital = relationship("Hospital", back_populates="departments")
    floor = relationship("Floor", back_populates="departments")
    staff_assignments = relationship("DepartmentStaff", back_populates="department")

    def __repr__(self) -> str:
        return f"<Department {self.name_ar}>"


class Clinic(Base, TimestampMixin):
    """
    عيادات: قلبية، عظمية، صدرية، بولية، عصبية، أسنان، نسائية، أطفال، داخلية...
    """
    __tablename__ = "clinics"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    hospital_id: Mapped[int] = mapped_column(ForeignKey("hospitals.id", ondelete="CASCADE"))

    name_ar: Mapped[str] = mapped_column(String(150), nullable=False)
    name_en: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    specialty: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    expected_duration_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    floor_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("floors.id", ondelete="SET NULL"), nullable=True
    )

    hospital = relationship("Hospital", back_populates="clinics")
    floor = relationship("Floor", back_populates="clinics")
    doctors = relationship("Doctor", back_populates="clinic")
    appointments = relationship("Appointment", back_populates="clinic")

    def __repr__(self) -> str:
        return f"<Clinic {self.name_ar}>"


class Floor(Base, TimestampMixin):
    __tablename__ = "floors"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    hospital_id: Mapped[int] = mapped_column(ForeignKey("hospitals.id", ondelete="CASCADE"))

    number: Mapped[int] = mapped_column(Integer, nullable=False)  # 0=ground, 1, 2...
    name_ar: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    name_en: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Capacity hints
    max_admin_staff: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    max_doctors: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    hospital = relationship("Hospital", back_populates="floors")
    rooms = relationship("Room", back_populates="floor", cascade="all, delete-orphan")
    departments = relationship("Department", back_populates="floor")
    clinics = relationship("Clinic", back_populates="floor")

    def __repr__(self) -> str:
        return f"<Floor {self.number}>"


class Room(Base, TimestampMixin):
    __tablename__ = "rooms"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    floor_id: Mapped[int] = mapped_column(ForeignKey("floors.id", ondelete="CASCADE"))

    room_number: Mapped[str] = mapped_column(String(50), nullable=False)
    name_ar: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    name_en: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)

    room_type: Mapped[RoomType] = mapped_column(Enum(RoomType), default=RoomType.OTHER)
    is_occupied: Mapped[bool] = mapped_column(Boolean, default=False)
    capacity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # beds or seats

    floor = relationship("Floor", back_populates="rooms")
    beds = relationship("Bed", back_populates="room", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Room {self.room_number}>"


class Bed(Base, TimestampMixin):
    __tablename__ = "beds"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"))

    bed_number: Mapped[str] = mapped_column(String(20), nullable=False)
    is_occupied: Mapped[bool] = mapped_column(Boolean, default=False)
    patient_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("patients.id", ondelete="SET NULL"), nullable=True
    )

    room = relationship("Room", back_populates="beds")
    patient = relationship("Patient", back_populates="current_bed")


class DepartmentStaff(Base, TimestampMixin):
    """Assignment of staff (doctor/assistant/admin) to department or clinic"""
    __tablename__ = "department_staff"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    department_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("departments.id", ondelete="CASCADE"), nullable=True
    )
    clinic_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("clinics.id", ondelete="CASCADE"), nullable=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    role_in_dept: Mapped[str] = mapped_column(String(50))  # doctor, assistant, admin

    department = relationship("Department", back_populates="staff_assignments")
    user = relationship("User")