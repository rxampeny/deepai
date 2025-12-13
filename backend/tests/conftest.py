"""
Shared pytest fixtures and test configuration for the RAG system tests.

This module provides reusable fixtures for:
- Mocking components (VectorStore, AIGenerator, SessionManager, etc.)
- Test data (courses, chunks, search results)
- FastAPI test client
- Anthropic API client mocks with various response patterns
"""

import pytest
import tempfile
import shutil
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch
from typing import List, Dict, Any
import sys
import os

# Add parent directory to path to import modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from config import Config
from models import Course, Lesson, CourseChunk
from vector_store import VectorStore, SearchResults
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel
from typing import Optional


# ============================================================================
# Configuration Fixtures
# ============================================================================

@pytest.fixture
def temp_chroma_db():
    """Create a temporary ChromaDB directory for testing"""
    temp_dir = tempfile.mkdtemp()
    yield temp_dir
    # Cleanup after test
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def config_test(temp_chroma_db):
    """Test configuration with temp ChromaDB path"""
    config = Config()
    config.CHROMA_PATH = temp_chroma_db
    return config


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
    """Create a sample course for testing"""
    return Course(
        title="Test Course: Introduction to MCP",
        instructor="Test Instructor",
        course_link="https://example.com/test-course",
        lessons=[
            Lesson(
                lesson_number=0,
                title="Introduction to Model Context Protocol",
                lesson_link="https://example.com/test-course/lesson-0"
            ),
            Lesson(
                lesson_number=1,
                title="Getting Started with MCP",
                lesson_link="https://example.com/test-course/lesson-1"
            ),
            Lesson(
                lesson_number=2,
                title="Advanced MCP Concepts",
                lesson_link="https://example.com/test-course/lesson-2"
            )
        ]
    )


@pytest.fixture
def sample_course_chunks(sample_course):
    """Create sample course chunks for testing"""
    return [
        CourseChunk(
            content=f"Course {sample_course.title} Lesson 0 content: This lesson introduces the Model Context Protocol (MCP) and its core concepts.",
            course_title=sample_course.title,
            lesson_number=0,
            chunk_index=0
        ),
        CourseChunk(
            content=f"Course {sample_course.title} Lesson 0 content: MCP enables rich context sharing between AI applications and external data sources.",
            course_title=sample_course.title,
            lesson_number=0,
            chunk_index=1
        ),
        CourseChunk(
            content=f"Course {sample_course.title} Lesson 1 content: To get started with MCP, you need to install the necessary dependencies and configure your environment.",
            course_title=sample_course.title,
            lesson_number=1,
            chunk_index=2
        ),
        CourseChunk(
            content=f"Course {sample_course.title} Lesson 2 content: Advanced concepts include custom servers, tool integration, and performance optimization.",
            course_title=sample_course.title,
            lesson_number=2,
            chunk_index=3
        )
    ]


@pytest.fixture
def sample_query_response():
    """Provides a sample query response for testing."""
    return {
        "answer": "MCP (Model Context Protocol) is a protocol for rich context sharing between AI applications.",
        "sources": ["Test Course: Introduction to MCP - Lesson 0"],
        "session_id": "test-session-123"
    }


@pytest.fixture
def sample_document_content():
    """Provides sample document content for testing document processing."""
    return """Course Title: Test Course: Introduction to MCP
Course Link: https://example.com/test-course
Course Instructor: Test Instructor

Lesson 0: Introduction to Model Context Protocol
Lesson Link: https://example.com/test-course/lesson-0
This lesson introduces the Model Context Protocol (MCP) and its core concepts.
MCP enables rich context sharing between AI applications and external data sources.

Lesson 1: Getting Started with MCP
Lesson Link: https://example.com/test-course/lesson-1
To get started with MCP, you need to install the necessary dependencies and configure your environment.

Lesson 2: Advanced MCP Concepts
Advanced concepts include custom servers, tool integration, and performance optimization.
"""


# ============================================================================
# VectorStore Fixtures
# ============================================================================

@pytest.fixture
def vector_store_with_data(config_test, sample_course, sample_course_chunks):
    """Create a VectorStore populated with test data"""
    store = VectorStore(
        config_test.CHROMA_PATH,
        config_test.EMBEDDING_MODEL,
        config_test.MAX_RESULTS
    )

    # Add course metadata
    store.add_course_metadata(sample_course)

    # Add course content chunks
    store.add_course_content(sample_course_chunks)

    return store


