from fastapi import APIRouter

from .news import router as news_router

v1_router = APIRouter(prefix="/v1")
v1_router.include_router(news_router)

__all__ = ["v1_router"]
