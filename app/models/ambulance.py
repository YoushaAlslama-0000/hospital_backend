import enum
from typing import Optional
from datetime import datetime
from sqlalchemy import (
    String, Boolean, ForeignKey, Integer, Text, Float, DateTime, Enum
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base
from app.models.common import TimestampMixin


class AmbulanceStatus(str, enum.Enum):
    AVAILABLE = "available"
    ON_MISSION = "on_mission"
    MAINTENANCE = "maintenance"
    OFFLINE = "offline"


class Ambulance(Base, TimestampMixin):
    __tablename__ = "ambulances"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    hospital_id: Mapped[int] = mapped_column(ForeignKey("hospitals.id", ondelete="CASCADE"))
    driver_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("drivers.id", ondelete="SET NULL"), nullable=True
    )

    plate_number: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    model: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    status: Mapped[AmbulanceStatus] = mapped_column(
        Enum(AmbulanceStatus), default=AmbulanceStatus.AVAILABLE
    )

    # Live location
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    location_updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    hospital = relationship("Hospital", back_populates="ambulances")
    driver = relationship("Driver", back_populates="ambulance")
    emergency_requests = relationship("EmergencyRequest", back_populates="ambulance")


class EmergencyRequestStatus(str, enum.Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    ON_THE_WAY = "on_the_way"
    ARRIVED = "arrived"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class EmergencyRequest(Base, TimestampMixin):
    __tablename__ = "emergency_requests"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"))
    ambulance_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("ambulances.id", ondelete="SET NULL"), nullable=True
    )
    hospital_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True
    )

    # Patient live location at request time
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)

    status: Mapped[EmergencyRequestStatus] = mapped_column(
        Enum(EmergencyRequestStatus), default=EmergencyRequestStatus.PENDING
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    patient = relationship("Patient", back_populates="emergency_requests")
    ambulance = relationship("Ambulance", back_populates="emergency_requests")