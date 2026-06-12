from fastapi import APIRouter
from app.core.config import settings
from app.core.database import check_database_connection

router = APIRouter()


@router.get("")
async def health_check():
    """Comprehensive health check including database connectivity."""
    db_status = await check_database_connection()

    return {
        "status": "healthy" if db_status["connected"] else "degraded",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "database": db_status,
    }
