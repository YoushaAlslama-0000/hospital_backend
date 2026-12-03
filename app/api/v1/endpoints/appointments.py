from typing import Annotated, List, Optional
from datetime import date, datetime, timezone, time
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from app.db.session import get_db
from app.models.user import User, UserRole
from app.models.patient import Patient
from app.models.appointment import Appointment, AppointmentStatus, QueueTicket
from app.models.staff import Doctor
from app.models.department import Clinic
from app.models.notification import Notification, NotificationType
from app.schemas.appointment import (
    AppointmentCreate, AppointmentUpdateStatus, AppointmentOut, QueueStatusOut
)
from app.schemas.common import MessageResponse
from app.api.v1.deps import get_current_user, require_roles

router = APIRouter(prefix="/appointments", tags=["Appointments & Queue"])


@router.post("", response_model=AppointmentOut, status_code=201)
async def create_appointment(
    data: AppointmentCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    # Resolve patient
    if current_user.role == UserRole.PATIENT:
        result = await db.execute(select(Patient).where(Patient.user_id == current_user.id))
        patient = result.scalar_one_or_none()
        if not patient:
            raise HTTPException(400, detail="Patient profile not found")
        patient_id = patient.id
    else:
        raise HTTPException(403, detail="Only patients can book via this endpoint. Use admin endpoints for others.")

    # Queue number for the day + clinic/dept
    filters = [Appointment.appointment_date == data.appointment_date]
    if data.clinic_id:
        filters.append(Appointment.clinic_id == data.clinic_id)
    if data.department_id:
        filters.append(Appointment.department_id == data.department_id)

    count_q = await db.execute(
        select(func.count(Appointment.id)).where(and_(*filters))
    )
    queue_num = (count_q.scalar() or 0) + 1

    # Estimated wait (simple: queue * expected duration)
    expected_minutes = 15
    if data.clinic_id:
        clinic_res = await db.execute(select(Clinic).where(Clinic.id == data.clinic_id))
        clinic = clinic_res.scalar_one_or_none()
        if clinic and clinic.expected_duration_minutes:
            expected_minutes = clinic.expected_duration_minutes

    appt = Appointment(
        patient_id=patient_id,
        doctor_id=data.doctor_id,
        clinic_id=data.clinic_id,
        department_id=data.department_id,
        appointment_date=data.appointment_date,
        appointment_time=data.appointment_time,
        status=AppointmentStatus.SCHEDULED,
        queue_number=queue_num,
        estimated_wait_minutes=queue_num * expected_minutes,
        notes=data.notes,
    )
    db.add(appt)
    await db.commit()
    await db.refresh(appt)

    # Notify patient
    notif = Notification(
        user_id=current_user.id,
        title_ar="تم حجز الموعد",
        title_en="Appointment Booked",
        body_ar=f"رقم الدور الخاص بك: {queue_num}",
        body_en=f"Your queue number: {queue_num}",
        type=NotificationType.APPOINTMENT,
        data={"appointment_id": appt.id, "queue_number": queue_num},
    )
    db.add(notif)
    await db.commit()

    return appt


@router.get("/my", response_model=List[AppointmentOut])
async def my_appointments(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.PATIENT))],
    status: Optional[str] = None,
    from_date: Optional[date] = None,
):
    result = await db.execute(select(Patient).where(Patient.user_id == current_user.id))
    patient = result.scalar_one_or_none()
    if not patient:
        return []

    query = select(Appointment).where(Appointment.patient_id == patient.id)
    if status:
        query = query.where(Appointment.status == status)
    if from_date:
        query = query.where(Appointment.appointment_date >= from_date)
    query = query.order_by(Appointment.appointment_date.desc(), Appointment.queue_number)
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/doctor/today", response_model=List[AppointmentOut])
async def doctor_today_appointments(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.DOCTOR, UserRole.ASSISTANT_DOCTOR))],
):
    result = await db.execute(select(Doctor).where(Doctor.user_id == current_user.id))
    doctor = result.scalar_one_or_none()
    if not doctor:
        raise HTTPException(400, detail="Doctor profile not found")

    today = date.today()
    result = await db.execute(
        select(Appointment)
        .where(
            and_(
                Appointment.doctor_id == doctor.id,
                Appointment.appointment_date == today,
            )
        )
        .order_by(Appointment.queue_number)
    )
    return result.scalars().all()


