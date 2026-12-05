from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.logging import get_logger
from app.db.session import get_session_factory

router = APIRouter(tags=["health"])
logger = get_logger(__name__)


@router.get("/healthz")
async def healthz(request: Request) -> dict[str, str]:
    return {"status": "ok", "version": request.app.state.settings.app_version}


@router.get("/readyz")
async def readyz() -> JSONResponse:
    try:
        async with get_session_factory()() as session:
            await session.execute(text("select 1"))
    except Exception as exc:
        logger.warning("readiness_failed", error=str(exc))
        return JSONResponse(
            status_code=503,
            content={"status": "unavailable", "checks": {"database": "down"}},
        )
    return JSONResponse(
        status_code=200,
        content={"status": "ok", "checks": {"database": "up"}},
    )
