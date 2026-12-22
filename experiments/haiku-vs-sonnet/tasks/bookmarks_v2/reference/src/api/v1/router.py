from fastapi import APIRouter

from src.bookmarks_v2 import router as feature_router
from src.api.v1.endpoints.auth import router as auth_router

v1_router = APIRouter(prefix="/api/v1")
v1_router.include_router(auth_router)
v1_router.include_router(feature_router)
