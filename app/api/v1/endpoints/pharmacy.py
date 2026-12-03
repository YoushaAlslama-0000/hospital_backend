from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, and_
from app.db.session import get_db
from app.models.user import User, UserRole, AccountType
from app.models.pharmacy import (
    Pharmacy, Medicine, MedicineCategory, MedicineOrder, MedicineOrderStatus
)
from app.models.common import Address
from app.models.patient import Patient
from app.schemas.pharmacy import (
    PharmacyCreate, PharmacyUpdate, PharmacyOut,
    MedicineCreate, MedicineUpdate, MedicineOut,
    MedicineCategoryCreate, MedicineCategoryOut,
    MedicineOrderOut, MedicineOrderAction,
)
from app.schemas.common import MessageResponse
from app.api.v1.deps import get_current_user, require_roles
from app.core.security import get_password_hash
from app.utils.id_generator import generate_hospital_id
from app.models.common import Barcode
from app.models.user import VerificationStatus

router = APIRouter(prefix="/pharmacies", tags=["Pharmacies"])


# ---------- Pharmacy CRUD (Dashboard + Pharmacist) ----------
@router.post("", response_model=PharmacyOut, status_code=201)
async def create_pharmacy(
    data: PharmacyCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(
        UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.PHARMACIST
    ))],
):
    address = None
    if data.address:
        address = Address(**data.address.model_dump())
        db.add(address)
        await db.flush()

    owner_id = current_user.id
    if current_user.role == UserRole.PHARMACIST:
        # check if already has pharmacy
        existing = await db.execute(
            select(Pharmacy).where(Pharmacy.owner_id == current_user.id)
        )
        if existing.scalar_one_or_none():
            raise HTTPException(400, detail="Pharmacist already has a pharmacy")

    pharmacy = Pharmacy(
        name_ar=data.name_ar,
        name_en=data.name_en,
        phone=data.phone or current_user.phone,
        hospital_id=data.hospital_id,
        owner_id=owner_id,
        open_time=data.open_time,
        close_time=data.close_time,
        latitude=data.latitude,
        longitude=data.longitude,
        address_id=address.id if address else None,
        is_open=True,
    )
    db.add(pharmacy)
    await db.commit()
    await db.refresh(pharmacy)
    return pharmacy


@router.get("", response_model=List[PharmacyOut])
async def list_pharmacies(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    hospital_id: Optional[int] = None,
    open_only: bool = False,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
):
    query = select(Pharmacy)
    if hospital_id:
        query = query.where(Pharmacy.hospital_id == hospital_id)
    if open_only:
        query = query.where(Pharmacy.is_open == True)
    result = await db.execute(query)
    items = list(result.scalars().all())

    if lat is not None and lng is not None:
        def dist(p):
            if p.latitude is None or p.longitude is None:
                return 999999.0
            return abs(p.latitude - lat) + abs(p.longitude - lng)
        items.sort(key=dist)
    return items


@router.get("/my", response_model=PharmacyOut)
async def my_pharmacy(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.PHARMACIST))],
):
    result = await db.execute(select(Pharmacy).where(Pharmacy.owner_id == current_user.id))
    pharmacy = result.scalar_one_or_none()
    if not pharmacy:
        raise HTTPException(404, detail="Pharmacy not found")
    return pharmacy


@router.patch("/{pharmacy_id}", response_model=PharmacyOut)
async def update_pharmacy(
    pharmacy_id: int,
    data: PharmacyUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(select(Pharmacy).where(Pharmacy.id == pharmacy_id))
    pharmacy = result.scalar_one_or_none()
    if not pharmacy:
        raise HTTPException(404, detail="Pharmacy not found")

    if current_user.role not in (UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN):
        if pharmacy.owner_id != current_user.id:
            raise HTTPException(403, detail="Not allowed")

    update_data = data.model_dump(exclude_unset=True, exclude={"address"})
    for k, v in update_data.items():
        setattr(pharmacy, k, v)

    if data.address:
        if pharmacy.address_id:
            addr_res = await db.execute(select(Address).where(Address.id == pharmacy.address_id))
            addr = addr_res.scalar_one_or_none()
            if addr:
                for k, v in data.address.model_dump(exclude_unset=True).items():
                    setattr(addr, k, v)
        else:
            addr = Address(**data.address.model_dump())
            db.add(addr)
            await db.flush()
            pharmacy.address_id = addr.id

    await db.commit()
    await db.refresh(pharmacy)
    return pharmacy


# ---------- Medicine Categories ----------
@router.post("/categories", response_model=MedicineCategoryOut, status_code=201)
async def create_category(
    data: MedicineCategoryCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(
        UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN, UserRole.PHARMACIST
    ))],
):
    cat = MedicineCategory(**data.model_dump())
    db.add(cat)
    await db.commit()
    await db.refresh(cat)
    return cat


