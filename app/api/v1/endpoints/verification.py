from typing import Annotated, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import os
import uuid
from app.db.session import get_db
from app.models.user import User, VerificationStatus
from app.core.config import settings
from app.schemas.common import MessageResponse
from app.api.v1.deps import get_current_user, require_roles
from app.models.user import UserRole

router = APIRouter(prefix="/verification", tags=["Account Verification"])


@router.post("/submit", response_model=MessageResponse)
async def submit_verification(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    method: str = Form(...),  # identity | face
    identity_image: Optional[UploadFile] = File(None),
    face_image: Optional[UploadFile] = File(None),
):
    if method not in ("identity", "face"):
        raise HTTPException(400, detail="method must be 'identity' or 'face'")

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

    if method == "identity":
        if not identity_image:
            raise HTTPException(400, detail="identity_image required")
        ext = identity_image.filename.split(".")[-1] if identity_image.filename else "jpg"
        filename = f"identity_{current_user.id}_{uuid.uuid4().hex[:8]}.{ext}"
        path = os.path.join(settings.UPLOAD_DIR, filename)
        content = await identity_image.read()
        with open(path, "wb") as f:
            f.write(content)
        current_user.identity_image = f"/uploads/{filename}"
        current_user.verification_method = "identity"
    else:
        if not face_image:
            raise HTTPException(400, detail="face_image required")
        ext = face_image.filename.split(".")[-1] if face_image.filename else "jpg"
        filename = f"face_{current_user.id}_{uuid.uuid4().hex[:8]}.{ext}"
        path = os.path.join(settings.UPLOAD_DIR, filename)
        content = await face_image.read()
        with open(path, "wb") as f:
            f.write(content)
        current_user.profile_image = f"/uploads/{filename}"
        current_user.verification_method = "face"

    current_user.verification_status = VerificationStatus.PENDING
    await db.commit()

    return MessageResponse(
        message="Verification submitted, pending review",
        message_ar="تم إرسال طلب التوثيق وهو قيد المراجعة",
    )


@router.post("/{user_id}/review", response_model=MessageResponse)
async def review_verification(
    user_id: int,
    approve: bool,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(
        UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN
    ))],
    rejection_reason: Optional[str] = None,
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(404, detail="User not found")

    if approve:
        user.verification_status = VerificationStatus.VERIFIED
    else:
        user.verification_status = VerificationStatus.REJECTED

    await db.commit()
    return MessageResponse(
        message="Verified" if approve else "Rejected",
        message_ar="تم التوثيق" if approve else "تم الرفض",
    )


@router.get("/pending")
async def list_pending_verifications(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(
        UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN
    ))],
):
    result = await db.execute(
        select(User).where(User.verification_status == VerificationStatus.PENDING)
    )
    users = result.scalars().all()
    return [
        {
            "id": u.id,
            "hospital_id_code": u.hospital_id_code,
            "full_name": u.full_name,
            "verification_method": u.verification_method,
            "identity_image": u.identity_image,
            "profile_image": u.profile_image,
            "role": u.role.value,
        }
        for u in users
    ]