"""
Unit Tests - Document Service.

Tests for:
- File validation
- Document analysis
- Thumbnail generation
"""

import pytest
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))

from tests.fixtures.conftest import PYMUPDF_AVAILABLE


class TestFileValidation:
    """Test file validation logic."""

    def test_validate_pdf_file(self):
        from app.services.document_service import validate_file
        content = b"%PDF-1.4 fake content"
        is_valid, msg = validate_file("test.pdf", content)
        assert is_valid is True

    def test_validate_jpeg_file(self):
        from app.services.document_service import validate_file
        content = b"\xff\xd8\xff\xe0" + b"\x00" * 100
        is_valid, msg = validate_file("test.jpg", content)
        assert is_valid is True

    def test_validate_png_file(self):
        from app.services.document_service import validate_file
        content = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        is_valid, msg = validate_file("test.png", content)
        assert is_valid is True

    def test_reject_unsupported_extension(self):
        from app.services.document_service import validate_file
        is_valid, msg = validate_file("test.exe", b"content")
        assert is_valid is False
        assert "Unsupported" in msg

    def test_reject_oversized_file(self):
        from app.services.document_service import validate_file
        large_content = b"x" * (50 * 1024 * 1024 + 1)
        is_valid, msg = validate_file("large.pdf", large_content)
        assert is_valid is False
        assert "too large" in msg.lower()

    def test_reject_invalid_pdf_magic_bytes(self):
        from app.services.document_service import validate_file
        is_valid, msg = validate_file("fake.pdf", b"NOT_A_PDF")
        assert is_valid is False
        assert "Invalid PDF" in msg

    def test_reject_invalid_jpeg_magic_bytes(self):
        from app.services.document_service import validate_file
        is_valid, msg = validate_file("fake.jpg", b"NOT_A_JPG")
        assert is_valid is False
        assert "Invalid JPEG" in msg

    def test_reject_invalid_png_magic_bytes(self):
        from app.services.document_service import validate_file
        is_valid, msg = validate_file("fake.png", b"NOT_A_PNG")
        assert is_valid is False
        assert "Invalid PNG" in msg

    def test_validate_empty_filename(self):
        from app.services.document_service import validate_file
        is_valid, msg = validate_file("", b"content")
        assert is_valid is False

    def test_validate_pdf_exact_max_size(self):
        from app.services.document_service import validate_file, MAX_FILE_SIZE
        content = b"%PDF-" + b"\x00" * (MAX_FILE_SIZE - 5)
        is_valid, msg = validate_file("exact.pdf", content)
        assert is_valid is True

    def test_validate_tiff_file(self):
        from app.services.document_service import validate_file
        # TIFF magic bytes
        content = b"II\x2a\x00" + b"\x00" * 100
        is_valid, msg = validate_file("test.tiff", content)
        assert is_valid is True

    def test_validate_tif_extension(self):
        from app.services.document_service import validate_file
        content = b"II\x2a\x00" + b"\x00" * 100
        is_valid, msg = validate_file("test.tif", content)
        assert is_valid is True


@pytest.mark.skipif(not PYMUPDF_AVAILABLE, reason="PyMuPDF not available (DLL issue on Python 3.14)")
class TestDocumentAnalysis:
    """Test document analysis logic."""

    @pytest.mark.asyncio
    async def test_analyze_pdf_returns_result(self, sample_pdf_bytes):
        from app.services.document_service import analyze_document
        result = await analyze_document(sample_pdf_bytes, "test.pdf")
        assert result.document_type in ("digital", "scanned")
        assert result.page_count >= 1
        assert result.width > 0
        assert result.height > 0

    @pytest.mark.asyncio
    async def test_analysis_result_to_dict(self, sample_pdf_bytes):
        from app.services.document_service import analyze_document
        result = await analyze_document(sample_pdf_bytes, "test.pdf")
        d = result.to_dict()
        assert isinstance(d, dict)
        assert "type" in d
        assert "pages" in d
        assert "width" in d
        assert "height" in d
        assert "has_text" in d
        assert "file_size" in d

    @pytest.mark.asyncio
    async def test_analyze_with_file_size(self, sample_pdf_bytes):
        from app.services.document_service import analyze_document
        result = await analyze_document(sample_pdf_bytes, "test.pdf")
        assert result.file_size == len(sample_pdf_bytes)

    @pytest.mark.asyncio
    async def test_analyze_image(self, sample_image_bytes):
        from app.services.document_service import analyze_document
        result = await analyze_document(sample_image_bytes, "test.jpg")
        assert result.document_type == "image"
        assert result.page_count == 1
