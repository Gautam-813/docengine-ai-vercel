"""
Integration Tests - Document API.

Tests for:
- Document upload
- Document list
- Document download
- Document deletion
"""

import pytest
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))

from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, patch, MagicMock
from uuid import uuid4


class TestDocumentUpload:
    """Test POST /api/v1/documents/upload."""

    @pytest.mark.asyncio
    async def test_upload_requires_auth(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/documents/upload",
                files={"file": ("test.pdf", b"fake content", "application/pdf")},
            )

        assert response.status_code in (401, 403)

    @pytest.mark.asyncio
    @patch("app.api.v1.documents.get_current_user")
    @patch("app.api.v1.documents.get_db")
    @patch("app.api.v1.documents.storage")
    async def test_upload_invalid_file_type(self, mock_storage, mock_db, mock_current_user, mock_user):
        from app.main import app

        mock_current_user.return_value = mock_user
        session = AsyncMock()
        mock_db.return_value = session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/documents/upload",
                files={"file": ("malware.exe", b"fake content", "application/octet-stream")},
                headers={"Authorization": "Bearer fake_token"},
            )

        assert response.status_code == 400


class TestDocumentList:
    """Test GET /api/v1/documents."""

    @pytest.mark.asyncio
    async def test_list_requires_auth(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/v1/documents")

        assert response.status_code in (401, 403)


class TestDocumentDownload:
    """Test GET /api/v1/documents/{id}/download."""

    @pytest.mark.asyncio
    async def test_download_requires_auth(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get(f"/api/v1/documents/{uuid4()}/download")

        assert response.status_code in (401, 403)


class TestDocumentDelete:
    """Test DELETE /api/v1/documents/{id}."""

    @pytest.mark.asyncio
    async def test_delete_requires_auth(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.delete(f"/api/v1/documents/{uuid4()}")

        assert response.status_code in (401, 403)
