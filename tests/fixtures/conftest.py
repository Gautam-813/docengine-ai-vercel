"""
Shared test fixtures for the entire test suite.
"""

import os
import sys
import pytest
import asyncio
from uuid import uuid4
from datetime import datetime
from unittest.mock import MagicMock, AsyncMock, patch

# Set required env vars BEFORE importing app modules
os.environ.setdefault("APP_SECRET_KEY", "test-secret-key-for-unit-tests")
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///test.db")

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))

# ── PyMuPDF Compatibility Check ──────────────────────────────────────────

def check_pymupdf_available():
    """Check if PyMuPDF is available and working."""
    try:
        import fitz
        # Try to actually use it
        doc = fitz.open()
        doc.new_page()
        doc.close()
        return True
    except (ImportError, Exception):
        return False

PYMUPDF_AVAILABLE = check_pymupdf_available()

# Pytest marker for tests requiring PyMuPDF
def requires_pymupdf(func):
    """Decorator to skip tests when PyMuPDF is not available."""
    return pytest.mark.skipif(
        not PYMUPDF_AVAILABLE,
        reason="PyMuPDF not available (DLL load issue on Python 3.14)"
    )(func)


# ── Pytest Configuration ──────────────────────────────────────────────────

def pytest_configure(config):
    """Register custom markers."""
    config.addinivalue_line("markers", "unit: Unit tests")
    config.addinivalue_line("markers", "integration: Integration tests")
    config.addinivalue_line("markers", "e2e: End-to-end tests")
    config.addinivalue_line("markers", "security: Security tests")
    config.addinivalue_line("markers", "performance: Performance tests")
    config.addinivalue_line("markers", "edge: Edge case tests")
    config.addinivalue_line("markers", "pymupdf: Tests requiring PyMuPDF")


