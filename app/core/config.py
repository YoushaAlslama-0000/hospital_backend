# from typing import List, Optional
# from pydantic_settings import BaseSettings
# from pydantic import AnyHttpUrl, field_validator
# import secrets


# class Settings(BaseSettings):
#     APP_NAME: str = "Hospital Management System"
#     APP_VERSION: str = "1.0.0"
#     DEBUG: bool = True
#     ENVIRONMENT: str = "development"
#     API_V1_STR: str = "/api/v1"

#     # Database
#     DATABASE_URL: str = "postgresql+asyncpg://hospital_user:hospital_pass@localhost:5432/hospital_db"
#     DATABASE_URL_SYNC: str = "postgresql://hospital_user:hospital_pass@localhost:5432/hospital_db"

#     # Security
#     SECRET_KEY: str = secrets.token_urlsafe(32)
#     ALGORITHM: str = "HS256"
#     ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
#     REFRESH_TOKEN_EXPIRE_DAYS: int = 7

#     # CORS
#     BACKEND_CORS_ORIGINS: List[str] = [
#         "http://localhost:3000",
#         "http://localhost:8080",
#         "http://127.0.0.1:3000",
#         "http://localhost:5173",
#     ]

#     # Redis
#     REDIS_URL: str = "redis://localhost:6379/0"

#     # Uploads
#     UPLOAD_DIR: str = "./uploads"
#     MAX_UPLOAD_SIZE: int = 10 * 1024 * 1024  # 10MB

#     # Default
#     DEFAULT_COUNTRY: str = "Syria"

#     # ID Prefixes
#     PREFIX_ADMIN: str = "a"
#     PREFIX_DOCTOR: str = "d"
#     PREFIX_PATIENT: str = "s"
#     PREFIX_OFFICER: str = "o"
#     PREFIX_WARD: str = "w"
#     PREFIX_PHARMACY: str = "p"
#     PREFIX_DRIVER: str = "r"  # ambulance driver

#     class Config:
#         env_file = ".env"
#         case_sensitive = True


# settings = Settings()


from typing import List
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import model_validator
import secrets


def _normalize_db_urls(raw_url: str) -> tuple[str, str, bool]:
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]

    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower()
    is_neon = "neon.tech" in host

    query_params = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in {"sslmode", "channel_binding"}
    ]

    # Async URL for SQLAlchemy + asyncpg
    async_scheme = "postgresql+asyncpg"
    async_query = urlencode(query_params)
    async_url = urlunsplit(
        (parsed.scheme and async_scheme, parsed.netloc, parsed.path, async_query, parsed.fragment)
    )

    # Sync URL for Alembic / sync engine
    sync_params = list(query_params)
    if is_neon and not any(k.lower() == "sslmode" for k, _ in sync_params):
        sync_params.append(("sslmode", "require"))
    sync_query = urlencode(sync_params)
    sync_url = urlunsplit(
        (parsed.scheme and "postgresql", parsed.netloc, parsed.path, sync_query, parsed.fragment)
    )

    return async_url, sync_url, is_neon


class Settings(BaseSettings):
    APP_NAME: str = "Hospital Management System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    ENVIRONMENT: str = "development"
    API_V1_STR: str = "/api/v1"

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://hospital_user:hospital_pass@localhost:5432/hospital_db"
    DATABASE_URL_SYNC: str = "postgresql://hospital_user:hospital_pass@localhost:5432/hospital_db"
    DB_SSL: bool = False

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

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True, extra="ignore")

    @model_validator(mode="after")
    def configure_database_urls(self) -> "Settings":
        async_url, sync_url, is_neon = _normalize_db_urls(self.DATABASE_URL)
        self.DATABASE_URL = async_url
        self.DATABASE_URL_SYNC = sync_url
        if is_neon:
            self.DB_SSL = True
        return self


settings = Settings()