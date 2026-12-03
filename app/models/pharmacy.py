import enum
from typing import Optional
from datetime import datetime, time
from sqlalchemy import (
    String, Boolean, ForeignKey, Integer, Text, Float, Time, Enum, DateTime
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base
from app.models.common import TimestampMixin


class MedicineCategory(Base, TimestampMixin):
    __tablename__ = "medicine_categories"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name_ar: Mapped[str] = mapped_column(String(100), nullable=False)
    name_en: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    parent_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("medicine_categories.id"), nullable=True
    )


class Pharmacy(Base, TimestampMixin):
    __tablename__ = "pharmacies"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    hospital_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True
    )
    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )

    name_ar: Mapped[str] = mapped_column(String(200), nullable=False)
    name_en: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    phone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    is_open: Mapped[bool] = mapped_column(Boolean, default=True)

    open_time: Mapped[Optional[time]] = mapped_column(Time, nullable=True)
    close_time: Mapped[Optional[time]] = mapped_column(Time, nullable=True)

    address_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("addresses.id", ondelete="SET NULL"), nullable=True
    )
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    hospital = relationship("Hospital", back_populates="pharmacies")
    owner = relationship("User", back_populates="pharmacist_profile")
    address = relationship("Address")
    medicines = relationship("Medicine", back_populates="pharmacy", cascade="all, delete-orphan")
    orders = relationship("MedicineOrder", back_populates="pharmacy")


class Medicine(Base, TimestampMixin):
    __tablename__ = "medicines"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    pharmacy_id: Mapped[int] = mapped_column(ForeignKey("pharmacies.id", ondelete="CASCADE"))
    category_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("medicine_categories.id", ondelete="SET NULL"), nullable=True
    )

    name_ar: Mapped[str] = mapped_column(String(200), nullable=False)
    name_en: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    scientific_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    quantity: Mapped[int] = mapped_column(Integer, default=0)
    unit_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    requires_prescription: Mapped[bool] = mapped_column(Boolean, default=False)

    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)

    pharmacy = relationship("Pharmacy", back_populates="medicines")
    category = relationship("MedicineCategory")


class MedicineOrderStatus(str, enum.Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    READY = "ready"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class MedicineOrder(Base, TimestampMixin):
    __tablename__ = "medicine_orders"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    pharmacy_id: Mapped[int] = mapped_column(ForeignKey("pharmacies.id", ondelete="CASCADE"))
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"))
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id", ondelete="CASCADE"))

    quantity: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[MedicineOrderStatus] = mapped_column(
        Enum(MedicineOrderStatus), default=MedicineOrderStatus.PENDING
    )
    prescription_image: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    pharmacy = relationship("Pharmacy", back_populates="orders")
    patient = relationship("Patient", back_populates="medicine_orders")
    medicine = relationship("Medicine")