@router.patch("/{appointment_id}/status", response_model=AppointmentOut)
async def update_appointment_status(
    appointment_id: int,
    data: AppointmentUpdateStatus,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(
        UserRole.DOCTOR, UserRole.ASSISTANT_DOCTOR, UserRole.HOSPITAL_ADMIN, UserRole.OFFICER
    ))],
):
    result = await db.execute(select(Appointment).where(Appointment.id == appointment_id))
    appt = result.scalar_one_or_none()
    if not appt:
        raise HTTPException(404, detail="Appointment not found")

    try:
        appt.status = AppointmentStatus(data.status)
    except ValueError:
        raise HTTPException(400, detail="Invalid status")

    if data.estimated_wait_minutes is not None:
        appt.estimated_wait_minutes = data.estimated_wait_minutes

    await db.commit()
    await db.refresh(appt)

    # Notify patient when called
    if appt.status == AppointmentStatus.IN_PROGRESS:
        patient_res = await db.execute(select(Patient).where(Patient.id == appt.patient_id))
        patient = patient_res.scalar_one_or_none()
        if patient:
            notif = Notification(
                user_id=patient.user_id,
                title_ar="حان دورك",
                title_en="It's your turn",
                body_ar=f"رقم الدور {appt.queue_number} - يرجى التوجه للعيادة",
                body_en=f"Queue #{appt.queue_number} - Please proceed",
                type=NotificationType.QUEUE,
                data={"appointment_id": appt.id, "queue_number": appt.queue_number},
            )
            db.add(notif)
            await db.commit()

    return appt


@router.get("/queue/status", response_model=QueueStatusOut)
async def queue_status(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    clinic_id: Optional[int] = None,
    department_id: Optional[int] = None,
):
    today = date.today()
    filters = [
        Appointment.appointment_date == today,
        Appointment.status.in_([
            AppointmentStatus.SCHEDULED,
            AppointmentStatus.WAITING,
            AppointmentStatus.IN_PROGRESS,
        ]),
    ]
    if clinic_id:
        filters.append(Appointment.clinic_id == clinic_id)
    if department_id:
        filters.append(Appointment.department_id == department_id)

    result = await db.execute(
        select(Appointment).where(and_(*filters)).order_by(Appointment.queue_number)
    )
    tickets = result.scalars().all()

    current = next((t for t in tickets if t.status == AppointmentStatus.IN_PROGRESS), None)
    current_serving = current.queue_number if current else (tickets[0].queue_number - 1 if tickets else 0)

    my_queue = None
    estimated = None
    if current_user.role == UserRole.PATIENT:
        patient_res = await db.execute(select(Patient).where(Patient.user_id == current_user.id))
        patient = patient_res.scalar_one_or_none()
        if patient:
            my_appt = next((t for t in tickets if t.patient_id == patient.id), None)
            if my_appt:
                my_queue = my_appt.queue_number
                estimated = my_appt.estimated_wait_minutes

    return QueueStatusOut(
        clinic_id=clinic_id,
        department_id=department_id,
        current_serving=current_serving or 0,
        total_waiting=len(tickets),
        my_queue_number=my_queue,
        estimated_wait_minutes=estimated,
    )


@router.get("/admin/list", response_model=List[AppointmentOut])
async def admin_list_appointments(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(
        UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.OFFICER
    ))],
    clinic_id: Optional[int] = None,
    doctor_id: Optional[int] = None,
    day: Optional[date] = None,
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
):
    query = select(Appointment)
    if clinic_id:
        query = query.where(Appointment.clinic_id == clinic_id)
    if doctor_id:
        query = query.where(Appointment.doctor_id == doctor_id)
    if day:
        query = query.where(Appointment.appointment_date == day)
    if status:
        query = query.where(Appointment.status == status)
    query = query.order_by(Appointment.appointment_date.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()