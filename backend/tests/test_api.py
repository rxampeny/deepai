"""
API endpoint tests for the RAG system.

Tests the FastAPI endpoints for proper request/response handling,
error cases, and integration with the RAG system.
"""

import pytest
from fastapi import status
from unittest.mock import Mock, patch


# ============================================================================
# Root Endpoint Tests
# ============================================================================

@pytest.mark.api
class TestRootEndpoint:
    """Tests for the root endpoint (/)."""

    def test_root_endpoint_returns_success(self, test_client):
        """Test that the root endpoint returns a successful response."""
        response = test_client.get("/")

        assert response.status_code == status.HTTP_200_OK
        assert "message" in response.json()

    def test_root_endpoint_returns_json(self, test_client):
        """Test that the root endpoint returns JSON content."""
        response = test_client.get("/")

        assert response.headers["content-type"] == "application/json"


# ============================================================================
# Query Endpoint Tests
# ============================================================================

@pytest.mark.api
class TestQueryEndpoint:
    """Tests for the /api/query endpoint."""

    def test_query_with_new_session(self, test_client, sample_query_response):
        """Test querying without a session ID creates a new session."""
        payload = {
            "query": "What is machine learning?",
            "session_id": None
        }

        response = test_client.post("/api/query", json=payload)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Verify response structure
        assert "answer" in data
        assert "sources" in data
        assert "session_id" in data

        # Verify session was created
        assert data["session_id"] is not None
        assert len(data["session_id"]) > 0

    def test_query_with_existing_session(self, test_client, sample_query_response):
        """Test querying with an existing session ID."""
        payload = {
            "query": "What is neural network?",
            "session_id": "test-session-123"
        }

        response = test_client.post("/api/query", json=payload)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Verify the session ID is preserved
        assert data["session_id"] == "test-session-123"
        assert "answer" in data
        assert "sources" in data

    def test_query_response_structure(self, test_client):
        """Test that query response has correct structure."""
        payload = {
            "query": "Explain deep learning",
            "session_id": None
        }

        response = test_client.post("/api/query", json=payload)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Verify all required fields are present
        assert isinstance(data["answer"], str)
        assert isinstance(data["sources"], list)
        assert isinstance(data["session_id"], str)

    def test_query_with_empty_string(self, test_client):
        """Test querying with an empty query string."""
        payload = {
            "query": "",
            "session_id": None
        }

        response = test_client.post("/api/query", json=payload)

        # Should still return 200 (validation happens at RAG system level)
        assert response.status_code == status.HTTP_200_OK

    def test_query_missing_query_field(self, test_client):
        """Test that missing query field returns validation error."""
        payload = {
            "session_id": "test-session-123"
        }

        response = test_client.post("/api/query", json=payload)

        # FastAPI validation should fail
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_query_invalid_json(self, test_client):
        """Test that invalid JSON returns error."""
        response = test_client.post(
            "/api/query",
            data="invalid json{",
            headers={"Content-Type": "application/json"}
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_query_handles_rag_system_exception(self, test_client, mock_rag_system):
        """Test that exceptions from RAG system are handled properly."""
        # Configure mock to raise an exception
        mock_rag_system.query.side_effect = Exception("RAG system error")

        payload = {
            "query": "What is AI?",
            "session_id": None
        }

        response = test_client.post("/api/query", json=payload)

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert "detail" in response.json()

    def test_query_content_type_validation(self, test_client):
        """Test that non-JSON content type is rejected."""
        response = test_client.post(
            "/api/query",
            data="query=test",
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )

        # Should fail validation
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_query_with_long_query_string(self, test_client):
        """Test querying with a very long query string."""
        long_query = "What is machine learning? " * 100
        payload = {
            "query": long_query,
            "session_id": None
        }

        response = test_client.post("/api/query", json=payload)

        # Should handle long queries
        assert response.status_code == status.HTTP_200_OK

    def test_query_with_special_characters(self, test_client):
        """Test querying with special characters in query."""
        payload = {
            "query": "What is ML? (Machine Learning) & AI?!",
            "session_id": None
        }

        response = test_client.post("/api/query", json=payload)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "answer" in data

    def test_query_sources_format(self, test_client):
        """Test that sources are returned as a list of strings."""
        payload = {
            "query": "What is neural network?",
            "session_id": None
        }

        response = test_client.post("/api/query", json=payload)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Verify sources is a list
        assert isinstance(data["sources"], list)
        # All items should be strings
        assert all(isinstance(source, str) for source in data["sources"])

    def test_multiple_queries_same_session(self, test_client):
        """Test multiple queries using the same session ID."""
        session_id = "test-session-456"

        # First query
        response1 = test_client.post("/api/query", json={
            "query": "What is ML?",
            "session_id": session_id
        })
        assert response1.status_code == status.HTTP_200_OK

        # Second query with same session
        response2 = test_client.post("/api/query", json={
            "query": "What is deep learning?",
            "session_id": session_id
        })
        assert response2.status_code == status.HTTP_200_OK

        # Both should return the same session ID
        assert response1.json()["session_id"] == session_id
        assert response2.json()["session_id"] == session_id


# ============================================================================
# Courses Endpoint Tests
# ============================================================================

@pytest.mark.api
class TestCoursesEndpoint:
    """Tests for the /api/courses endpoint."""

    def test_get_courses_returns_success(self, test_client):
        """Test that the courses endpoint returns successfully."""
        response = test_client.get("/api/courses")

        assert response.status_code == status.HTTP_200_OK

    def test_get_courses_response_structure(self, test_client):
        """Test that courses response has correct structure."""
        response = test_client.get("/api/courses")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Verify required fields
        assert "total_courses" in data
        assert "course_titles" in data

        # Verify types
        assert isinstance(data["total_courses"], int)
        assert isinstance(data["course_titles"], list)

    def test_get_courses_returns_course_count(self, test_client):
        """Test that total_courses matches the number of course titles."""
        response = test_client.get("/api/courses")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Total should match the list length
        assert data["total_courses"] == len(data["course_titles"])

    def test_get_courses_titles_are_strings(self, test_client):
        """Test that all course titles are strings."""
        response = test_client.get("/api/courses")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # All titles should be strings
        assert all(isinstance(title, str) for title in data["course_titles"])

    def test_get_courses_handles_exception(self, test_client, mock_rag_system):
        """Test that exceptions from RAG system are handled."""
        # Configure mock to raise an exception
        mock_rag_system.get_course_analytics.side_effect = Exception("Database error")

        response = test_client.get("/api/courses")

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert "detail" in response.json()

    def test_get_courses_with_no_courses(self, test_client, mock_rag_system):
        """Test courses endpoint when no courses exist."""
        # Configure mock to return empty results
        mock_rag_system.get_course_analytics.return_value = {
            "total_courses": 0,
            "course_titles": []
        }

        response = test_client.get("/api/courses")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        assert data["total_courses"] == 0
        assert data["course_titles"] == []

    def test_get_courses_does_not_accept_post(self, test_client):
        """Test that POST requests to /api/courses are rejected."""
        response = test_client.post("/api/courses", json={})

        # Should return 405 Method Not Allowed
        assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED

    def test_get_courses_content_type(self, test_client):
        """Test that courses endpoint returns JSON."""
        response = test_client.get("/api/courses")

        assert response.status_code == status.HTTP_200_OK
        assert "application/json" in response.headers["content-type"]


# ============================================================================
# CORS and Headers Tests
# ============================================================================

@pytest.mark.api
class TestCORSAndHeaders:
    """Tests for CORS headers and middleware."""

    @pytest.mark.skip(reason="TestClient doesn't include CORS headers in responses")
    def test_cors_headers_present_on_query(self, test_client):
        """Test that CORS headers are present on query endpoint."""
        response = test_client.post("/api/query", json={
            "query": "test",
            "session_id": None
        })

        # Should have CORS headers (set by middleware)
        assert "access-control-allow-origin" in response.headers

    @pytest.mark.skip(reason="TestClient doesn't include CORS headers in responses")
    def test_cors_headers_present_on_courses(self, test_client):
        """Test that CORS headers are present on courses endpoint."""
        response = test_client.get("/api/courses")

        # Should have CORS headers
        assert "access-control-allow-origin" in response.headers

    @pytest.mark.skip(reason="TestClient handles OPTIONS differently than real server")
    def test_options_request_for_preflight(self, test_client):
        """Test that OPTIONS requests work for CORS preflight."""
        response = test_client.options("/api/query")

        # Should return success for preflight
        assert response.status_code in [status.HTTP_200_OK, status.HTTP_204_NO_CONTENT]


# ============================================================================
# Integration Tests
# ============================================================================

@pytest.mark.integration
class TestAPIIntegration:
    """Integration tests that test multiple endpoints together."""

    def test_query_then_get_courses(self, test_client):
        """Test querying and then getting course statistics."""
        # First, make a query
        query_response = test_client.post("/api/query", json={
            "query": "What is machine learning?",
            "session_id": None
        })
        assert query_response.status_code == status.HTTP_200_OK

        # Then get course statistics
        courses_response = test_client.get("/api/courses")
        assert courses_response.status_code == status.HTTP_200_OK

        # Both should succeed
        query_data = query_response.json()
        courses_data = courses_response.json()

        assert "answer" in query_data
        assert "course_titles" in courses_data

    def test_multiple_concurrent_queries(self, test_client):
        """Test that multiple queries can be made concurrently."""
        queries = [
            "What is machine learning?",
            "Explain neural networks",
            "What is deep learning?"
        ]

        responses = []
        for query_text in queries:
            response = test_client.post("/api/query", json={
                "query": query_text,
                "session_id": None
            })
            responses.append(response)

        # All should succeed
        assert all(r.status_code == status.HTTP_200_OK for r in responses)

        # All should have session IDs (mock returns same ID, which is expected)
        session_ids = [r.json()["session_id"] for r in responses]
        assert all(session_id is not None for session_id in session_ids)

    def test_api_endpoints_exist(self, test_client):
        """Test that all expected API endpoints exist."""
        # Test that all endpoints respond (not 404)
        endpoints = [
            ("/", "GET"),
            ("/api/query", "POST"),
            ("/api/courses", "GET"),
        ]

        for path, method in endpoints:
            if method == "GET":
                response = test_client.get(path)
            else:  # POST
                response = test_client.post(path, json={
                    "query": "test",
                    "session_id": None
                })

            # Should not be 404
            assert response.status_code != status.HTTP_404_NOT_FOUND


# ============================================================================
# Error Handling Tests
# ============================================================================

@pytest.mark.api
class TestErrorHandling:
    """Tests for proper error handling across endpoints."""

    def test_nonexistent_endpoint_returns_404(self, test_client):
        """Test that requests to non-existent endpoints return 404."""
        response = test_client.get("/api/nonexistent")

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_invalid_method_on_query_endpoint(self, test_client):
        """Test that invalid HTTP methods are rejected."""
        response = test_client.get("/api/query")

        # GET not allowed on /api/query (only POST)
        assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED

    def test_malformed_request_body(self, test_client):
        """Test handling of malformed request bodies."""
        response = test_client.post(
            "/api/query",
            content=b"\x80\x81\x82",  # Invalid UTF-8
            headers={"Content-Type": "application/json"}
        )

        # Should return validation error (400 or 422 are both acceptable)
        assert response.status_code in [
            status.HTTP_400_BAD_REQUEST,
            status.HTTP_422_UNPROCESSABLE_ENTITY
        ]
