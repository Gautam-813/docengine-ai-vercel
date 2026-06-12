"""
Integration Tests - Auth API.

Tests for:
- User registration
- User login
- Token refresh
- Protected endpoints
- Error cases
"""

import pytest
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))

from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, patch, MagicMock


@pytest.fixture
def mock_get_db():
    """Mock the database dependency."""
    session = AsyncMock()
    session.execute = AsyncMock()
    session.add = MagicMock()
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.close = AsyncMock()
    return session


@pytest.fixture
def mock_get_current_user(mock_user):
    """Mock the current user dependency."""
    async def _get_current_user():
        return mock_user
    return _get_current_user


class TestRegisterEndpoint:
    """Test POST /api/v1/auth/register."""

    @pytest.mark.asyncio
    @patch("app.api.v1.auth.get_db")
    @patch("app.api.v1.auth.get_current_user")
    async def test_register_success(self, mock_current_user, mock_db, mock_get_db):
        from app.main import app
        from app.core.auth import hash_password

        # Setup mock
        session = mock_get_db
        mock_db.return_value = session

        # Mock: no existing user
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = None
        session.execute.return_value = result_mock

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/register",
                json={
                    "name": "Test User",
                    "email": "newuser@test.com",
                    "password": "securepassword123",
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert "user_id" in data

    @pytest.mark.asyncio
    @patch("app.api.v1.auth.get_db")
    async def test_register_duplicate_email(self, mock_db, mock_get_db):
        from app.main import app

        session = mock_get_db
        mock_db.return_value = session

        # Mock: user already exists
        from app.models.user import User
        existing_user = User()
        existing_user.email = "existing@test.com"
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = existing_user
        session.execute.return_value = result_mock

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/register",
                json={
                    "name": "Test User",
                    "email": "existing@test.com",
                    "password": "securepassword123",
                },
            )

        assert response.status_code == 422


class TestLoginEndpoint:
    """Test POST /api/v1/auth/login."""

    @pytest.mark.asyncio
    @patch("app.api.v1.auth.get_db")
    async def test_login_success(self, mock_db, mock_get_db):
        from app.main import app
        from app.core.auth import hash_password
        from app.models.user import User
        from uuid import uuid4

        session = mock_get_db
        mock_db.return_value = session

        # Mock: user exists with correct password
        user = User()
        user.id = uuid4()
        user.email = "test@test.com"
        user.password_hash = hash_password("correctpassword")

        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = user
        session.execute.return_value = result_mock

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": "test@test.com",
                    "password": "correctpassword",
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data

    @pytest.mark.asyncio
    @patch("app.api.v1.auth.get_db")
    async def test_login_wrong_password(self, mock_db, mock_get_db):
        from app.main import app
        from app.core.auth import hash_password
        from app.models.user import User
        from uuid import uuid4

        session = mock_get_db
        mock_db.return_value = session

        user = User()
        user.id = uuid4()
        user.email = "test@test.com"
        user.password_hash = hash_password("correctpassword")

        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = user
        session.execute.return_value = result_mock

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": "test@test.com",
                    "password": "wrongpassword",
                },
            )

        assert response.status_code == 401

    @pytest.mark.asyncio
    @patch("app.api.v1.auth.get_db")
    async def test_login_nonexistent_user(self, mock_db, mock_get_db):
        from app.main import app

        session = mock_get_db
        mock_db.return_value = session

        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = None
        session.execute.return_value = result_mock

        async with AsyncClient(transport=ASGITTransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": "nonexistent@test.com",
                    "password": "anypassword",
                },
            )

        assert response.status_code == 401


class TestProtectedEndpoints:
    """Test that protected endpoints require authentication."""

    @pytest.mark.asyncio
    async def test_documents_requires_auth(self):
        from app.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/v1/documents")

        assert response.status_code in (401, 403)

    @pytest.mark.asyncio
    async def test_upload_requires_auth(self):
        from app.main import app

        async with AsyncClient(transport=ASGITTransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/documents/upload",
                files={"file": ("test.pdf", b"fake content", "application/pdf")},
            )

        assert response.status_code in (401, 403)

    @pytest.mark.asyncio
    async def test_ai_chat_requires_auth(self):
        from app.main import app

        async with AsyncClient(transport=ASGITTransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/ai/chat",
                json={"document_id": "fake-id", "message": "hello"},
            )

        assert response.status_code in (401, 403)
