# DocEngine AI - Test Suite

Comprehensive test suite for the DocEngine AI platform.

## Directory Structure

```
tests/
├── conftest.py                    # Root pytest configuration
├── fixtures/
│   ├── conftest.py               # Shared test fixtures
│   └── create_sample_pdf.py      # PDF generator for tests
├── unit/                          # Unit tests (fast, isolated)
│   ├── test_auth.py              # Authentication logic
│   ├── test_text_editing.py      # Text editing service
│   └── test_document_service.py  # Document service
├── integration/                   # Integration tests (API + DB)
│   ├── test_auth_api.py          # Auth API endpoints
│   └── test_document_api.py      # Document API endpoints
├── e2e/                           # End-to-end tests (Playwright)
│   ├── conftest.py               # Playwright configuration
│   └── test_user_journeys.py     # Complete user journeys
├── security/                      # Security tests
│   └── test_security.py          # SQL injection, XSS, auth bypass
├── edge_cases/                    # Edge case & chaos tests
│   └── test_edge_cases.py        # Malformed payloads, timeouts
└── performance/                   # Load tests (k6)
    └── load_test.js              # k6 performance script
```

## Running Tests

### Quick Start

```bash
# Run all tests
python run_tests.py

# Run specific test type
python run_tests.py unit
python run_tests.py integration
python run_tests.py security
python run_tests.py edge
python run_tests.py coverage
```

### Using pytest directly

```bash
# Run all unit tests
pytest tests/unit/ -v

# Run specific test file
pytest tests/unit/test_auth.py -v

# Run tests with markers
pytest -m unit
pytest -m integration
pytest -m security

# Run with coverage
pytest tests/unit/ tests/integration/ --cov=backend/app --cov-report=html
```

### E2E Tests (Playwright)

```bash
# Install Playwright
cd frontend
npm install
npx playwright install

# Run E2E tests
npx playwright test ../tests/e2e/
```

### Performance Tests (k6)

```bash
# Install k6
# macOS: brew install k6
# Linux: sudo apt-get install k6

# Run load test
k6 run tests/performance/load_test.js

# Run with custom settings
k6 run tests/performance/load_test.js --vus 10 --duration 1m
```

## Test Coverage

### Coverage Thresholds

| Metric | Minimum | Target |
|--------|---------|--------|
| Line coverage | 70% | 85% |
| Branch coverage | 60% | 75% |
| Function coverage | 70% | 85% |

### Generate Coverage Report

```bash
# Generate HTML report
pytest tests/unit/ tests/integration/ --cov=backend/app --cov-report=html

# Open report
open htmlcov/index.html
```

## Test Categories

### Unit Tests (`tests/unit/`)

Fast, isolated tests for business logic:
- Password hashing/verification
- JWT token creation/decoding
- File validation
- Text extraction
- Document analysis

### Integration Tests (`tests/integration/`)

API endpoint tests with mocked dependencies:
- Registration flow
- Login flow
- Protected endpoints
- Error handling

### E2E Tests (`tests/e2e/`)

Full user journeys with Playwright:
- Registration and login
- Document upload
- Workspace navigation
- AI assistant interaction

### Security Tests (`tests/security/`)

Automated security testing:
- SQL injection prevention
- XSS prevention
- Authentication bypass
- Authorization checks
- Rate limiting

### Edge Case Tests (`tests/edge_cases/`)

Chaos and edge case testing:
- Empty database state
- Malformed payloads
- Database connection failures
- Large file handling
- Special characters

### Performance Tests (`tests/performance/`)

Load testing with k6:
- Concurrent user simulation
- Latency measurement
- Throughput testing
- Error rate monitoring

## CI/CD Integration

Tests run automatically via GitHub Actions:
1. **Lint & Type Check** - Code quality
2. **Unit Tests** - Fast feedback
3. **Integration Tests** - API validation
4. **Security Scan** - Vulnerability detection
5. **Performance Test** - Load testing
6. **Coverage Gate** - Quality threshold

## Writing New Tests

### Unit Test Template

```python
import pytest
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))

class TestNewFeature:
    def test_happy_path(self):
        from app.services.my_service import my_function
        result = my_function("input")
        assert result == "expected"

    def test_edge_case(self):
        from app.services.my_service import my_function
        result = my_function("")
        assert result is None

    def test_error_case(self):
        from app.services.my_service import my_function
        with pytest.raises(ValueError):
            my_function(None)
```

### Integration Test Template

```python
import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, patch

class TestNewEndpoint:
    @pytest.mark.asyncio
    @patch("app.api.v1.my_endpoint.get_db")
    async def test_success(self, mock_db):
        from app.main import app

        session = AsyncMock()
        mock_db.return_value = session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/v1/my-endpoint")

        assert response.status_code == 200
```
