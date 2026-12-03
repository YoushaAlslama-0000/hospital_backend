from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.db.session import get_db
from app.models.user import User, UserRole
from app.models.permission import Permission, RolePermission
from app.api.v1.deps import get_current_user, require_roles
from pydantic import BaseModel, ConfigDict

router = APIRouter(prefix="/permissions", tags=["Permissions"])


class PermissionCreate(BaseModel):
    code: str
    name_ar: str
    name_en: Optional[str] = None
    description: Optional[str] = None
    module: Optional[str] = None


class PermissionOut(BaseModel):
    id: int
    code: str
    name_ar: str
    name_en: Optional[str] = None
    module: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class RolePermissionAssign(BaseModel):
    role: str
    permission_id: int
    hospital_id: Optional[int] = None


# Default permissions seed helper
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
    ("report.view", "عرض التقارير", "View Reports", "dashboard"),
]


@router.post("/seed")
async def seed_permissions(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.SUPER_ADMIN))],
):
    from app.schemas.common import MessageResponse
    created = 0
    for code, name_ar, name_en, module in DEFAULT_PERMISSIONS:
        existing = await db.execute(select(Permission).where(Permission.code == code))
        if not existing.scalar_one_or_none():
            db.add(Permission(code=code, name_ar=name_ar, name_en=name_en, module=module))
            created += 1
    await db.commit()
    return MessageResponse(message=f"Seeded {created} permissions", message_ar=f"تم إضافة {created} صلاحية")


@router.post("", response_model=PermissionOut, status_code=201)
async def create_permission(
    data: PermissionCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.SUPER_ADMIN))],
):
    existing = await db.execute(select(Permission).where(Permission.code == data.code))
    if existing.scalar_one_or_none():
        raise HTTPException(400, detail="Permission code already exists")
    perm = Permission(**data.model_dump())
    db.add(perm)
    await db.commit()
    await db.refresh(perm)
    return perm


@router.get("", response_model=List[PermissionOut])
async def list_permissions(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(select(Permission))
    return result.scalars().all()


@router.post("/assign")
async def assign_permission(
    data: RolePermissionAssign,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(
        UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN
    ))],
):
    # Check permission exists
    perm = await db.execute(select(Permission).where(Permission.id == data.permission_id))
    if not perm.scalar_one_or_none():
        raise HTTPException(404, detail="Permission not found")

    existing = await db.execute(
        select(RolePermission).where(
            RolePermission.role == data.role,
            RolePermission.permission_id == data.permission_id,
            RolePermission.hospital_id == data.hospital_id,
        )
    )
    if existing.scalar_one_or_none():
        return {"message": "Already assigned"}

    rp = RolePermission(
        role=data.role,
        permission_id=data.permission_id,
        hospital_id=data.hospital_id,
    )
    db.add(rp)
    await db.commit()
    return {"message": "Permission assigned", "role": data.role, "permission_id": data.permission_id}


@router.get("/role/{role}")
async def get_role_permissions(
    role: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    hospital_id: Optional[int] = None,
):
    query = (
        select(Permission)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .where(RolePermission.role == role)
    )
    if hospital_id is not None:
        query = query.where(
            (RolePermission.hospital_id == hospital_id) | (RolePermission.hospital_id.is_(None))
        )
    result = await db.execute(query)
    return result.scalars().all()