@pytest.fixture
def mock_vector_store():
    """Create a mocked VectorStore for testing without ChromaDB"""
    mock_store = MagicMock(spec=VectorStore)

    # Configure default return values
    mock_store.search.return_value = SearchResults(
        documents=["Sample document content"],
        metadata=[{"course_title": "Test Course", "lesson_number": 0}],
        distances=[0.5],
        error=None
    )

    mock_store._resolve_course_name.return_value = "Test Course: Introduction to MCP"
    mock_store.get_lesson_link.return_value = "https://example.com/test-course/lesson-0"
    mock_store.get_course_link.return_value = "https://example.com/test-course"

    return mock_store


@pytest.fixture
def sample_search_results():
    """Create sample search results for testing"""
    return SearchResults(
        documents=[
            "Course Test Course Lesson 0 content: This is test content.",
            "Course Test Course Lesson 1 content: More test content."
        ],
        metadata=[
            {"course_title": "Test Course: Introduction to MCP", "lesson_number": 0, "chunk_index": 0},
            {"course_title": "Test Course: Introduction to MCP", "lesson_number": 1, "chunk_index": 2}
        ],
        distances=[0.3, 0.5],
        error=None
    )


@pytest.fixture
def empty_search_results():
    """Create empty search results for testing"""
    return SearchResults(
        documents=[],
        metadata=[],
        distances=[],
        error=None
    )


@pytest.fixture
def error_search_results():
    """Create error search results for testing"""
    return SearchResults.empty("Search error: ChromaDB connection failed")


# ============================================================================
# Anthropic Client Fixtures
# ============================================================================

@pytest.fixture
def mock_anthropic_client():
    """Create a mocked Anthropic client for testing"""
    mock_client = MagicMock()

    # Create a mock response object
    mock_response = MagicMock()
    mock_response.content = [MagicMock()]
    mock_response.content[0].text = "This is a test response from Claude."
    mock_response.content[0].type = "text"
    mock_response.stop_reason = "end_turn"
    mock_response.id = "test_message_id"

    # Configure the messages.create method
    mock_client.messages.create.return_value = mock_response

    return mock_client


@pytest.fixture
def mock_anthropic_client_with_tool_use():
    """Create a mocked Anthropic client that requests tool use"""
    mock_client = MagicMock()

    # First response: Claude wants to use a tool
    first_response = MagicMock()
    first_response.stop_reason = "tool_use"

    # Create tool use content block
    tool_use_block = MagicMock()
    tool_use_block.type = "tool_use"
    tool_use_block.id = "tool_call_123"
    tool_use_block.name = "search_course_content"
    tool_use_block.input = {
        "query": "What is MCP?",
        "course_name": "MCP"
    }

    first_response.content = [tool_use_block]
    first_response.id = "msg_first"

    # Second response: Claude's final answer after tool execution
    second_response = MagicMock()
    second_response.content = [MagicMock()]
    second_response.content[0].text = "Based on the search results, MCP is the Model Context Protocol."
    second_response.content[0].type = "text"
    second_response.stop_reason = "end_turn"
    second_response.id = "msg_second"

    # Configure messages.create to return different responses on successive calls
    mock_client.messages.create.side_effect = [first_response, second_response]

    return mock_client


@pytest.fixture
def mock_anthropic_client_sequential_tools():
    """Mock client that simulates 2 sequential tool calls"""
    mock_client = MagicMock()

    # Response 1: Claude requests first tool (get_course_outline)
    response_1 = MagicMock()
    response_1.stop_reason = "tool_use"
    tool_use_1 = MagicMock()
    tool_use_1.type = "tool_use"
    tool_use_1.id = "tool_call_1"
    tool_use_1.name = "get_course_outline"
    tool_use_1.input = {"course_name": "MCP"}
    response_1.content = [tool_use_1]

    # Response 2: Claude requests second tool (search_course_content)
    response_2 = MagicMock()
    response_2.stop_reason = "tool_use"
    tool_use_2 = MagicMock()
    tool_use_2.type = "tool_use"
    tool_use_2.id = "tool_call_2"
    tool_use_2.name = "search_course_content"
    tool_use_2.input = {"query": "lesson 4", "course_name": "MCP"}
    response_2.content = [tool_use_2]

    # Response 3: Claude provides final answer
    response_3 = MagicMock()
    response_3.stop_reason = "end_turn"
    text_block = MagicMock()
    text_block.text = "Lesson 4 covers advanced MCP concepts including custom servers and tool integration."
    text_block.type = "text"
    response_3.content = [text_block]

    mock_client.messages.create.side_effect = [response_1, response_2, response_3]

    return mock_client


