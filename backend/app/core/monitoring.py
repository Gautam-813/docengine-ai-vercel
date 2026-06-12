"""
Error monitoring and logging configuration.

Supports:
- Structured JSON logging for production
- Optional Sentry integration (enabled when SENTRY_DSN is set)
- Request/error logging middleware
"""

import logging
import logging.config
import json
import os
import sys
from datetime import datetime


class JSONFormatter(logging.Formatter):
    """Format logs as JSON for structured logging."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        if hasattr(record, "request_id"):
            log_entry["request_id"] = record.request_id
        if record.exc_info and record.exc_info[0]:
            log_entry["exception"] = self.formatException(record.exc_info)
        if record.stack_info:
            log_entry["stack"] = self.formatStack(record.stack_info)

        return json.dumps(log_entry)


def setup_logging(env: str = "development"):
    """Configure logging for the application.

    In production, uses JSON formatting for log ingestion.
    In development, uses readable console output.
    """
    config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "json": {
                "()": JSONFormatter,
            },
            "standard": {
                "format": "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
                "datefmt": "%Y-%m-%d %H:%M:%S",
            },
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "stream": sys.stdout,
                "formatter": "json" if env == "production" else "standard",
            },
        },
        "root": {
            "level": "INFO" if env == "production" else "DEBUG",
            "handlers": ["console"],
        },
        "loggers": {
            "uvicorn": {"level": "INFO", "handlers": ["console"], "propagate": False},
            "sqlalchemy": {"level": "WARNING", "handlers": ["console"], "propagate": False},
        },
    }

    logging.config.dictConfig(config)


def init_sentry(dsn: str = "", env: str = "development"):
    """Initialize Sentry error monitoring if DSN is configured.

    Args:
        dsn: Sentry DSN string. If empty, Sentry is disabled.
        env: Environment name (development, staging, production)
    """
    if not dsn:
        return

    try:
        import sentry_sdk
        from sentry_sdk.integrations.fastapi import FastApiIntegration
        from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration

        sentry_sdk.init(
            dsn=dsn,
            environment=env,
            traces_sample_rate=0.1 if env == "production" else 0.0,
            profiles_sample_rate=0.1 if env == "production" else 0.0,
            integrations=[
                FastApiIntegration(),
                SqlalchemyIntegration(),
            ],
        )
        logging.getLogger(__name__).info(f"Sentry initialized in {env} mode")
    except ImportError:
        logging.getLogger(__name__).warning(
            "sentry-sdk not installed. Install with: pip install sentry-sdk"
        )
    except Exception as e:
        logging.getLogger(__name__).warning(f"Sentry initialization failed: {e}")
