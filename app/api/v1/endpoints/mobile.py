"""
Mobile-specific endpoints (Flutter app)
"""
from typing import Annotated, List, Optional
from datetime import date, datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from app.db.session import get_db
from app.models.user import User, UserRole
from app.models.patient import Patient
from app.models.appointment import Appointment, AppointmentStatus, QueueTicket
from app.models.pharmacy import Pharmacy, Medicine, MedicineOrder, MedicineOrderStatus
from app.models.ambulance import EmergencyRequest, EmergencyRequestStatus, Ambulance
from app.models.notification import Notification, NotificationType
from app.models.hospital import Hospital
from app.models.department import Clinic, Department
from app.schemas.common import MessageResponse, AddressCreate
from app.api.v1.deps import get_current_user, require_roles
from pydantic import BaseModel, Field

router = APIRouter(prefix="/mobile", tags=["Mobile App"])


class EmergencyRequestCreate(BaseModel):
    latitude: float
    longitude: float
    notes: Optional[str] = None


class AppointmentCreate(BaseModel):
    clinic_id: Optional[int] = None
    department_id: Optional[int] = None
    doctor_id: Optional[int] = None
    appointment_date: date
    appointment_time: Optional[str] = None  # HH:MM
    notes: Optional[str] = None


class MedicineOrderCreate(BaseModel):
    pharmacy_id: int
    medicine_id: int
    quantity: int = 1
    notes: Optional[str] = None
    # prescription_image handled via multipart later


# ---------- Emergency (طوارئ) ----------
@router.post("/emergency", response_model=MessageResponse, status_code=201)
async def request_ambulance(
    data: EmergencyRequestCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.PATIENT))],
):
    """Patient presses emergency button → send live location + request ambulance"""
    result = await db.execute(select(Patient).where(Patient.user_id == current_user.id))
    patient = result.scalar_one_or_none()
    if not patient:
        raise HTTPException(400, detail="Patient profile not found")

    # Update live location
    current_user.live_latitude = data.latitude
    current_user.live_longitude = data.longitude
    current_user.live_location_updated_at = datetime.now(timezone.utc)

    req = EmergencyRequest(
        patient_id=patient.id,
        hospital_id=current_user.hospital_id,
        latitude=data.latitude,
        longitude=data.longitude,
        phone=current_user.phone,
        notes=data.notes,
        status=EmergencyRequestStatus.PENDING,
    )
    db.add(req)
    await db.commit()

    return MessageResponse(
        message="Emergency request sent",
        message_ar="تم إرسال طلب الإسعاف بنجاح",
    )


# ---------- Appointments & Queue ----------
@router.post("/appointments", status_code=201)
async def book_appointment(
    data: AppointmentCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.PATIENT))],
):
    result = await db.execute(select(Patient).where(Patient.user_id == current_user.id))
    patient = result.scalar_one_or_none()
    if not patient:
        raise HTTPException(400, detail="Patient profile not found")

    # Simple queue number generation (per clinic/day)
    count_q = await db.execute(
        select(func.count(Appointment.id)).where(
            and_(
                Appointment.clinic_id == data.clinic_id,
                Appointment.appointment_date == data.appointment_date,
            )
        )
    )
    queue_num = (count_q.scalar() or 0) + 1

    appt = Appointment(
        patient_id=patient.id,
        doctor_id=data.doctor_id,
        clinic_id=data.clinic_id,
        department_id=data.department_id,
        appointment_date=data.appointment_date,
        status=AppointmentStatus.SCHEDULED,
        queue_number=queue_num,
        notes=data.notes,
    )
    db.add(appt)
    await db.commit()
    await db.refresh(appt)

    return {
        "id": appt.id,
        "queue_number": appt.queue_number,
        "appointment_date": str(appt.appointment_date),
        "status": appt.status.value,
    }


@router.get("/appointments/my")
async def my_appointments(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.PATIENT))],
):
    result = await db.execute(select(Patient).where(Patient.user_id == current_user.id))
    patient = result.scalar_one_or_none()
    if not patient:
        return []

    result = await db.execute(
        select(Appointment)
        .where(Appointment.patient_id == patient.id)
        .order_by(Appointment.appointment_date.desc())
    )
    return [
        {
            "id": a.id,
            "queue_number": a.queue_number,
            "date": str(a.appointment_date),
            "status": a.status.value,
            "clinic_id": a.clinic_id,
            "doctor_id": a.doctor_id,
            "estimated_wait_minutes": a.estimated_wait_minutes,
        }
        for a in result.scalars().all()
    ]


