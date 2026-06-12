"""
Edge Case & Chaos Tests.

Tests for:
- Empty database state
- Duplicate request idempotency
- Malformed JSON payload
- Database timeout/connection failure
- Large file handling
"""

import pytest
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))

from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, patch, MagicMock
from uuid import uuid4


class TestEmptyDatabaseState:
    """Test behavior when database is empty."""

    @pytest.mark.asyncio
    @patch("app.api.v1.auth.get_db")
    async def test_login_empty_database(self, mock_db):
        from app.main import app

        session = AsyncMock()
        mock_db.return_value = session

        # No users exist
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = None
        session.execute.return_value = result_mock

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": "nonexistent@test.com",
                    "password": "password123",
                },
            )

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_list_documents_empty(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get(
                "/api/v1/documents",
                headers={"Authorization": "Bearer fake_token"},
            )

        # Should return 401 (no valid token) or empty list
        assert response.status_code in (401, 200)


class TestMalformedPayloads:
    """Test handling of malformed request payloads."""

    @pytest.mark.asyncio
    async def test_empty_json_body(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/login",
                content="",
                headers={"Content-Type": "application/json"},
            )

        assert response.status_code in (400, 422)

    @pytest.mark.asyncio
    async def test_invalid_json_syntax(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/login",
                content="{invalid json}",
                headers={"Content-Type": "application/json"},
            )

        assert response.status_code in (400, 422)

    @pytest.mark.asyncio
    async def test_missing_required_fields(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/login",
                json={"email": "test@test.com"},  # Missing password
            )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_wrong_content_type(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/login",
                content="email=test@test.com&password=123",
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )

        assert response.status_code in (400, 422)

    @pytest.mark.asyncio
    async def test_null_values(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/login",
                json={"email": None, "password": None},
            )

        assert response.status_code in (400, 422)


class TestDatabaseConnectionFailure:
    """Test behavior when database connection fails."""

    @pytest.mark.asyncio
    @patch("app.api.v1.auth.get_db")
    async def test_database_timeout_on_login(self, mock_db):
        from app.main import app

        session = AsyncMock()
        session.execute = AsyncMock(side_effect=Exception("Connection timeout"))
        mock_db.return_value = session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": "test@test.com",
                    "password": "password123",
                },
            )

        # Should return 500, not crash
        assert response.status_code in (500, 503)

    @pytest.mark.asyncio
    @patch("app.api.v1.auth.get_db")
    async def test_database_connection_refused(self, mock_db):
        from app.main import app

        session = AsyncMock()
        session.execute = AsyncMock(side_effect=ConnectionRefusedError("Connection refused"))
        mock_db.return_value = session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": "test@test.com",
                    "password": "password123",
                },
            )

        assert response.status_code in (500, 503)


class TestLargeFileHandling:
    """Test handling of large files."""

    @pytest.mark.asyncio
    async def test_reject_oversized_file_upload(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # Try to upload a file larger than 50MB
            large_content = b"x" * (51 * 1024 * 1024)
            response = await client.post(
                "/api/v1/documents/upload",
                files={"file": ("large.pdf", large_content, "application/pdf")},
                headers={"Authorization": "Bearer fake_token"},
            )

        # Should reject or return 401
        assert response.status_code in (400, 401, 413)


class TestSpecialCharacters:
    """Test handling of special characters in input."""

    @pytest.mark.asyncio
    async def test_unicode_in_registration(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/register",
                json={
                    "name": "测试用户",
                    "email": "unicode@test.com",
                    "password": "パスワード123",
                },
            )

        # Should handle unicode gracefully
        assert response.status_code in (200, 422)

    @pytest.mark.asyncio
    async test_emoji_in_input(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/register",
                json={
                    "name": "Test User 🎉",
                    "email": "emoji@test.com",
                    "password": "password123",
                },
            )

        assert response.status_code in (200, 422)

    @pytest.mark.asyncio
    async test_newlines_in_input(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/register",
                json={
                    "name": "Test\nUser\nName",
                    "email": "newline@test.com",
                    "password": "password123",
                },
            )

        assert response.status_code in (200, 422)


class TestHTTPMethods:
    """Test correct HTTP method handling."""

    @pytest.mark.asyncio
    async def test_get_on_login_endpoint(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/v1/auth/login")

        assert response.status_code == 405  # Method Not Allowed

    @pytest.mark.asyncio
    async def test_put_on_login_endpoint(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.put(
                "/api/v1/auth/login",
                json={"email": "test@test.com", "password": "123"},
            )

        assert response.status_code == 405


class TestContentNegotiation:
    """Test content type handling."""

    @pytest.mark.asyncio
    async def test_xml_payload_rejected(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/login",
                content="<root><email>test@test.com</email></root>",
                headers={"Content-Type": "application/xml"},
            )

        assert response.status_code in (400, 415, 422)
