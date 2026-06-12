from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "DocEngine AI"
    APP_ENV: str = "development"
    APP_SECRET_KEY: str
    APP_DEBUG: bool = True
    APP_VERSION: str = "1.0.0"

    # Server
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:password@localhost:5432/docengine"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Storage (S3 Compatible)
    S3_ENDPOINT: str = "http://localhost:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_BUCKET: str = "docengine-storage"
    S3_REGION: str = "us-east-1"

    # AI Providers
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o"
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-3-5-sonnet-20240620"

    # Google Fonts API
    GOOGLE_FONTS_API_KEY: str = ""

    # OCR
    OCR_ENGINE: str = "tesseract"

    # CORS
    CORS_ORIGINS: List[str] = ["http://localhost:3000"]

    model_config = {"env_file": ".env", "case_sensitive": True}


settings = Settings()
