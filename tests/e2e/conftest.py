"""
Playwright E2E test configuration.
"""

import pytest
from playwright.sync_api import sync_playwright


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {
        **browser_context_args,
        "viewport": {"width": 1280, "height": 720},
        "ignore_https_errors": True,
    }


@pytest.fixture(scope="session")
def base_url():
    """Base URL for the application."""
    return "http://localhost:3000"


@pytest.fixture(scope="session")
def api_url():
    """Base URL for the API."""
    return "http://localhost:8000/api/v1"


@pytest.fixture(autouse=True)
def reset_state(page):
    """Reset page state between tests."""
    yield
    page.context.clear_cookies()


@pytest.fixture
def authenticated_page(page, base_url):
    """Page with authenticated user."""
    page.goto(f"{base_url}/auth/login")
    page.fill('input[type="email"]', "test@example.com")
    page.fill('input[type="password"]', "password123")
    page.click('button[type="submit"]')
    page.wait_for_url("**/dashboard", timeout=10000)
    return page


@pytest.fixture
def sample_pdf_path():
    """Path to sample PDF for testing."""
    return "tests/fixtures/sample.pdf"
