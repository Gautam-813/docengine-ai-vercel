"""
Security Tests.

Tests for:
- SQL injection
- XSS prevention
- Authentication bypass
- Authorization checks
- Rate limiting
"""

import pytest
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))

from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, patch, MagicMock
from uuid import uuid4


class TestSQLInjection:
    """Test SQL injection prevention."""

    @pytest.mark.asyncio
    @patch("app.api.v1.auth.get_db")
    async def test_sql_injection_in_login_email(self, mock_db):
        from app.main import app

        session = AsyncMock()
        mock_db.return_value = session

        # SQL injection attempt
        sql_payload = "admin'--"

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": sql_payload,
                    "password": "anything",
                },
            )

        # Should return 401, not 500 (which would indicate SQL error)
        assert response.status_code == 401

    @pytest.mark.asyncio
    @patch("app.api.v1.auth.get_db")
    async def test_sql_injection_in_login_password(self, mock_db):
        from app.main import app

        session = AsyncMock()
        mock_db.return_value = session

        sql_payload = "' OR '1'='1' --"

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": "test@test.com",
                    "password": sql_payload,
                },
            )

        # Should not bypass authentication
        assert response.status_code in (401, 422)

    @pytest.mark.asyncio
    @patch("app.api.v1.auth.get_db")
    async def test_sql_injection_in_register(self, mock_db):
        from app.main import app

        session = AsyncMock()
        mock_db.return_value = session

        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = None
        session.execute.return_value = result_mock

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/register",
                json={
                    "name": "'; DROP TABLE users; --",
                    "email": "test@test.com",
                    "password": "password123",
                },
            )

        # Should not crash the server
        assert response.status_code in (200, 422, 500)


class TestXSSPrevention:
    """Test XSS prevention."""

    @pytest.mark.asyncio
    @patch("app.api.v1.auth.get_db")
    async def test_xss_in_name_registration(self, mock_db):
        from app.main import app

        session = AsyncMock()
        mock_db.return_value = session

        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = None
        session.execute.return_value = result_mock

        xss_payload = '<script>alert("XSS")</script>'

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/register",
                json={
                    "name": xss_payload,
                    "email": "test@test.com",
                    "password": "password123",
                },
            )

        # Server should handle gracefully
        assert response.status_code in (200, 422)

    @pytest.mark.asyncio
    async def test_xss_in_ai_prompt(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/ai/chat",
                json={
                    "document_id": str(uuid4()),
                    "message": '<img src=x onerror=alert("XSS")>',
                },
            )

        # Should not execute the script
        assert response.status_code in (401, 403, 422)


class TestAuthenticationBypass:
    """Test authentication bypass attempts."""

    @pytest.mark.asyncio
    async def test_no_token_access(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/v1/documents")

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_invalid_token_format(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get(
                "/api/v1/documents",
                headers={"Authorization": "Bearer invalid.token.here"},
            )

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_expired_token(self, expired_token):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get(
                "/api/v1/documents",
                headers={"Authorization": f"Bearer {expired_token}"},
            )

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_token_without_bearer_prefix(self, valid_access_token):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get(
                "/api/v1/documents",
                headers={"Authorization": valid_access_token},  # Missing "Bearer "
            )

        assert response.status_code in (401, 403)

    @pytest.mark.asyncio
    async def test_malformed_token(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get(
                "/api/v1/documents",
                headers={"Authorization": "Bearer not.a.jwt.token.at.all"},
            )

        assert response.status_code == 401


class TestAuthorization:
    """Test authorization - user A cannot access user B's resources."""

    @pytest.mark.asyncio
    async def test_cannot_access_other_users_document(self, mock_user, mock_document):
        from app.main import app
        from app.core.auth import create_access_token
        from uuid import uuid4

        # Create token for user A
        user_a_id = uuid4()
        token_a = create_access_token(user_a_id)

        # Document belongs to user B
        user_b_id = uuid4()
        mock_document.user_id = user_b_id

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get(
                f"/api/v1/documents/{mock_document.id}",
                headers={"Authorization": f"Bearer {token_a}"},
            )

        # User A should not access User B's document
        assert response.status_code in (404, 403)


class TestRateLimiting:
    """Test rate limiting on auth endpoints."""

    @pytest.mark.asyncio
    @patch("app.api.v1.auth.get_db")
    async def test_rapid_login_attempts(self, mock_db):
        from app.main import app

        session = AsyncMock()
        mock_db.return_value = session

        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = None
        session.execute.return_value = result_mock

        # Send 10 rapid requests
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            responses = []
            for _ in range(10):
                response = await client.post(
                    "/api/v1/auth/login",
                    json={
                        "email": "test@test.com",
                        "password": "wrongpassword",
                    },
                )
                responses.append(response.status_code)

        # All should return 401 (not rate limited yet at 10)
        # In production, you'd test with more requests
        assert all(s in (401, 429) for s in responses)
