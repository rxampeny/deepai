"""
Shared pytest fixtures and test configuration for the RAG system tests.

This module provides reusable fixtures for mocking components, test data,
and the FastAPI test client.
"""

import pytest
from unittest.mock import Mock, MagicMock, patch
from typing import List, Dict
import sys
import os

# Add parent directory to path so we can import backend modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel
from typing import Optional

# Import models for test data
from models import Course, Lesson, CourseChunk


# ============================================================================
# Configuration Fixtures
# ============================================================================

@pytest.fixture
def mock_config():
    """Provides a mock configuration object for tests."""
    config = Mock()
    config.ANTHROPIC_API_KEY = "test-api-key-12345"
    config.ANTHROPIC_MODEL = "claude-sonnet-4-20250514"
    config.EMBEDDING_MODEL = "all-MiniLM-L6-v2"
    config.CHUNK_SIZE = 800
    config.CHUNK_OVERLAP = 100
    config.MAX_RESULTS = 5
    config.MAX_HISTORY = 2
    config.CHROMA_PATH = "./test_chroma_db"
    return config


# ============================================================================
# Test Data Fixtures
# ============================================================================

@pytest.fixture
def sample_course():
    """Provides a sample course object for testing."""
    return Course(
        title="Introduction to Machine Learning",
        course_link="https://example.com/ml-course",
        instructor="Dr. Jane Smith",
        lessons=[
            Lesson(
                lesson_number=0,
                title="Course Overview",
                lesson_link="https://example.com/ml-course/lesson-0"
            ),
            Lesson(
                lesson_number=1,
                title="Linear Regression",
                lesson_link="https://example.com/ml-course/lesson-1"
            ),
            Lesson(
                lesson_number=2,
                title="Neural Networks",
                lesson_link="https://example.com/ml-course/lesson-2"
            ),
        ]
    )


@pytest.fixture
def sample_course_chunks(sample_course):
    """Provides sample course chunks for testing."""
    return [
        CourseChunk(
            content="Machine learning is a subset of artificial intelligence...",
            course_title=sample_course.title,
            lesson_number=0,
            chunk_index=0
        ),
        CourseChunk(
            content="Linear regression is a supervised learning algorithm...",
            course_title=sample_course.title,
            lesson_number=1,
            chunk_index=0
        ),
        CourseChunk(
            content="Neural networks are inspired by biological neural networks...",
            course_title=sample_course.title,
            lesson_number=2,
            chunk_index=0
        ),
    ]


@pytest.fixture
def sample_query_response():
    """Provides a sample query response for testing."""
    return {
        "answer": "Machine learning is a subset of artificial intelligence that enables computers to learn from data.",
        "sources": ["Introduction to Machine Learning - Lesson 0"],
        "session_id": "test-session-123"
    }


# ============================================================================
# Mock Component Fixtures
# ============================================================================

@pytest.fixture
def mock_rag_system(sample_query_response):
    """Provides a mock RAG system for testing."""
    rag_system = Mock()

    # Mock session manager
    rag_system.session_manager = Mock()
    rag_system.session_manager.create_session.return_value = "test-session-123"

    # Mock query method
    rag_system.query.return_value = (
        sample_query_response["answer"],
        sample_query_response["sources"]
    )

    # Mock course analytics
    rag_system.get_course_analytics.return_value = {
        "total_courses": 4,
        "course_titles": [
            "Introduction to Machine Learning",
            "Deep Learning Fundamentals",
            "Natural Language Processing",
            "Computer Vision Basics"
        ]
    }

    # Mock add_course_folder method
    rag_system.add_course_folder.return_value = (4, 150)

    return rag_system


@pytest.fixture
def mock_vector_store(sample_course, sample_course_chunks):
    """Provides a mock vector store for testing."""
    vector_store = Mock()

    # Mock search results
    vector_store.search.return_value = [
        {
            "content": chunk.content,
            "course_title": chunk.course_title,
            "lesson_number": chunk.lesson_number
        }
        for chunk in sample_course_chunks
    ]

    # Mock course metadata methods
    vector_store.get_course_count.return_value = 4
    vector_store.get_existing_course_titles.return_value = [
        "Introduction to Machine Learning",
        "Deep Learning Fundamentals"
    ]

    return vector_store


@pytest.fixture
def mock_ai_generator():
    """Provides a mock AI generator for testing."""
    ai_generator = Mock()
    ai_generator.generate_response.return_value = (
        "Machine learning is a subset of artificial intelligence."
    )
    return ai_generator


@pytest.fixture
def mock_session_manager():
    """Provides a mock session manager for testing."""
    session_manager = Mock()
    session_manager.create_session.return_value = "test-session-123"
    session_manager.get_conversation_history.return_value = (
        "User: What is machine learning?\n"
        "Assistant: Machine learning is a subset of AI."
    )
    return session_manager


# ============================================================================
# FastAPI Test App and Client
# ============================================================================

@pytest.fixture
def test_app(mock_rag_system):
    """
    Creates a test FastAPI app without static file mounting.

    This avoids import issues from the main app.py which tries to mount
    the ../frontend directory that doesn't exist in the test environment.
    """
    from pydantic import BaseModel
    from typing import List, Optional
    from fastapi import FastAPI, HTTPException
    from fastapi.middleware.cors import CORSMiddleware

    # Define request/response models inline
    class QueryRequest(BaseModel):
        query: str
        session_id: Optional[str] = None

    class QueryResponse(BaseModel):
        answer: str
        sources: List[str]
        session_id: str

    class CourseStats(BaseModel):
        total_courses: int
        course_titles: List[str]

    # Create test app
    app = FastAPI(title="Course Materials RAG System - Test")

    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Define API endpoints inline (same logic as app.py but without static files)
    @app.post("/api/query", response_model=QueryResponse)
    async def query_documents(request: QueryRequest):
        try:
            session_id = request.session_id
            if not session_id:
                session_id = mock_rag_system.session_manager.create_session()

            answer, sources = mock_rag_system.query(request.query, session_id)

            return QueryResponse(
                answer=answer,
                sources=sources,
                session_id=session_id
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/courses", response_model=CourseStats)
    async def get_course_stats():
        try:
            analytics = mock_rag_system.get_course_analytics()
            return CourseStats(
                total_courses=analytics["total_courses"],
                course_titles=analytics["course_titles"]
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/")
    async def root():
        return {"message": "RAG System API - Test Mode"}

    return app


@pytest.fixture
def test_client(test_app):
    """Provides a test client for the FastAPI app."""
    return TestClient(test_app)


# ============================================================================
# Utility Fixtures
# ============================================================================

@pytest.fixture
def temp_test_dir(tmp_path):
    """Provides a temporary directory for test files."""
    return tmp_path


@pytest.fixture
def sample_document_content():
    """Provides sample document content for testing document processing."""
    return """Course Title: Introduction to Machine Learning
Course Link: https://example.com/ml-course
Course Instructor: Dr. Jane Smith

Lesson 0: Course Overview
Lesson Link: https://example.com/ml-course/lesson-0
Machine learning is a subset of artificial intelligence that focuses on
building systems that can learn from and make decisions based on data.

Lesson 1: Linear Regression
Lesson Link: https://example.com/ml-course/lesson-1
Linear regression is a supervised learning algorithm used for predicting
a continuous output variable based on one or more input features.

Lesson 2: Neural Networks
Neural networks are computational models inspired by biological neural
networks in animal brains. They consist of interconnected nodes (neurons).
"""


@pytest.fixture(autouse=True)
def reset_mocks():
    """Automatically reset all mocks between tests."""
    yield
    # Cleanup happens here after each test
    patch.stopall()
