from typing import Optional, List
from sqlalchemy import String, Boolean, ForeignKey, Integer, Text, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base
from app.models.common import TimestampMixin


class Hospital(Base, TimestampMixin):
    __tablename__ = "hospitals"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name_ar: Mapped[str] = mapped_column(String(255), nullable=False)
    name_en: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, index=True)  # short code

    phone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    website: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    description_ar: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    description_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Main location (text + geo)
    address_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("addresses.id", ondelete="SET NULL"), nullable=True
    )

    # Super admin who created it (optional)
    created_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    address = relationship("Address", foreign_keys=[address_id])
    users = relationship("User", back_populates="hospital", foreign_keys="User.hospital_id")
    departments = relationship("Department", back_populates="hospital", cascade="all, delete-orphan")
    clinics = relationship("Clinic", back_populates="hospital", cascade="all, delete-orphan")
    floors = relationship("Floor", back_populates="hospital", cascade="all, delete-orphan")
    pharmacies = relationship("Pharmacy", back_populates="hospital")
    ambulances = relationship("Ambulance", back_populates="hospital")

    def __repr__(self) -> str:
        return f"<Hospital {self.name_ar}>"


class HospitalLocation(Base, TimestampMixin):
    """Additional locations or map points for a hospital"""
    __tablename__ = "hospital_locations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    hospital_id: Mapped[int] = mapped_column(ForeignKey("hospitals.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    is_main: Mapped[bool] = mapped_column(Boolean, default=False)

    hospital = relationship("Hospital")