"""
التنظيم المركزي والفرعي + عرض بيانات الطوابق
"""
from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from app.db.session import get_db
from app.models.user import User, UserRole
from app.models.department import Floor, Room, Bed, Department, Clinic, RoomType
from app.models.staff import Doctor
from app.models.patient import Patient
from app.models.appointment import Appointment, AppointmentStatus
from app.api.v1.deps import get_current_user, require_roles
from datetime import date

router = APIRouter(prefix="/organization", tags=["Organization & Floors"])


@router.get("/floors/{floor_id}/overview")
async def floor_overview(
    floor_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(
        UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.OFFICER
    ))],
):
    """عرض شامل لبيانات طابق واحد (التنظيم الفرعي)"""
    floor_res = await db.execute(select(Floor).where(Floor.id == floor_id))
    floor = floor_res.scalar_one_or_none()
    if not floor:
        raise HTTPException(404, detail="Floor not found")

    rooms_res = await db.execute(select(Room).where(Room.floor_id == floor_id))
    rooms = rooms_res.scalars().all()

    rooms_data = []
    total_beds = 0
    occupied_beds = 0
    for room in rooms:
        beds_res = await db.execute(select(Bed).where(Bed.room_id == room.id))
        beds = beds_res.scalars().all()
        total_beds += len(beds)
        occupied_beds += sum(1 for b in beds if b.is_occupied)
        rooms_data.append({
            "id": room.id,
            "room_number": room.room_number,
            "name_ar": room.name_ar,
            "room_type": room.room_type.value,
            "is_occupied": room.is_occupied,
            "capacity": room.capacity,
            "beds": [
                {
                    "id": b.id,
                    "bed_number": b.bed_number,
                    "is_occupied": b.is_occupied,
                    "patient_id": b.patient_id,
                }
                for b in beds
            ],
        })

    depts_res = await db.execute(select(Department).where(Department.floor_id == floor_id))
    clinics_res = await db.execute(select(Clinic).where(Clinic.floor_id == floor_id))

    return {
        "floor": {
            "id": floor.id,
            "number": floor.number,
            "name_ar": floor.name_ar,
            "name_en": floor.name_en,
            "max_admin_staff": floor.max_admin_staff,
            "max_doctors": floor.max_doctors,
        },
        "rooms": rooms_data,
        "stats": {
            "total_rooms": len(rooms),
            "total_beds": total_beds,
            "occupied_beds": occupied_beds,
            "available_beds": total_beds - occupied_beds,
        },
        "departments": [
            {"id": d.id, "name_ar": d.name_ar, "is_active": d.is_active}
            for d in depts_res.scalars().all()
        ],
        "clinics": [
            {"id": c.id, "name_ar": c.name_ar, "specialty": c.specialty}
            for c in clinics_res.scalars().all()
        ],
    }


@router.get("/hospital/{hospital_id}/central")
async def central_organization(
    hospital_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(
        UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.OFFICER
    ))],
):
    """التنظيم المركزي: ملخص كل الطوابق + إحصائيات عامة"""
    floors_res = await db.execute(
        select(Floor).where(Floor.hospital_id == hospital_id).order_by(Floor.number)
    )
    floors = floors_res.scalars().all()

    floors_summary = []
    for floor in floors:
        rooms_count = await db.execute(
            select(func.count(Room.id)).where(Room.floor_id == floor.id)
        )
        beds_total = await db.execute(
            select(func.count(Bed.id))
            .join(Room, Bed.room_id == Room.id)
            .where(Room.floor_id == floor.id)
        )
        beds_occ = await db.execute(
            select(func.count(Bed.id))
            .join(Room, Bed.room_id == Room.id)
            .where(Room.floor_id == floor.id, Bed.is_occupied == True)
        )
        floors_summary.append({
            "id": floor.id,
            "number": floor.number,
            "name_ar": floor.name_ar,
            "rooms_count": rooms_count.scalar() or 0,
            "beds_total": beds_total.scalar() or 0,
            "beds_occupied": beds_occ.scalar() or 0,
        })

    # Staff counts
    doctors_count = await db.execute(
        select(func.count(User.id)).where(
            User.hospital_id == hospital_id,
            User.role.in_([UserRole.DOCTOR, UserRole.ASSISTANT_DOCTOR]),
        )
    )
    officers_count = await db.execute(
        select(func.count(User.id)).where(
            User.hospital_id == hospital_id,
            User.role == UserRole.OFFICER,
        )
    )
    patients_admitted = await db.execute(
        select(func.count(Patient.id))
        .join(User, Patient.user_id == User.id)
        .where(User.hospital_id == hospital_id, Patient.is_admitted == True)
    )

    today = date.today()
    today_appts = await db.execute(
        select(func.count(Appointment.id))
        .join(Patient, Appointment.patient_id == Patient.id)
        .join(User, Patient.user_id == User.id)
        .where(User.hospital_id == hospital_id, Appointment.appointment_date == today)
    )

    return {
        "hospital_id": hospital_id,
        "floors": floors_summary,
        "stats": {
            "doctors": doctors_count.scalar() or 0,
            "officers": officers_count.scalar() or 0,
            "admitted_patients": patients_admitted.scalar() or 0,
            "today_appointments": today_appts.scalar() or 0,
        },
    }


@router.post("/beds/{bed_id}/assign")
async def assign_bed(
    bed_id: int,
    patient_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(
        UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.OFFICER
    ))],
):
    bed_res = await db.execute(select(Bed).where(Bed.id == bed_id))
    bed = bed_res.scalar_one_or_none()
    if not bed:
        raise HTTPException(404, detail="Bed not found")
    if bed.is_occupied:
        raise HTTPException(400, detail="Bed already occupied")

    patient_res = await db.execute(select(Patient).where(Patient.id == patient_id))
    patient = patient_res.scalar_one_or_none()
    if not patient:
        raise HTTPException(404, detail="Patient not found")

    bed.is_occupied = True
    bed.patient_id = patient_id
    patient.is_admitted = True
    from datetime import date as dt_date
    patient.admission_date = dt_date.today()

    # mark room occupied if all beds full (simple check)
    room_res = await db.execute(select(Room).where(Room.id == bed.room_id))
    room = room_res.scalar_one()
    beds_in_room = await db.execute(select(Bed).where(Bed.room_id == room.id))
    beds = beds_in_room.scalars().all()
    if all(b.is_occupied or b.id == bed.id for b in beds):
        room.is_occupied = True

    await db.commit()
    return {"message": "Bed assigned", "bed_id": bed_id, "patient_id": patient_id}


@router.post("/beds/{bed_id}/release")
async def release_bed(
    bed_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(
        UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.OFFICER
    ))],
):
    bed_res = await db.execute(select(Bed).where(Bed.id == bed_id))
    bed = bed_res.scalar_one_or_none()
    if not bed:
        raise HTTPException(404, detail="Bed not found")

    if bed.patient_id:
        patient_res = await db.execute(select(Patient).where(Patient.id == bed.patient_id))
        patient = patient_res.scalar_one_or_none()
        if patient:
            patient.is_admitted = False

    bed.is_occupied = False
    bed.patient_id = None

    room_res = await db.execute(select(Room).where(Room.id == bed.room_id))
    room = room_res.scalar_one()
    room.is_occupied = False

    await db.commit()
    return {"message": "Bed released", "bed_id": bed_id}