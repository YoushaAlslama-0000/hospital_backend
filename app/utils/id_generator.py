"""
Generate hospital-specific IDs with prefixes:
a = administrative
d = doctor
s = sick/patient
o = officer
w = ward
p = pharmacy
r = driver (ambulance)
"""
import secrets
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.core.config import settings


PREFIX_MAP = {
    "super_admin": "a",
    "hospital_admin": "a",
    "doctor": "d",
    "assistant_doctor": "d",
    "patient": "s",
    "officer": "o",
    "ward": "w",
    "pharmacist": "p",
    "driver": "r",
    "staff": "o",
}


async def generate_hospital_id(
    session: AsyncSession,
    role: str,
    length: int = 10,
) -> str:
    """
    Generate unique hospital_id_code like: s0000123456 or d0000456789
    Format: {prefix}{zero-padded sequential or random}
    """
    prefix = PREFIX_MAP.get(role, "x")

    # Try sequential-ish with random fallback for uniqueness
    for _ in range(20):
        # 10-digit numeric part
        numeric = secrets.randbelow(10 ** length)
        code = f"{prefix}{numeric:0{length}d}"

        # Check uniqueness
        from app.models.user import User
        result = await session.execute(
            select(User).where(User.hospital_id_code == code)
        )
        if result.scalar_one_or_none() is None:
            return code

    # Extremely unlikely fallback
    return f"{prefix}{secrets.token_hex(5)}"


def get_prefix_for_role(role: str) -> str:
    return PREFIX_MAP.get(role, "x")