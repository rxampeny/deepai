# RAG System Tests

Comprehensive test suite for the RAG system API endpoints and components.

## Quick Start

```bash
# Run all tests
uv run pytest

# Run with verbose output
uv run pytest -v

# Run specific test file
uv run pytest backend/tests/test_api.py

# Run specific test class
uv run pytest backend/tests/test_api.py::TestQueryEndpoint

# Run specific test
uv run pytest backend/tests/test_api.py::TestQueryEndpoint::test_query_with_new_session
```

## Test Organization

### Test Files

- `test_api.py` - API endpoint tests for FastAPI routes
- `conftest.py` - Shared fixtures and test configuration

### Test Markers

Tests are organized with pytest markers for selective running:

```bash
# Run only API tests
uv run pytest -m api

# Run only integration tests
uv run pytest -m integration

# Run only unit tests (when added)
uv run pytest -m unit

# Skip slow tests (example)
uv run pytest -m "not integration"
```

## Test Coverage

### API Endpoints Tested

#### 1. Root Endpoint (`/`)
- Basic connectivity
- JSON response format

#### 2. Query Endpoint (`POST /api/query`)
- New session creation
- Existing session handling
- Response structure validation
- Empty and special character queries
- Long query handling
- Error handling (missing fields, invalid JSON)
- Exception handling from RAG system
- Multiple queries with same session

#### 3. Courses Endpoint (`GET /api/courses`)
- Successful response
- Response structure validation
- Course count accuracy
- Empty course list handling
- Exception handling
- Method validation (rejects POST)

#### 4. Integration Tests
- Multiple endpoint workflow
- Concurrent query handling
- Endpoint existence validation

#### 5. Error Handling
- 404 for non-existent endpoints
- 405 for invalid HTTP methods
- Malformed request handling

## Test Fixtures

Available in `conftest.py`:

### Configuration Fixtures
- `mock_config` - Mock configuration object

### Test Data Fixtures
- `sample_course` - Sample course object with lessons
- `sample_course_chunks` - Sample course content chunks
- `sample_query_response` - Sample API response
- `sample_document_content` - Sample document text

### Mock Component Fixtures
- `mock_rag_system` - Mocked RAG system
- `mock_vector_store` - Mocked vector store
- `mock_ai_generator` - Mocked AI generator
- `mock_session_manager` - Mocked session manager

### FastAPI Test Fixtures
- `test_app` - Test FastAPI app (without static files)
- `test_client` - TestClient for making requests

### Utility Fixtures
- `temp_test_dir` - Temporary directory for file tests
- `reset_mocks` - Auto-resets mocks between tests

## Writing New Tests

### Example: Testing a New Endpoint

```python
@pytest.mark.api
class TestNewEndpoint:
    """Tests for the /api/new endpoint."""

    def test_new_endpoint_success(self, test_client):
        """Test that the new endpoint returns successfully."""
        response = test_client.get("/api/new")

        assert response.status_code == 200
        assert "data" in response.json()
```

### Using Fixtures

```python
def test_with_mock_data(self, test_client, sample_course, mock_rag_system):
    """Test using sample data and mocked RAG system."""
    # Configure mock behavior
    mock_rag_system.some_method.return_value = "expected result"

    # Make request
    response = test_client.post("/api/endpoint", json={
        "course_title": sample_course.title
    })

    # Verify
    assert response.status_code == 200
```

## Test Configuration

Configuration is in `pyproject.toml`:

```toml
[tool.pytest.ini_options]
testpaths = ["backend/tests"]
python_files = ["test_*.py"]
python_classes = ["Test*"]
python_functions = ["test_*"]
asyncio_mode = "auto"
```

### Key Settings

- **testpaths**: Automatically discovers tests in `backend/tests/`
- **asyncio_mode**: Auto-detects async tests
- **filterwarnings**: Suppresses deprecation warnings for cleaner output
- **addopts**: Verbose output, short tracebacks, strict markers

## Common Testing Patterns

### Testing Success Cases

```python
def test_endpoint_success(self, test_client):
    response = test_client.get("/api/endpoint")
    assert response.status_code == 200
    assert "expected_field" in response.json()
```

### Testing Error Cases

```python
def test_endpoint_error(self, test_client, mock_rag_system):
    # Configure mock to raise exception
    mock_rag_system.method.side_effect = Exception("Error message")

    response = test_client.get("/api/endpoint")
    assert response.status_code == 500
```

### Testing Validation

```python
def test_invalid_input(self, test_client):
    response = test_client.post("/api/endpoint", json={
        "missing": "required_field"
    })
    assert response.status_code == 422  # Validation error
```

## Test Isolation

Each test is fully isolated:
- Mocks are automatically reset between tests
- Test app is created fresh for each test
- No shared state between tests

## Debugging Tests

```bash
# Run with print statements visible
uv run pytest -v -s

# Stop on first failure
uv run pytest -x

# Run last failed tests
uv run pytest --lf

# Run tests matching pattern
uv run pytest -k "query"

# Show local variables on failure
uv run pytest -l
```

## Current Test Statistics

- **Total Tests**: 31
- **Passing**: 28
- **Skipped**: 3 (CORS tests - TestClient limitation)
- **Test Classes**: 5
- **Coverage Areas**:
  - Root endpoint: 2 tests
  - Query endpoint: 12 tests
  - Courses endpoint: 8 tests
  - CORS/Headers: 3 tests (skipped)
  - Integration: 3 tests
  - Error handling: 3 tests

## Adding Component Tests

When adding unit tests for individual components (vector_store, ai_generator, etc.):

1. Create new test file: `test_<component>.py`
2. Import component and required fixtures
3. Add `@pytest.mark.unit` decorator
4. Test individual methods in isolation

Example structure:

```python
# backend/tests/test_vector_store.py
import pytest
from vector_store import VectorStore

@pytest.mark.unit
class TestVectorStore:
    def test_search(self, mock_config):
        store = VectorStore(
            mock_config.CHROMA_PATH,
            mock_config.EMBEDDING_MODEL,
            mock_config.MAX_RESULTS
        )
        # Test search functionality
```

## Notes

- **Static Files**: Test app doesn't mount static files to avoid import issues
- **CORS Headers**: TestClient doesn't include CORS headers; these tests are skipped
- **Mock Behavior**: Mocks return consistent test data; adjust in `conftest.py` for different scenarios
- **Session IDs**: Mock session manager returns fixed session ID for testing
