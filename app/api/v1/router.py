from fastapi import APIRouter
from app.api.v1.endpoints import auth, hospitals, users, mobile, ambulance

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(hospitals.router)
api_router.include_router(users.router)
api_router.include_router(mobile.router)
api_router.include_router(ambulance.router)