@router.get("/queue/{clinic_id}")
async def get_queue_status(
    clinic_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Current serving number + patient's position"""
    today = date.today()
    result = await db.execute(
        select(Appointment)
        .where(
            and_(
                Appointment.clinic_id == clinic_id,
                Appointment.appointment_date == today,
                Appointment.status.in_([AppointmentStatus.WAITING, AppointmentStatus.IN_PROGRESS, AppointmentStatus.SCHEDULED]),
            )
        )
        .order_by(Appointment.queue_number)
    )
    tickets = result.scalars().all()
    current = next((t for t in tickets if t.status == AppointmentStatus.IN_PROGRESS), None)
    return {
        "clinic_id": clinic_id,
        "current_serving": current.queue_number if current else 0,
        "total_waiting": len(tickets),
        "tickets": [{"queue_number": t.queue_number, "status": t.status.value} for t in tickets[:20]],
    }


# ---------- Pharmacies (nearest) ----------
@router.get("/pharmacies")
async def list_nearby_pharmacies(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    open_only: bool = False,
    search_medicine: Optional[str] = None,
):
    """List pharmacies. If lat/lng provided, can sort by distance later."""
    query = select(Pharmacy)
    if open_only:
        query = query.where(Pharmacy.is_open == True)

    result = await db.execute(query)
    pharmacies = result.scalars().all()

    items = []
    for p in pharmacies:
        item = {
            "id": p.id,
            "name_ar": p.name_ar,
            "name_en": p.name_en,
            "phone": p.phone,
            "is_open": p.is_open,
            "latitude": p.latitude,
            "longitude": p.longitude,
            "open_time": str(p.open_time) if p.open_time else None,
            "close_time": str(p.close_time) if p.close_time else None,
        }
        items.append(item)

    # Simple distance sort if coordinates given (Haversine would be better)
    if lat is not None and lng is not None:
        def dist(p):
            if p["latitude"] is None:
                return 999999
            return abs(p["latitude"] - lat) + abs(p["longitude"] - lng)
        items.sort(key=dist)

    return items


@router.get("/pharmacies/{pharmacy_id}/medicines")
async def pharmacy_medicines(
    pharmacy_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    q: Optional[str] = None,
):
    query = select(Medicine).where(Medicine.pharmacy_id == pharmacy_id, Medicine.is_available == True)
    if q:
        query = query.where(Medicine.name_ar.ilike(f"%{q}%") | Medicine.name_en.ilike(f"%{q}%"))
    result = await db.execute(query)
    return [
        {
            "id": m.id,
            "name_ar": m.name_ar,
            "name_en": m.name_en,
            "quantity": m.quantity,
            "unit_price": m.unit_price,
            "requires_prescription": m.requires_prescription,
        }
        for m in result.scalars().all()
    ]


@router.post("/medicine-orders", status_code=201)
async def order_medicine(
    data: MedicineOrderCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.PATIENT))],
):
    result = await db.execute(select(Patient).where(Patient.user_id == current_user.id))
    patient = result.scalar_one_or_none()
    if not patient:
        raise HTTPException(400, detail="Patient profile not found")

    order = MedicineOrder(
        pharmacy_id=data.pharmacy_id,
        patient_id=patient.id,
        medicine_id=data.medicine_id,
        quantity=data.quantity,
        notes=data.notes,
        status=MedicineOrderStatus.PENDING,
    )
    db.add(order)
    await db.commit()
    return {"id": order.id, "status": order.status.value}


