from fastapi import APIRouter

from money_tracker_backend.api.routers import auth

api_router = APIRouter()
api_router.include_router(auth.router)
