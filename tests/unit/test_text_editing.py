"""
Unit Tests - Text Editing Service.

Tests for:
- Text extraction from PDF
- Text redaction
- Text insertion
- Find and replace
- Whiteout operations
- Shape rendering
"""

import pytest
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))

from tests.fixtures.conftest import PYMUPDF_AVAILABLE


@pytest.mark.skipif(not PYMUPDF_AVAILABLE, reason="PyMuPDF not available (DLL issue on Python 3.14)")
class TestTextExtraction:
    """Test text extraction from PDFs."""

    @pytest.mark.asyncio
    async def test_extract_text_blocks_returns_dict(self, sample_pdf_bytes):
        from app.services.text_extraction_service import text_extraction_service
        result = await text_extraction_service.extract_text_blocks(sample_pdf_bytes)
        assert isinstance(result, dict)
        assert "page_count" in result
        assert "pages" in result

    @pytest.mark.asyncio
    async def test_extract_text_blocks_page_count(self, sample_pdf_bytes):
        from app.services.text_extraction_service import text_extraction_service
        result = await text_extraction_service.extract_text_blocks(sample_pdf_bytes)
        assert result["page_count"] >= 1

    @pytest.mark.asyncio
    async def test_extract_text_blocks_specific_page(self, sample_pdf_bytes):
        from app.services.text_extraction_service import text_extraction_service
        result = await text_extraction_service.extract_text_blocks(sample_pdf_bytes, page_number=1)
        assert result["page_count"] == 1
        assert result["pages"][0]["page_number"] == 1

    @pytest.mark.asyncio
    async def test_extract_text_blocks_contains_positions(self, sample_pdf_bytes):
        from app.services.text_extraction_service import text_extraction_service
        result = await text_extraction_service.extract_text_blocks(sample_pdf_bytes)
        page = result["pages"][0]
        assert "blocks" in page
        assert len(page["blocks"]) > 0
        block = page["blocks"][0]
        assert "x" in block
        assert "y" in block
        assert "width" in block
        assert "height" in block

    @pytest.mark.asyncio
    async def test_extract_text_blocks_contains_spans(self, sample_pdf_bytes):
        from app.services.text_extraction_service import text_extraction_service
        result = await text_extraction_service.extract_text_blocks(sample_pdf_bytes)
        page = result["pages"][0]
        found_span = False
        for block in page["blocks"]:
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    assert "text" in span
                    assert "font" in span
                    assert "size" in span
                    found_span = True
        assert found_span

    @pytest.mark.asyncio
    async def test_extract_words_returns_list(self, sample_pdf_bytes):
        from app.services.text_extraction_service import text_extraction_service
        words = await text_extraction_service.extract_words(sample_pdf_bytes, page_number=1)
        assert isinstance(words, list)
        assert len(words) > 0

    @pytest.mark.asyncio
    async def test_extract_words_has_positions(self, sample_pdf_bytes):
        from app.services.text_extraction_service import text_extraction_service
        words = await text_extraction_service.extract_words(sample_pdf_bytes, page_number=1)
        for word in words:
            assert "text" in word
            assert "x" in word
            assert "y" in word
            assert "width" in word
            assert "height" in word

    @pytest.mark.asyncio
    async def test_extract_words_invalid_page(self, sample_pdf_bytes):
        from app.services.text_extraction_service import text_extraction_service
        words = await text_extraction_service.extract_words(sample_pdf_bytes, page_number=99)
        assert words == []

    @pytest.mark.asyncio
    async def test_get_text_for_ai(self, sample_pdf_bytes):
        from app.services.text_extraction_service import text_extraction_service
        text = await text_extraction_service.get_text_for_ai(sample_pdf_bytes)
        assert isinstance(text, str)


@pytest.mark.skipif(not PYMUPDF_AVAILABLE, reason="PyMuPDF not available (DLL issue on Python 3.14)")
class TestFindAndReplace:
    """Test find and replace operations."""

    @pytest.mark.asyncio
    async def test_find_and_replace_returns_results(self, sample_pdf_bytes):
        from app.services.text_editing_service import text_editing_service
        result = await text_editing_service.find_and_replace(
            sample_pdf_bytes, "Hello", "Goodbye"
        )
        assert isinstance(result, dict)
        assert "replacements" in result
        assert "count" in result
        assert "pdf_bytes" in result

    @pytest.mark.asyncio
    async def test_find_and_replace_generates_valid_pdf(self, sample_pdf_bytes):
        from app.services.text_editing_service import text_editing_service
        result = await text_editing_service.find_and_replace(
            sample_pdf_bytes, "Hello", "Goodbye"
        )
        assert result["pdf_bytes"][:5] == b"%PDF-"

    @pytest.mark.asyncio
    async def test_find_and_replace_not_found(self, sample_pdf_bytes):
        from app.services.text_editing_service import text_editing_service
        result = await text_editing_service.find_and_replace(
            sample_pdf_bytes, "NONEXISTENT_TEXT_12345", "replacement"
        )
        assert result["count"] == 0
        assert result["replacements"] == []

    @pytest.mark.asyncio
    async def test_find_replace_empty_find_text(self, sample_pdf_bytes):
        from app.services.text_editing_service import text_editing_service
        result = await text_editing_service.find_and_replace(
            sample_pdf_bytes, "", "replacement"
        )
        assert result["count"] == 0

    @pytest.mark.asyncio
    async def test_find_replace_special_characters(self, sample_pdf_bytes):
        from app.services.text_editing_service import text_editing_service
        result = await text_editing_service.find_and_replace(
            sample_pdf_bytes, "World", "Wörld"
        )
        assert isinstance(result["pdf_bytes"], bytes)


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