@router.get("/categories", response_model=List[MedicineCategoryOut])
async def list_categories(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(select(MedicineCategory))
    return result.scalars().all()


# ---------- Medicines ----------
@router.post("/{pharmacy_id}/medicines", response_model=MedicineOut, status_code=201)
async def add_medicine(
    pharmacy_id: int,
    data: MedicineCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(select(Pharmacy).where(Pharmacy.id == pharmacy_id))
    pharmacy = result.scalar_one_or_none()
    if not pharmacy:
        raise HTTPException(404, detail="Pharmacy not found")
    if current_user.role not in (UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN):
        if pharmacy.owner_id != current_user.id:
            raise HTTPException(403, detail="Not allowed")

    med = Medicine(pharmacy_id=pharmacy_id, **data.model_dump())
    db.add(med)
    await db.commit()
    await db.refresh(med)
    return med


@router.get("/{pharmacy_id}/medicines", response_model=List[MedicineOut])
async def list_medicines(
    pharmacy_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    q: Optional[str] = None,
    available_only: bool = True,
):
    query = select(Medicine).where(Medicine.pharmacy_id == pharmacy_id)
    if available_only:
        query = query.where(Medicine.is_available == True)
    if q:
        query = query.where(
            or_(
                Medicine.name_ar.ilike(f"%{q}%"),
                Medicine.name_en.ilike(f"%{q}%"),
                Medicine.scientific_name.ilike(f"%{q}%"),
            )
        )
    result = await db.execute(query)
    return result.scalars().all()


@router.patch("/medicines/{medicine_id}", response_model=MedicineOut)
async def update_medicine(
    medicine_id: int,
    data: MedicineUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(select(Medicine).where(Medicine.id == medicine_id))
    med = result.scalar_one_or_none()
    if not med:
        raise HTTPException(404, detail="Medicine not found")

    pharmacy = await db.execute(select(Pharmacy).where(Pharmacy.id == med.pharmacy_id))
    pharmacy = pharmacy.scalar_one()
    if current_user.role not in (UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN):
        if pharmacy.owner_id != current_user.id:
            raise HTTPException(403, detail="Not allowed")

    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(med, k, v)
    await db.commit()
    await db.refresh(med)
    return med


@router.delete("/medicines/{medicine_id}", response_model=MessageResponse)
async def delete_medicine(
    medicine_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(select(Medicine).where(Medicine.id == medicine_id))
    med = result.scalar_one_or_none()
    if not med:
        raise HTTPException(404, detail="Medicine not found")
    await db.delete(med)
    await db.commit()
    return MessageResponse(message="Deleted", message_ar="تم الحذف")


# ---------- Search medicine across all pharmacies ----------
@router.get("/search/medicine")
async def search_medicine_nearby(
    q: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    open_only: bool = True,
):
    """Search for a medicine and return pharmacies that have it, sorted by distance"""
    query = (
        select(Medicine, Pharmacy)
        .join(Pharmacy, Medicine.pharmacy_id == Pharmacy.id)
        .where(
            and_(
                Medicine.is_available == True,
                Medicine.quantity > 0,
                or_(
                    Medicine.name_ar.ilike(f"%{q}%"),
                    Medicine.name_en.ilike(f"%{q}%"),
                    Medicine.scientific_name.ilike(f"%{q}%"),
                ),
            )
        )
    )
    if open_only:
        query = query.where(Pharmacy.is_open == True)

    result = await db.execute(query)
    rows = result.all()

    items = []
    for med, pharmacy in rows:
        items.append({
            "medicine_id": med.id,
            "name_ar": med.name_ar,
            "name_en": med.name_en,
            "quantity": med.quantity,
            "unit_price": med.unit_price,
            "requires_prescription": med.requires_prescription,
            "pharmacy": {
                "id": pharmacy.id,
                "name_ar": pharmacy.name_ar,
                "phone": pharmacy.phone,
                "is_open": pharmacy.is_open,
                "latitude": pharmacy.latitude,
                "longitude": pharmacy.longitude,
            },
        })

    if lat is not None and lng is not None:
        def dist(item):
            p = item["pharmacy"]
            if p["latitude"] is None:
                return 999999.0
            return abs(p["latitude"] - lat) + abs(p["longitude"] - lng)
        items.sort(key=dist)

    return items


# ---------- Orders (Pharmacist Dashboard) ----------
@router.get("/{pharmacy_id}/orders", response_model=List[MedicineOrderOut])
async def list_orders(
    pharmacy_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    status: Optional[str] = None,
):
    result = await db.execute(select(Pharmacy).where(Pharmacy.id == pharmacy_id))
    pharmacy = result.scalar_one_or_none()
    if not pharmacy:
        raise HTTPException(404, detail="Pharmacy not found")
    if current_user.role not in (UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN):
        if pharmacy.owner_id != current_user.id:
            raise HTTPException(403, detail="Not allowed")

    query = select(MedicineOrder).where(MedicineOrder.pharmacy_id == pharmacy_id)
    if status:
        query = query.where(MedicineOrder.status == status)
    query = query.order_by(MedicineOrder.created_at.desc())
    result = await db.execute(query)
    return result.scalars().all()


@router.patch("/orders/{order_id}", response_model=MedicineOrderOut)
async def update_order_status(
    order_id: int,
    data: MedicineOrderAction,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(select(MedicineOrder).where(MedicineOrder.id == order_id))
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(404, detail="Order not found")

    pharmacy = await db.execute(select(Pharmacy).where(Pharmacy.id == order.pharmacy_id))
    pharmacy = pharmacy.scalar_one()
    if current_user.role not in (UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN):
        if pharmacy.owner_id != current_user.id:
            raise HTTPException(403, detail="Not allowed")

    try:
        new_status = MedicineOrderStatus(data.status)
    except ValueError:
        raise HTTPException(400, detail="Invalid status")

    order.status = new_status
    if data.rejection_reason:
        order.rejection_reason = data.rejection_reason

    # decrease quantity if accepted/ready
    if new_status in (MedicineOrderStatus.ACCEPTED, MedicineOrderStatus.READY):
        med_res = await db.execute(select(Medicine).where(Medicine.id == order.medicine_id))
        med = med_res.scalar_one_or_none()
        if med and med.quantity >= order.quantity:
            med.quantity -= order.quantity
            if med.quantity <= 0:
                med.is_available = False

    await db.commit()
    await db.refresh(order)
    return order