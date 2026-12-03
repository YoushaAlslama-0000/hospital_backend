import enum
from typing import Optional
from datetime import datetime
from sqlalchemy import String, Boolean, ForeignKey, Integer, Text, DateTime, Enum, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base
from app.models.common import TimestampMixin


class NotificationType(str, enum.Enum):
    GENERAL = "general"
    APPOINTMENT = "appointment"
    QUEUE = "queue"
    EMERGENCY = "emergency"
    ALARM = "alarm"              # طلب إنذار من التنظيم
    MEDICINE_ORDER = "medicine_order"
    VERIFICATION = "verification"
    SYSTEM = "system"


class Notification(Base, TimestampMixin):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))

    title_ar: Mapped[str] = mapped_column(String(255), nullable=False)
    title_en: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    body_ar: Mapped[str] = mapped_column(Text, nullable=False)
    body_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    type: Mapped[NotificationType] = mapped_column(
        Enum(NotificationType), default=NotificationType.GENERAL
    )
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Extra data (floor, room, appointment_id, etc.)
    data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # For alarm notifications
    floor_id: Mapped[Optional[int]] = mapped_column(nullable=True)
    room_id: Mapped[Optional[int]] = mapped_column(nullable=True)

    user = relationship("User", back_populates="notifications")