@pytest.fixture
def mock_anthropic_client_max_rounds():
    """Mock client that keeps requesting tools (tests max rounds enforcement)"""
    mock_client = MagicMock()

    # Response 1: Tool use
    response_1 = MagicMock()
    response_1.stop_reason = "tool_use"
    tool_use_1 = MagicMock()
    tool_use_1.type = "tool_use"
    tool_use_1.id = "tool_1"
    tool_use_1.name = "search_course_content"
    tool_use_1.input = {"query": "test"}
    response_1.content = [tool_use_1]

    # Response 2: Another tool use
    response_2 = MagicMock()
    response_2.stop_reason = "tool_use"
    tool_use_2 = MagicMock()
    tool_use_2.type = "tool_use"
    tool_use_2.id = "tool_2"
    tool_use_2.name = "search_course_content"
    tool_use_2.input = {"query": "test2"}
    response_2.content = [tool_use_2]

    # Response 3: Final answer (forced after max rounds)
    response_3 = MagicMock()
    response_3.stop_reason = "end_turn"
    text_block = MagicMock()
    text_block.text = "Final answer after max rounds"
    text_block.type = "text"
    response_3.content = [text_block]

    mock_client.messages.create.side_effect = [response_1, response_2, response_3]

    return mock_client


@pytest.fixture
def mock_anthropic_client_early_termination():
    """Mock client that returns text after 1 tool call"""
    mock_client = MagicMock()

    # Response 1: Tool use
    response_1 = MagicMock()
    response_1.stop_reason = "tool_use"
    tool_use = MagicMock()
    tool_use.type = "tool_use"
    tool_use.id = "tool_1"
    tool_use.name = "search_course_content"
    tool_use.input = {"query": "test"}
    response_1.content = [tool_use]

    # Response 2: Claude decides it has enough info and returns answer
    response_2 = MagicMock()
    response_2.stop_reason = "end_turn"
    text_block = MagicMock()
    text_block.text = "Final answer after reviewing tool results"
    text_block.type = "text"
    response_2.content = [text_block]

    mock_client.messages.create.side_effect = [response_1, response_2]

    return mock_client


@pytest.fixture
def mock_anthropic_client_with_api_error():
    """Mock client that raises API errors"""
    import anthropic
    mock_client = MagicMock()
    # Create a proper APIError with required request parameter
    mock_request = MagicMock()
    mock_client.messages.create.side_effect = anthropic.APIError(
        message="API connection failed",
        request=mock_request,
        body=None
    )
    return mock_client


@pytest.fixture
def mock_anthropic_client_max_tokens():
    """Mock client that returns response with max_tokens stop reason"""
    mock_client = MagicMock()

    response = MagicMock()
    response.stop_reason = "max_tokens"
    text_block = MagicMock()
    text_block.text = "Partial response that was cut off due to"
    text_block.type = "text"
    response.content = [text_block]

    mock_client.messages.create.return_value = response

    return mock_client


# ============================================================================
# AI Generator and Tool Manager Fixtures
# ============================================================================

@pytest.fixture
def mock_tool_manager():
    """Create a mocked ToolManager for testing"""
    mock_manager = MagicMock()
    mock_manager.execute_tool.return_value = "Tool execution result: Sample content about MCP"
    return mock_manager


@pytest.fixture
def mock_tool_manager_with_error():
    """Create a mocked ToolManager that raises errors"""
    mock_manager = MagicMock()
    mock_manager.execute_tool.side_effect = Exception("Tool error: Database connection failed")
    return mock_manager


@pytest.fixture
def mock_ai_generator():
    """Provides a mock AI generator for testing."""
    ai_generator = Mock()
    ai_generator.generate_response.return_value = (
        "MCP (Model Context Protocol) is a protocol for context sharing."
    )
    return ai_generator


# ============================================================================
# Session Manager Fixtures
# ============================================================================

@pytest.fixture
def mock_session_manager():
    """Provides a mock session manager for testing."""
    session_manager = Mock()
    session_manager.create_session.return_value = "test-session-123"
    session_manager.get_conversation_history.return_value = (
        "User: What is MCP?\n"
        "Assistant: MCP is the Model Context Protocol."
    )
    return session_manager


# ============================================================================
# RAG System Fixtures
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
            "Test Course: Introduction to MCP",
            "Advanced MCP Techniques",
            "Building MCP Servers",
            "MCP Best Practices"
        ]
    }

    # Mock add_course_folder method
    rag_system.add_course_folder.return_value = (4, 150)

    return rag_system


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


@pytest.fixture(autouse=True)
def reset_mocks():
    """Automatically reset all mocks between tests."""
    yield
    # Cleanup happens here after each test
    patch.stopall()