# ---------- Notifications ----------
@router.get("/notifications")
async def my_notifications(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    unread_only: bool = False,
    skip: int = 0,
    limit: int = 30,
):
    query = select(Notification).where(Notification.user_id == current_user.id)
    if unread_only:
        query = query.where(Notification.is_read == False)
    query = query.order_by(Notification.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    return [
        {
            "id": n.id,
            "title_ar": n.title_ar,
            "title_en": n.title_en,
            "body_ar": n.body_ar,
            "body_en": n.body_en,
            "type": n.type.value,
            "is_read": n.is_read,
            "data": n.data,
            "created_at": n.created_at.isoformat(),
        }
        for n in result.scalars().all()
    ]


@router.post("/notifications/{notification_id}/read")
async def mark_notification_read(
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
        raise HTTPException(404, detail="Notification not found")
    notif.is_read = True
    notif.read_at = datetime.now(timezone.utc)
    await db.commit()
    return MessageResponse(message="Marked as read", message_ar="تم التعيين كمقروء")


# ---------- Clinics list for booking ----------
@router.get("/clinics")
async def mobile_list_clinics(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    hospital_id: Optional[int] = None,
):
    query = select(Clinic).where(Clinic.is_active == True)
    if hospital_id:
        query = query.where(Clinic.hospital_id == hospital_id)
    elif current_user.hospital_id:
        query = query.where(Clinic.hospital_id == current_user.hospital_id)
    result = await db.execute(query)
    return [
        {
            "id": c.id,
            "name_ar": c.name_ar,
            "name_en": c.name_en,
            "specialty": c.specialty,
            "expected_duration_minutes": c.expected_duration_minutes,
        }
        for c in result.scalars().all()
    ]

# ---------- Account switching (multi-account with same national_id) ----------
@router.get("/accounts")
async def list_my_accounts(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """List all accounts linked to the same national_id for switching"""
    if not current_user.national_id:
        return [{
            "id": current_user.id,
            "hospital_id_code": current_user.hospital_id_code,
            "role": current_user.role.value,
            "account_type": current_user.account_type.value,
            "full_name": current_user.full_name,
            "is_current": True,
        }]

    result = await db.execute(
        select(User).where(User.national_id == current_user.national_id)
    )
    users = result.scalars().all()
    return [
        {
            "id": u.id,
            "hospital_id_code": u.hospital_id_code,
            "role": u.role.value,
            "account_type": u.account_type.value,
            "full_name": u.full_name,
            "is_current": u.id == current_user.id,
        }
        for u in users
    ]


@router.get("/home")
async def mobile_home(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Home screen data for patient"""
    data = {
        "user": {
            "hospital_id_code": current_user.hospital_id_code,
            "full_name": current_user.full_name,
            "role": current_user.role.value,
            "verification_status": current_user.verification_status.value,
        },
        "active_appointment": None,
        "unread_notifications": 0,
    }

    if current_user.role == UserRole.PATIENT:
        patient_res = await db.execute(select(Patient).where(Patient.user_id == current_user.id))
        patient = patient_res.scalar_one_or_none()
        if patient:
            today = date.today()
            appt_res = await db.execute(
                select(Appointment)
                .where(
                    and_(
                        Appointment.patient_id == patient.id,
                        Appointment.appointment_date >= today,
                        Appointment.status.in_([
                            AppointmentStatus.SCHEDULED,
                            AppointmentStatus.WAITING,
                            AppointmentStatus.IN_PROGRESS,
                        ]),
                    )
                )
                .order_by(Appointment.appointment_date, Appointment.queue_number)
                .limit(1)
            )
            appt = appt_res.scalar_one_or_none()
            if appt:
                data["active_appointment"] = {
                    "id": appt.id,
                    "queue_number": appt.queue_number,
                    "date": str(appt.appointment_date),
                    "status": appt.status.value,
                    "estimated_wait_minutes": appt.estimated_wait_minutes,
                    "clinic_id": appt.clinic_id,
                    "doctor_id": appt.doctor_id,
                }

    notif_count = await db.execute(
        select(func.count(Notification.id)).where(
            Notification.user_id == current_user.id,
            Notification.is_read == False,
        )
    )
    data["unread_notifications"] = notif_count.scalar() or 0
    return data


@router.get("/departments")
async def mobile_list_departments(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    hospital_id: Optional[int] = None,
):
    query = select(Department).where(Department.is_active == True)
    if hospital_id:
        query = query.where(Department.hospital_id == hospital_id)
    elif current_user.hospital_id:
        query = query.where(Department.hospital_id == current_user.hospital_id)
    result = await db.execute(query)
    return [
        {
            "id": d.id,
            "name_ar": d.name_ar,
            "name_en": d.name_en,
            "expected_duration_minutes": d.expected_duration_minutes,
        }
        for d in result.scalars().all()
    ]


@router.get("/driver/missions")
async def driver_missions(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.DRIVER))],
):
    """Active emergency missions for ambulance driver"""
    from app.models.staff import Driver
    driver_res = await db.execute(select(Driver).where(Driver.user_id == current_user.id))
    driver = driver_res.scalar_one_or_none()
    if not driver:
        return []

    amb_res = await db.execute(select(Ambulance).where(Ambulance.driver_id == driver.id))
    amb = amb_res.scalar_one_or_none()
    if not amb:
        return []

    reqs = await db.execute(
        select(EmergencyRequest)
        .where(
            EmergencyRequest.ambulance_id == amb.id,
            EmergencyRequest.status.in_([
                EmergencyRequestStatus.ACCEPTED,
                EmergencyRequestStatus.ON_THE_WAY,
                EmergencyRequestStatus.ARRIVED,
            ]),
        )
        .order_by(EmergencyRequest.created_at.desc())
    )
    items = []
    for r in reqs.scalars().all():
        patient_res = await db.execute(select(Patient).where(Patient.id == r.patient_id))
        patient = patient_res.scalar_one_or_none()
        user_info = None
        if patient:
            u_res = await db.execute(select(User).where(User.id == patient.user_id))
            u = u_res.scalar_one_or_none()
            if u:
                user_info = {
                    "full_name": u.full_name,
                    "phone": u.phone,
                    "hospital_id_code": u.hospital_id_code,
                }
        items.append({
            "id": r.id,
            "status": r.status.value,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "phone": r.phone,
            "notes": r.notes,
            "patient": user_info,
            "created_at": r.created_at.isoformat(),
        })
    return items
