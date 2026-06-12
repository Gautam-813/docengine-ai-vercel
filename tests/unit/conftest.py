"""Unit test conftest - imports shared fixtures."""

import os
import sys

# Set env vars before any imports
os.environ.setdefault("APP_SECRET_KEY", "test-secret-key-for-unit-tests")
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///test.db")
os.environ.setdefault("S3_ENDPOINT", "")  # Force local storage

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))

# Import shared fixtures
from tests.fixtures.conftest import *  # noqa: F401, F403
