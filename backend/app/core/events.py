"""
Application lifecycle events.

Handles startup and shutdown of:
- Database connection pool
- Background workers
- Other services
"""

import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
import logging

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI lifespan context manager.

    Runs on startup:
    1. Initialize database connection pool
    2. Auto-run migrations (development mode)
    3. Initialize other services

    Runs on shutdown:
    1. Close database connections
    2. Cleanup resources
    """
    from app.core.config import settings
    from app.core.database import engine

    logger.info(f"🚀 {settings.APP_NAME} v{settings.APP_VERSION} starting...")
    logger.info(f"   Environment: {settings.APP_ENV}")
    logger.info(f"   Debug mode: {settings.APP_DEBUG}")

    # Startup: initialize database
    if settings.APP_ENV == "development":
        try:
            # Auto-create tables in development for convenience
            from app.models import Base
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            logger.info("✅ Database tables verified/created")
        except Exception as e:
            logger.warning(f"⚠️  Could not auto-create tables: {e}")
            logger.warning("   Make sure PostgreSQL is running with the correct DATABASE_URL")

    # Startup: pre-load PaddleOCR models in background
    try:
        from app.services.ocr_service import ocr_service
        # Fire-and-forget: models download in a thread pool
        asyncio.create_task(ocr_service.preload_paddle_models())
    except Exception as e:
        logger.warning(f"⚠️  Could not pre-load PaddleOCR: {e}")

    # Startup: pre-load Docling models in background
    try:
        from app.agents.docling_agent import docling_agent
        asyncio.create_task(docling_agent.preload_models())
    except Exception as e:
        logger.warning(f"⚠️  Could not pre-load Docling: {e}")

    yield  # Application runs here

    # Shutdown: cleanup resources
    from app.core.database import close_database
    await close_database()
    logger.info("✅ Database connections closed")
