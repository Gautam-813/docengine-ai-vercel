"""
Pytest configuration for the test suite.
"""

import pytest
import sys
import os

# Set required env vars BEFORE importing app modules
os.environ.setdefault("APP_SECRET_KEY", "test-secret-key-for-unit-tests")
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///test.db")

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))


def pytest_configure(config):
    """Register custom markers."""
    config.addinivalue_line("markers", "unit: Unit tests")
    config.addinivalue_line("markers", "integration: Integration tests")
    config.addinivalue_line("markers", "e2e: End-to-end tests")
    config.addinivalue_line("markers", "security: Security tests")
    config.addinivalue_line("markers", "performance: Performance tests")
    config.addinivalue_line("markers", "edge: Edge case tests")


def pytest_collection_modifyitems(config, items):
    """Add markers based on test directory."""
    for item in items:
        test_path = str(item.fspath)
        if "/unit/" in test_path:
            item.add_marker(pytest.mark.unit)
        elif "/integration/" in test_path:
            item.add_marker(pytest.mark.integration)
        elif "/e2e/" in test_path:
            item.add_marker(pytest.mark.e2e)
        elif "/security/" in test_path:
            item.add_marker(pytest.mark.security)
        elif "/edge_cases/" in test_path:
            item.add_marker(pytest.mark.edge)
