from typing import List, Optional
from pydantic_settings import BaseSettings
from pydantic import AnyHttpUrl, field_validator
import secrets


class Settings(BaseSettings):
    APP_NAME: str = "Hospital Management System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    ENVIRONMENT: str = "development"
    API_V1_STR: str = "/api/v1"

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://hospital_user:hospital_pass@localhost:5432/hospital_db"
    DATABASE_URL_SYNC: str = "postgresql://hospital_user:hospital_pass@localhost:5432/hospital_db"

    # Security
    SECRET_KEY: str = secrets.token_urlsafe(32)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # CORS
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:8080",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
    ]

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Uploads
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_SIZE: int = 10 * 1024 * 1024  # 10MB

    # Default
    DEFAULT_COUNTRY: str = "Syria"

    # ID Prefixes
    PREFIX_ADMIN: str = "a"
    PREFIX_DOCTOR: str = "d"
    PREFIX_PATIENT: str = "s"
    PREFIX_OFFICER: str = "o"
    PREFIX_WARD: str = "w"
    PREFIX_PHARMACY: str = "p"
    PREFIX_DRIVER: str = "r"  # ambulance driver

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()