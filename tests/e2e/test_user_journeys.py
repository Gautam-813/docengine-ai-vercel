"""
End-to-End Tests - Complete user journeys.

Tests for:
- Registration and login flow
- Document upload and editing
- AI assistant interaction
"""

import pytest
import os


class TestAuthFlow:
    """E2E test for authentication flow."""

    def test_register_and_login(self, page, base_url):
        """Test complete registration and login flow."""
        # Navigate to registration
        page.goto(f"{base_url}/auth/register")

        # Fill registration form
        page.fill('input[name="name"]', "Test User")
        page.fill('input[name="email"]', "e2etest@example.com")
        page.fill('input[name="password"]', "SecurePass123!")

        # Submit registration
        page.click('button[type="submit"]')

        # Should redirect to dashboard
        page.wait_for_url("**/dashboard", timeout=10000)
        assert "/dashboard" in page.url

    def test_login_existing_user(self, page, base_url):
        """Test login with existing user."""
        # Navigate to login
        page.goto(f"{base_url}/auth/login")

        # Fill login form
        page.fill('input[type="email"]', "test@example.com")
        page.fill('input[type="password"]', "password123")

        # Submit login
        page.click('button[type="submit"]')

        # Should redirect to dashboard
        page.wait_for_url("**/dashboard", timeout=10000)
        assert "/dashboard" in page.url

    def test_login_wrong_credentials(self, page, base_url):
        """Test login with wrong credentials shows error."""
        page.goto(f"{base_url}/auth/login")

        page.fill('input[type="email"]', "test@example.com")
        page.fill('input[type="password"]', "wrongpassword")

        page.click('button[type="submit"]')

        # Should show error message
        page.wait_for_selector(".bg-red-50", timeout=5000)
        assert page.locator(".bg-red-50").is_visible()

    def test_logout(self, page, base_url):
        """Test logout flow."""
        # First login
        page.goto(f"{base_url}/auth/login")
        page.fill('input[type="email"]', "test@example.com")
        page.fill('input[type="password"]', "password123")
        page.click('button[type="submit"]')
        page.wait_for_url("**/dashboard", timeout=10000)

        # Click logout button
        page.click('button:has-text("Logout")')

        # Should redirect to login
        page.wait_for_url("**/auth/login", timeout=5000)


class TestDocumentFlow:
    """E2E test for document upload and viewing."""

    def test_upload_document(self, page, base_url):
        """Test uploading a document."""
        # Login first
        page.goto(f"{base_url}/auth/login")
        page.fill('input[type="email"]', "test@example.com")
        page.fill('input[type="password"]', "password123")
        page.click('button[type="submit"]')
        page.wait_for_url("**/dashboard", timeout=10000)

        # Upload file
        file_input = page.locator('input[type="file"]')
        file_input.set_input_files("tests/fixtures/sample.pdf")

        # Wait for upload to complete
        page.wait_for_selector("text=Upload complete", timeout=30000)

        # Document should appear in list
        assert page.locator("text=sample.pdf").is_visible()

    def test_open_document_workspace(self, page, base_url):
        """Test opening a document in the workspace."""
        # Login
        page.goto(f"{base_url}/auth/login")
        page.fill('input[type="email"]', "test@example.com")
        page.fill('input[type="password"]', "password123")
        page.click('button[type="submit"]')
        page.wait_for_url("**/dashboard", timeout=10000)

        # Click on first document
        page.locator('[data-testid="document-card"]').first.click()

        # Should navigate to workspace
        page.wait_for_url("**/workspace/**", timeout=10000)
        assert "/workspace/" in page.url

    def test_toggle_edit_mode(self, page, base_url):
        """Test toggling edit mode on/off."""
        # Navigate to workspace (assumes logged in)
        page.goto(f"{base_url}/workspace/test-doc-id")

        # Wait for PDF to load
        page.wait_for_selector(".pdf-page", timeout=15000)

        # Toggle edit mode
        edit_toggle = page.locator('button:has-text("Edit Mode")')
        edit_toggle.click()

        # Toolbar should show editing tools
        assert page.locator('[title*="Text"]').is_visible()
        assert page.locator('[title*="Draw"]').is_visible()


class TestAIAssistant:
    """E2E test for AI assistant interaction."""

    def test_open_ai_panel(self, page, base_url):
        """Test opening the AI assistant panel."""
        # Navigate to workspace
        page.goto(f"{base_url}/workspace/test-doc-id")

        # Click on AI tab
        page.locator('button:has-text("AI")').click()

        # AI panel should be visible
        assert page.locator("text=Ask AI").is_visible() or page.locator("text=AI Assistant").is_visible()

    def test_send_ai_message(self, page, base_url):
        """Test sending a message to AI assistant."""
        # Navigate to workspace
        page.goto(f"{base_url}/workspace/test-doc-id")

        # Open AI panel
        page.locator('button:has-text("AI")').click()

        # Type message
        page.fill('textarea[placeholder*="Ask"]', "Summarize this document")

        # Send message
        page.click('button:has-text("Send")')

        # Should show loading indicator then response
        page.wait_for_selector("text=thinking", timeout=5000)
        # Wait for response (may take time)
        page.wait_for_timeout(3000)
