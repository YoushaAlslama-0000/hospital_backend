"""
Create initial Super Admin.
Run after tables are created:

    python -m scripts.create_super_admin
"""
import asyncio
from sqlalchemy import select
from app.db.session import AsyncSessionLocal
from app.models.user import User, UserRole, AccountType, VerificationStatus
from app.core.security import get_password_hash
from app.utils.id_generator import generate_hospital_id
from app.models.common import Barcode


async def main():
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(User).where(User.role == UserRole.SUPER_ADMIN)
        )
        if result.scalar_one_or_none():
            print("Super admin already exists.")
            return

        code = await generate_hospital_id(db, "super_admin")
        user = User(
            hospital_id_code=code,
            national_id="00000000",
            phone="0900000000",
            password_hash=get_password_hash("Admin@123456"),
            first_name="Super",
            last_name="Admin",
            role=UserRole.SUPER_ADMIN,
            account_type=AccountType.ADMIN,
            is_superuser=True,
            is_active=True,
            verification_status=VerificationStatus.VERIFIED,
        )
        db.add(user)
        await db.flush()
        db.add(Barcode(code=code, user_id=user.id))
        await db.commit()
        print(f"Super Admin created successfully!")
        print(f"  hospital_id_code : {code}")
        print(f"  password         : Admin@123456")
        print(f"  Change password immediately in production.")


if __name__ == "__main__":
    asyncio.run(main())