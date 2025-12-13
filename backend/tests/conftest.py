"""
Shared fixtures for RAG System tests
"""
import pytest
import tempfile
import shutil
from pathlib import Path
from unittest.mock import MagicMock, Mock
from typing import List, Dict, Any
import sys
import os

# Add parent directory to path to import modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from config import Config
from models import Course, Lesson, CourseChunk
from vector_store import VectorStore, SearchResults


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


# ===== AI Generator Test Fixtures =====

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
