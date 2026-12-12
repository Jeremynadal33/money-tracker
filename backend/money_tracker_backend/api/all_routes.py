from fastapi import APIRouter

from money_tracker_backend.api.routers import (
    admin,
    auth,
    contracts,
    portfolio,
    references,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(portfolio.router)
api_router.include_router(contracts.router)
api_router.include_router(admin.router)
api_router.include_router(references.router)
