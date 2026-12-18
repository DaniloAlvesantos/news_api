from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .config import get_settings
from .db.session import close_resources, get_db, get_redis
from .routers.v1 import v1_router
from .schemas.news import HealthResponse

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await close_resources()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Financial news ingestion, normalization, and delivery API "
        "focused on the Brazilian market (B3 / CVM)."
    ),
    lifespan=lifespan,
)

app.include_router(v1_router)


@app.get("/")
async def read_root():
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
    }


@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check(db: AsyncSession = Depends(get_db)) -> HealthResponse:
    pg_status = "ok"
    redis_status = "ok"

    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:
        pg_status = f"error: {exc}"

    try:
        redis = get_redis()
        await redis.ping()
    except Exception as exc:
        redis_status = f"error: {exc}"

    overall = "ok" if pg_status == "ok" and redis_status == "ok" else "degraded"
    return HealthResponse(status=overall, postgres=pg_status, redis=redis_status)
