# from contextlib import asynccontextmanager
# from fastapi import FastAPI
# from fastapi.middleware.cors import CORSMiddleware
# from fastapi.staticfiles import StaticFiles
# import os

# from app.core.config import settings
# from app.api.v1.router import api_router
# from app.db.session import engine
# from app.db.base import Base


# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     # Startup: create tables (for development). Prefer Alembic in production.
#     async with engine.begin() as conn:
#         await conn.run_sync(Base.metadata.create_all)
#     yield
#     # Shutdown
#     await engine.dispose()


# app = FastAPI(
#     title=settings.APP_NAME,
#     version=settings.APP_VERSION,
#     description="""
# ## نظام إدارة المستشفيات - Hospital Management System Backend

# ### الميزات الرئيسية / Main Features
# - **Super Admin**: إنشاء المستشفيات والصيدليات
# - **Hospital Admin**: إدارة الأقسام، العيادات، الطوابق، الغرف، الكوادر
# - **Mobile (Flutter)**: مرضى، أطباء، سائقين، طوارئ، صيدليات، أدوار
# - **ID Prefixes**: a=admin, d=doctor, s=patient, o=officer, w=ward, p=pharmacy, r=driver
# - **Multi-account**: نفس رقم الهوية لحسابات مختلفة (مريض / طبيب / إداري)
# - **Maps & Live Location**: دعم المواقع النصية والإحداثيات
# - **Notifications & Queue System**
#     """,
#     openapi_url=f"{settings.API_V1_STR}/openapi.json",
#     docs_url="/docs",
#     redoc_url="/redoc",
#     lifespan=lifespan,
# )

# # CORS
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=settings.BACKEND_CORS_ORIGINS,
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# # Static uploads
# os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
# app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

# # API
# app.include_router(api_router, prefix=settings.API_V1_STR)


# @app.get("/")
# async def root():
#     return {
#         "app": settings.APP_NAME,
#         "version": settings.APP_VERSION,
#         "docs": "/docs",
#         "api": settings.API_V1_STR,
#         "status": "running",
#     }


# @app.get("/health")
# async def health():
#     return {"status": "ok"}

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.exceptions import ResponseValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import os

from app.core.config import settings
from app.api.v1.router import api_router
from app.db.session import engine
from app.db.base import Base


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create tables (for development). Prefer Alembic in production.
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    # Shutdown
    await engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="""
## نظام إدارة المستشفيات - Hospital Management System Backend

### الميزات الرئيسية / Main Features
- **Super Admin**: إنشاء المستشفيات والصيدليات
- **Hospital Admin**: إدارة الأقسام، العيادات، الطوابق، الغرف، الكوادر
- **Mobile (Flutter)**: مرضى، أطباء، سائقين، طوارئ، صيدليات، أدوار
- **ID Prefixes**: a=admin, d=doctor, s=patient, o=officer, w=ward, p=pharmacy, r=driver
- **Multi-account**: نفس رقم الهوية لحسابات مختلفة (مريض / طبيب / إداري)
- **Maps & Live Location**: دعم المواقع النصية والإحداثيات
- **Notifications & Queue System**
    """,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)


@app.exception_handler(ResponseValidationError)
async def response_validation_exception_handler(request: Request, exc: ResponseValidationError):
    errors = exc.errors()
    print("RESPONSE VALIDATION ERRORS:", errors)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Response validation error",
            "errors": errors,
        },
    )


# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static uploads
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

# API
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/")
async def root():
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "api": settings.API_V1_STR,
        "status": "running",
    }


@app.get("/health")
async def health():
    return {"status": "ok"}