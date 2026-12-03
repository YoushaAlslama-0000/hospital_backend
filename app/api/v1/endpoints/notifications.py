from typing import Annotated, List, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from app.db.session import get_db
from app.models.user import User, UserRole
from app.models.notification import Notification, NotificationType
from app.models.department import Floor, Room
from app.models.staff import Doctor
from app.schemas.notification import NotificationCreate, AlarmCreate, NotificationOut
from app.schemas.common import MessageResponse
from app.api.v1.deps import get_current_user, require_roles

router = APIRouter(prefix="/notifications", tags=["Notifications & Alarms"])


@router.post("", response_model=NotificationOut, status_code=201)
async def create_notification(
    data: NotificationCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(
        UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.OFFICER
    ))],
):
    try:
        ntype = NotificationType(data.type)
    except ValueError:
        ntype = NotificationType.GENERAL

    notif = Notification(
        user_id=data.user_id,
        title_ar=data.title_ar,
        title_en=data.title_en,
        body_ar=data.body_ar,
        body_en=data.body_en,
        type=ntype,
        data=data.data,
        floor_id=data.floor_id,
        room_id=data.room_id,
    )
    db.add(notif)
    await db.commit()
    await db.refresh(notif)
    return notif


@router.post("/alarm", response_model=MessageResponse, status_code=201)
async def send_alarm(
    data: AlarmCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(
        UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.OFFICER
    ))],
):
    """
    طلب إنذار من غرفة التنظيم.
    يرسل إشعارات للأطباء المحددين أو لكل أطباء القسم/العيادة.
    """
    # Resolve target users
    target_user_ids: set[int] = set()

    if data.doctor_ids:
        for did in data.doctor_ids:
            doc_res = await db.execute(select(Doctor).where(Doctor.id == did))
            doc = doc_res.scalar_one_or_none()
            if doc:
                target_user_ids.add(doc.user_id)

    if data.target_clinic_id:
        docs = await db.execute(
            select(Doctor).where(Doctor.clinic_id == data.target_clinic_id)
        )
        for doc in docs.scalars().all():
            target_user_ids.add(doc.user_id)

    # Also notify hospital admins of the same hospital if available
    if current_user.hospital_id:
        admins = await db.execute(
            select(User).where(
                and_(
                    User.hospital_id == current_user.hospital_id,
                    User.role.in_([UserRole.HOSPITAL_ADMIN, UserRole.SUPER_ADMIN]),
                )
            )
        )
        for admin in admins.scalars().all():
            target_user_ids.add(admin.id)

    if not target_user_ids:
        # fallback: all doctors in hospital
        if current_user.hospital_id:
            docs = await db.execute(
                select(Doctor)
                .join(User, Doctor.user_id == User.id)
                .where(User.hospital_id == current_user.hospital_id)
            )
            for doc in docs.scalars().all():
                target_user_ids.add(doc.user_id)

    floor_info = f"الطابق {data.floor_id}"
    room_info = f" - غرفة {data.room_number or data.room_id}" if (data.room_number or data.room_id) else ""

    title_ar = "🚨 طلب إنذار عاجل"
    body_ar = f"{data.message_ar} | {floor_info}{room_info}"
    title_en = "🚨 Urgent Alarm"
    body_en = f"{data.message_en or data.message_ar} | Floor {data.floor_id}{room_info}"

    extra_data = {
        "floor_id": data.floor_id,
        "room_id": data.room_id,
        "room_number": data.room_number,
        "target_department_id": data.target_department_id,
        "target_clinic_id": data.target_clinic_id,
        "alarm": True,
    }

    count = 0
    for uid in target_user_ids:
        notif = Notification(
            user_id=uid,
            title_ar=title_ar,
            title_en=title_en,
            body_ar=body_ar,
            body_en=body_en,
            type=NotificationType.ALARM,
            data=extra_data,
            floor_id=data.floor_id,
            room_id=data.room_id,
        )
        db.add(notif)
        count += 1

    await db.commit()
    return MessageResponse(
        message=f"Alarm sent to {count} users",
        message_ar=f"تم إرسال الإنذار إلى {count} مستخدم",
    )


@router.get("/me", response_model=List[NotificationOut])
async def my_notifications(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    unread_only: bool = False,
    skip: int = 0,
    limit: int = 50,
):
    query = select(Notification).where(Notification.user_id == current_user.id)
    if unread_only:
        query = query.where(Notification.is_read == False)
    query = query.order_by(Notification.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("/{notification_id}/read", response_model=MessageResponse)
async def mark_read(
    notification_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == current_user.id,
        )
    )
    notif = result.scalar_one_or_none()
    if not notif:
        raise HTTPException(404, detail="Not found")
    notif.is_read = True
    notif.read_at = datetime.now(timezone.utc)
    await db.commit()
    return MessageResponse(message="Marked as read", message_ar="تم التعيين كمقروء")


@router.post("/read-all", response_model=MessageResponse)
async def mark_all_read(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(
        select(Notification).where(
            Notification.user_id == current_user.id,
            Notification.is_read == False,
        )
    )
    for notif in result.scalars().all():
        notif.is_read = True
        notif.read_at = datetime.now(timezone.utc)
    await db.commit()
    return MessageResponse(message="All marked as read", message_ar="تم تعيين الكل كمقروء")


@router.get("/unread-count")
async def unread_count(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    from sqlalchemy import func
    result = await db.execute(
        select(func.count(Notification.id)).where(
            Notification.user_id == current_user.id,
            Notification.is_read == False,
        )
    )
    return {"count": result.scalar() or 0}