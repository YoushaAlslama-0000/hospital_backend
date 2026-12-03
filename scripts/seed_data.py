"""
Seed initial data for development/demo.
Run: python -m scripts.seed_data
"""
import asyncio
from datetime import time, date
from sqlalchemy import select
from app.db.session import AsyncSessionLocal
from app.models.user import User, UserRole, AccountType, VerificationStatus
from app.models.hospital import Hospital
from app.models.common import Address, Barcode
from app.models.department import Department, Clinic, Floor, Room, Bed, RoomType
from app.models.staff import Doctor, DoctorSpecialty
from app.models.patient import Patient
from app.models.pharmacy import Pharmacy, Medicine, MedicineCategory
from app.models.permission import Permission
from app.models.ambulance import Ambulance, AmbulanceStatus
from app.core.security import get_password_hash
from app.utils.id_generator import generate_hospital_id


async def seed():
    async with AsyncSessionLocal() as db:
        # ---------- Super Admin ----------
        result = await db.execute(select(User).where(User.role == UserRole.SUPER_ADMIN))
        if not result.scalar_one_or_none():
            code = await generate_hospital_id(db, "super_admin")
            admin = User(
                hospital_id_code=code,
                national_id="00000001",
                phone="0900000001",
                password_hash=get_password_hash("Admin@123456"),
                first_name="Super",
                last_name="Admin",
                role=UserRole.SUPER_ADMIN,
                account_type=AccountType.ADMIN,
                is_superuser=True,
                is_active=True,
                verification_status=VerificationStatus.VERIFIED,
            )
            db.add(admin)
            await db.flush()
            db.add(Barcode(code=code, user_id=admin.id))
            print(f"[OK] Super Admin: {code} / Admin@123456")
        else:
            print("[SKIP] Super Admin exists")

        # ---------- Hospital ----------
        result = await db.execute(select(Hospital).where(Hospital.code == "DAM-01"))
        hospital = result.scalar_one_or_none()
        if not hospital:
            addr = Address(
                country="Syria", city="Damascus", region="Damascus",
                street="Mazzeh Highway", landmark="Near University",
                latitude=33.5138, longitude=36.2765,
            )
            db.add(addr)
            await db.flush()
            hospital = Hospital(
                name_ar="مستشفى دمشق التخصصي",
                name_en="Damascus Specialized Hospital",
                code="DAM-01",
                phone="0111234567",
                address_id=addr.id,
                is_active=True,
            )
            db.add(hospital)
            await db.flush()
            print(f"[OK] Hospital: {hospital.name_ar} (id={hospital.id})")
        else:
            print("[SKIP] Hospital exists")

        # ---------- Hospital Admin ----------
        result = await db.execute(
            select(User).where(User.role == UserRole.HOSPITAL_ADMIN, User.hospital_id == hospital.id)
        )
        if not result.scalar_one_or_none():
            code = await generate_hospital_id(db, "hospital_admin")
            hadmin = User(
                hospital_id_code=code,
                national_id="00000002",
                phone="0900000002",
                password_hash=get_password_hash("Hospital@123"),
                first_name="مدير",
                last_name="المستشفى",
                role=UserRole.HOSPITAL_ADMIN,
                account_type=AccountType.ADMIN,
                hospital_id=hospital.id,
                is_active=True,
                verification_status=VerificationStatus.VERIFIED,
            )
            db.add(hadmin)
            await db.flush()
            db.add(Barcode(code=code, user_id=hadmin.id))
            print(f"[OK] Hospital Admin: {code} / Hospital@123")

        # ---------- Floors ----------
        for num, name in [(0, "الطابق الأرضي"), (1, "الطابق الأول"), (2, "الطابق الثاني")]:
            exists = await db.execute(
                select(Floor).where(Floor.hospital_id == hospital.id, Floor.number == num)
            )
            if not exists.scalar_one_or_none():
                floor = Floor(hospital_id=hospital.id, number=num, name_ar=name, max_doctors=20, max_admin_staff=10)
                db.add(floor)
        await db.flush()
        print("[OK] Floors")

        floors = (await db.execute(select(Floor).where(Floor.hospital_id == hospital.id))).scalars().all()
        floor0 = next(f for f in floors if f.number == 0)
        floor1 = next(f for f in floors if f.number == 1)

        # ---------- Departments ----------
        dept_names = [
            ("الاستقبال", "Reception"),
            ("التنظيم", "Organization"),
            ("الأشعة", "X-Ray"),
            ("الإسعاف", "Emergency"),
            ("المخبر", "Lab"),
            ("التخدير", "Anesthesia"),
            ("الرنين المغناطيسي", "MRI"),
            ("الطبقي المحوري", "CT"),
            ("غسيل الكلى", "Dialysis"),
        ]
        for name_ar, name_en in dept_names:
            exists = await db.execute(
                select(Department).where(Department.hospital_id == hospital.id, Department.name_ar == name_ar)
            )
            if not exists.scalar_one_or_none():
                db.add(Department(
                    hospital_id=hospital.id, name_ar=name_ar, name_en=name_en,
                    expected_duration_minutes=20, floor_id=floor0.id, is_active=True,
                ))
        await db.flush()
        print("[OK] Departments")

        # ---------- Clinics ----------
        clinic_names = [
            ("القلبية والأوعية", "Cardiology", "قلبية"),
            ("العظمية", "Orthopedics", "عظمية"),
            ("الصدرية", "Pulmonology", "صدرية"),
            ("البولية", "Urology", "بولية"),
            ("العصبية", "Neurology", "عصبية"),
            ("الأسنان والجراحة الفكية", "Dentistry", "أسنان"),
            ("النسائية", "Gynecology", "نسائية"),
            ("الأطفال", "Pediatrics", "أطفال"),
            ("الداخلية", "Internal Medicine", "داخلية"),
        ]
        for name_ar, name_en, spec in clinic_names:
            exists = await db.execute(
                select(Clinic).where(Clinic.hospital_id == hospital.id, Clinic.name_ar == name_ar)
            )
            if not exists.scalar_one_or_none():
                db.add(Clinic(
                    hospital_id=hospital.id, name_ar=name_ar, name_en=name_en,
                    specialty=spec, expected_duration_minutes=15, floor_id=floor1.id, is_active=True,
                ))
        await db.flush()
        print("[OK] Clinics")

        # ---------- Rooms & Beds ----------
        exists = await db.execute(select(Room).where(Room.floor_id == floor1.id).limit(1))
        if not exists.scalar_one_or_none():
            for i in range(1, 6):
                room = Room(
                    floor_id=floor1.id, room_number=f"1{i:02d}",
                    name_ar=f"غرفة إقامة {i}", room_type=RoomType.PATIENT_ROOM, capacity=2,
                )
                db.add(room)
                await db.flush()
                for b in range(1, 3):
                    db.add(Bed(room_id=room.id, bed_number=f"{b}"))
            # ICU
            icu = Room(
                floor_id=floor1.id, room_number="ICU-1",
                name_ar="عناية مشددة 1", room_type=RoomType.ICU, capacity=4,
            )
            db.add(icu)
            await db.flush()
            for b in range(1, 5):
                db.add(Bed(room_id=icu.id, bed_number=f"ICU-{b}"))
            print("[OK] Rooms & Beds")

        # ---------- Specialties ----------
        for name_ar, name_en in [("قلبية", "Cardiology"), ("عظمية", "Orthopedics"), ("أطفال", "Pediatrics")]:
            exists = await db.execute(select(DoctorSpecialty).where(DoctorSpecialty.name_ar == name_ar))
            if not exists.scalar_one_or_none():
                db.add(DoctorSpecialty(name_ar=name_ar, name_en=name_en))
        await db.flush()

        # ---------- Sample Doctor ----------
        result = await db.execute(select(User).where(User.role == UserRole.DOCTOR).limit(1))
        if not result.scalar_one_or_none():
            code = await generate_hospital_id(db, "doctor")
            doc_user = User(
                hospital_id_code=code, national_id="12345678", phone="0944111222",
                password_hash=get_password_hash("Doctor@123"),
                first_name="سامر", father_name="أحمد", last_name="الخالدي",
                role=UserRole.DOCTOR, account_type=AccountType.DOCTOR,
                hospital_id=hospital.id, is_active=True,
                verification_status=VerificationStatus.VERIFIED,
            )
            db.add(doc_user)
            await db.flush()
            db.add(Barcode(code=code, user_id=doc_user.id))
            spec = (await db.execute(select(DoctorSpecialty).limit(1))).scalar_one()
            clinic = (await db.execute(select(Clinic).where(Clinic.hospital_id == hospital.id).limit(1))).scalar_one()
            db.add(Doctor(user_id=doc_user.id, specialty_id=spec.id, clinic_id=clinic.id, is_available=True, years_of_experience=10))
            print(f"[OK] Doctor: {code} / Doctor@123")

        # ---------- Sample Patient ----------
        result = await db.execute(select(User).where(User.role == UserRole.PATIENT).limit(1))
        if not result.scalar_one_or_none():
            code = await generate_hospital_id(db, "patient")
            p_user = User(
                hospital_id_code=code, national_id="87654321", phone="0933111222",
                password_hash=get_password_hash("Patient@123"),
                first_name="ليلى", father_name="محمود", last_name="حسن",
                role=UserRole.PATIENT, account_type=AccountType.PATIENT,
                hospital_id=hospital.id, is_active=True,
                verification_status=VerificationStatus.VERIFIED,
            )
            db.add(p_user)
            await db.flush()
            db.add(Barcode(code=code, user_id=p_user.id))
            db.add(Patient(user_id=p_user.id, blood_type="A+"))
            print(f"[OK] Patient: {code} / Patient@123")

        # ---------- Pharmacy ----------
        result = await db.execute(select(Pharmacy).limit(1))
        if not result.scalar_one_or_none():
            code = await generate_hospital_id(db, "pharmacist")
            ph_user = User(
                hospital_id_code=code, national_id="11223344", phone="0955111222",
                password_hash=get_password_hash("Pharma@123"),
                first_name="رامي", last_name="صيدلي",
                role=UserRole.PHARMACIST, account_type=AccountType.PHARMACIST,
                hospital_id=hospital.id, is_active=True,
                verification_status=VerificationStatus.VERIFIED,
            )
            db.add(ph_user)
            await db.flush()
            db.add(Barcode(code=code, user_id=ph_user.id))
            ph_addr = Address(country="Syria", city="Damascus", street="Mazzeh", latitude=33.514, longitude=36.277)
            db.add(ph_addr)
            await db.flush()
            pharmacy = Pharmacy(
                name_ar="صيدلية الشفاء", name_en="Al-Shifa Pharmacy",
                phone="0119876543", owner_id=ph_user.id, hospital_id=hospital.id,
                is_open=True, open_time=time(8, 0), close_time=time(22, 0),
                latitude=33.514, longitude=36.277, address_id=ph_addr.id,
            )
            db.add(pharmacy)
            await db.flush()
            cat = MedicineCategory(name_ar="مسكنات", name_en="Painkillers")
            db.add(cat)
            await db.flush()
            for name, qty, price in [("باراسيتامول 500", 100, 500), ("إيبوبروفين 400", 50, 800), ("أموكسيسيلين 500", 30, 1500)]:
                db.add(Medicine(
                    pharmacy_id=pharmacy.id, category_id=cat.id,
                    name_ar=name, quantity=qty, unit_price=price, requires_prescription=False, is_available=True,
                ))
            print(f"[OK] Pharmacy + Medicines: {code} / Pharma@123")

        # ---------- Ambulance ----------
        result = await db.execute(select(Ambulance).limit(1))
        if not result.scalar_one_or_none():
            code = await generate_hospital_id(db, "driver")
            dr_user = User(
                hospital_id_code=code, national_id="55667788", phone="0966111222",
                password_hash=get_password_hash("Driver@123"),
                first_name="خالد", last_name="سائق",
                role=UserRole.DRIVER, account_type=AccountType.DRIVER,
                hospital_id=hospital.id, is_active=True,
                verification_status=VerificationStatus.VERIFIED,
            )
            db.add(dr_user)
            await db.flush()
            db.add(Barcode(code=code, user_id=dr_user.id))
            from app.models.staff import Driver
            driver = Driver(user_id=dr_user.id, is_available=True, license_number="DRV-001")
            db.add(driver)
            await db.flush()
            db.add(Ambulance(
                hospital_id=hospital.id, driver_id=driver.id,
                plate_number="دمشق 12345", model="Toyota Hiace",
                status=AmbulanceStatus.AVAILABLE, latitude=33.51, longitude=36.28,
            ))
            print(f"[OK] Driver + Ambulance: {code} / Driver@123")

        # ---------- Permissions ----------
        DEFAULT_PERMISSIONS = [
            ("hospital.create", "إنشاء مستشفى", "Create Hospital", "dashboard"),
            ("hospital.edit", "تعديل مستشفى", "Edit Hospital", "dashboard"),
            ("department.manage", "إدارة الأقسام", "Manage Departments", "dashboard"),
            ("clinic.manage", "إدارة العيادات", "Manage Clinics", "dashboard"),
            ("floor.manage", "إدارة الطوابق", "Manage Floors", "dashboard"),
            ("room.manage", "إدارة الغرف", "Manage Rooms", "dashboard"),
            ("staff.create", "إنشاء كوادر", "Create Staff", "dashboard"),
            ("staff.view", "عرض الكوادر", "View Staff", "dashboard"),
            ("patient.view", "عرض المرضى", "View Patients", "dashboard"),
            ("appointment.manage", "إدارة المواعيد", "Manage Appointments", "dashboard"),
            ("ambulance.manage", "إدارة الإسعاف", "Manage Ambulances", "dashboard"),
            ("pharmacy.manage", "إدارة الصيدلية", "Manage Pharmacy", "dashboard"),
            ("alarm.send", "إرسال إنذار", "Send Alarm", "dashboard"),
            ("verification.review", "مراجعة التوثيق", "Review Verification", "dashboard"),
            ("notification.send", "إرسال إشعارات", "Send Notifications", "dashboard"),
        ]
        for code, name_ar, name_en, module in DEFAULT_PERMISSIONS:
            exists = await db.execute(select(Permission).where(Permission.code == code))
            if not exists.scalar_one_or_none():
                db.add(Permission(code=code, name_ar=name_ar, name_en=name_en, module=module))
        print("[OK] Permissions")

        await db.commit()
        print("\n=== Seed completed successfully ===")


if __name__ == "__main__":
    asyncio.run(seed())