# ── Async Event Loop ──────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def event_loop():
    """Create an event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


# ── Mock PDF Content ─────────────────────────────────────────────────────

@pytest.fixture
def sample_pdf_bytes():
    """Generate a minimal valid PDF in memory."""
    if PYMUPDF_AVAILABLE:
        try:
            import fitz
            doc = fitz.open()
            page = doc.new_page(width=612, height=792)
            page.insert_text(fitz.Point(72, 72), "Hello World", fontsize=18)
            page.insert_text(fitz.Point(72, 100), "Test Document", fontsize=14)
            page.insert_text(fitz.Point(72, 130), "This is a test PDF for unit testing.", fontsize=12)
            page2 = doc.new_page(width=612, height=792)
            page2.insert_text(fitz.Point(72, 72), "Page Two", fontsize=18)
            pdf_bytes = doc.tobytes()
            doc.close()
            return pdf_bytes
        except Exception:
            pass

    # Fallback: minimal valid PDF with text
    return (
        b"%PDF-1.4\n"
        b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
        b"3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R/Resources<</Font<</F1 4 0 R>>>>>>endobj\n"
        b"4 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n"
        b"xref\n0 5\n"
        b"0000000000 65535 f \n"
        b"0000000009 00000 n \n"
        b"0000000058 00000 n \n"
        b"0000000115 00000 n \n"
        b"0000000218 00000 n \n"
        b"trailer<</Size 5/Root 1 0 R>>\n"
        b"startxref\n296\n%%EOF"
    )


@pytest.fixture
def sample_pdf_with_forms():
    """Generate a PDF with form fields."""
    if not PYMUPDF_AVAILABLE:
        pytest.skip("PyMuPDF not available")

    try:
        import fitz
        doc = fitz.open()
        page = doc.new_page(width=612, height=792)

        page.insert_text(fitz.Point(72, 100), "Name:", fontsize=12)
        page.insert_text(fitz.Point(72, 140), "Email:", fontsize=12)

        widget = fitz.Widget()
        widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
        widget.field_name = "name_field"
        widget.rect = fitz.Rect(150, 85, 400, 105)
        widget.field_value = ""
        page.add_widget(widget)

        widget2 = fitz.Widget()
        widget2.field_type = fitz.PDF_WIDGET_TYPE_TEXT
        widget2.field_name = "email_field"
        widget2.rect = fitz.Rect(150, 125, 400, 145)
        widget2.field_value = ""
        page.add_widget(widget2)

        checkbox = fitz.Widget()
        checkbox.field_type = fitz.PDF_WIDGET_TYPE_CHECKBOX
        checkbox.field_name = "agree_checkbox"
        checkbox.rect = fitz.Rect(150, 165, 170, 185)
        checkbox.field_value = False
        page.add_widget(checkbox)

        pdf_bytes = doc.tobytes()
        doc.close()
        return pdf_bytes
    except Exception:
        pytest.skip("Could not create PDF with forms")


@pytest.fixture
def sample_image_bytes():
    """Generate a minimal JPEG image in memory."""
    try:
        from PIL import Image
        import io
        img = Image.new("RGB", (100, 100), color="red")
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        return buf.getvalue()
    except ImportError:
        return b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


# ── Mock Users ────────────────────────────────────────────────────────────

@pytest.fixture
def mock_user_id():
    """Generate a mock user UUID."""
    return str(uuid4())


@pytest.fixture
def mock_user():
    """Create a mock User model instance."""
    from app.models.user import User
    user = User()
    user.id = uuid4()
    user.name = "Test User"
    user.email = "test@example.com"
    user.password_hash = "hashed_password_here"
    user.plan_type = "free"
    user.created_at = datetime.utcnow()
    user.updated_at = datetime.utcnow()
    return user


@pytest.fixture
def mock_admin_user():
    """Create a mock admin User model instance."""
    from app.models.user import User
    user = User()
    user.id = uuid4()
    user.name = "Admin User"
    user.email = "admin@example.com"
    user.password_hash = "hashed_password_here"
    user.plan_type = "business"
    user.created_at = datetime.utcnow()
    user.updated_at = datetime.utcnow()
    return user


# ── Mock Document ─────────────────────────────────────────────────────────

@pytest.fixture
def mock_document(mock_user_id):
    """Create a mock Document model instance."""
    from app.models.document import Document
    doc = Document()
    doc.id = uuid4()
    doc.user_id = mock_user_id
    doc.original_file_url = "local://documents/test/doc.pdf"
    doc.current_file_url = None
    doc.filename = "test.pdf"
    doc.file_type = "application/pdf"
    doc.file_size = 1024
    doc.page_count = 2
    doc.document_status = "ready"
    doc.created_at = datetime.utcnow()
    doc.updated_at = datetime.utcnow()
    return doc


# ── Mock Database Session ────────────────────────────────────────────────

@pytest.fixture
def mock_db_session():
    """Create a mock async database session."""
    session = AsyncMock()
    session.execute = AsyncMock()
    session.add = MagicMock()
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.close = AsyncMock()
    return session


# ── Mock Storage ──────────────────────────────────────────────────────────

@pytest.fixture
def mock_storage():
    """Create a mock storage backend."""
    storage = AsyncMock()
    storage.save = AsyncMock(return_value="local://test/file.pdf")
    storage.get = AsyncMock(return_value=b"fake_pdf_content")
    storage.delete = AsyncMock(return_value=True)
    return storage


# ── JWT Tokens ────────────────────────────────────────────────────────────

@pytest.fixture
def valid_access_token(mock_user_id):
    """Generate a valid JWT access token."""
    from app.core.auth import create_access_token
    return create_access_token(mock_user_id)


@pytest.fixture
def valid_refresh_token(mock_user_id):
    """Generate a valid JWT refresh token."""
    from app.core.auth import create_refresh_token
    return create_refresh_token(mock_user_id)


@pytest.fixture
def expired_token():
    """Generate an expired JWT token."""
    from jose import jwt
    from datetime import datetime, timedelta
    from app.core.config import settings

    payload = {
        "sub": str(uuid4()),
        "exp": datetime.utcnow() - timedelta(hours=1),
        "type": "access",
    }
    return jwt.encode(payload, settings.APP_SECRET_KEY, algorithm="HS256")


@pytest.fixture
def invalid_token():
    """Generate an invalid JWT token."""
    return "invalid.token.here"
