"""
Diagnostic tests to identify the root cause of "query failed" errors

These tests should be run FIRST to identify the exact failure point.
Run with: uv run pytest tests/test_diagnostics.py -v -s --tb=short
"""
import pytest
import sys
import os
import traceback

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from config import Config
from rag_system import RAGSystem
from search_tools import CourseSearchTool, CourseOutlineTool
import anthropic


@pytest.mark.diagnostic
class TestAnthropicAPIConnectivity:
    """Test Anthropic API connectivity and configuration"""

    def test_anthropic_api_key_valid(self):
        """Test if API key is set and has correct format"""
        config = Config()
        api_key = config.ANTHROPIC_API_KEY

        # Check API key exists
        assert api_key, "ANTHROPIC_API_KEY is not set in environment"
        assert api_key != "", "ANTHROPIC_API_KEY is empty"

        # Check API key format
        assert api_key.startswith("sk-ant-"), f"API key should start with 'sk-ant-' but starts with '{api_key[:10]}...'"

        print(f"\n✓ API key format is valid: {api_key[:15]}...")

    @pytest.mark.slow
    def test_anthropic_model_name_valid(self):
        """
        Test if the configured model name is valid by making a real API call

        This is the MOST LIKELY failure point.
        Expected to fail with "model not found" if model name is incorrect.
        """
        config = Config()

        print(f"\n Testing model: {config.ANTHROPIC_MODEL}")

        try:
            client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

            # Make minimal API call to test model name
            response = client.messages.create(
                model=config.ANTHROPIC_MODEL,
                max_tokens=1,  # Minimal tokens to reduce cost
                messages=[{"role": "user", "content": "Hi"}]
            )

            print(f"✓ Model '{config.ANTHROPIC_MODEL}' is valid")
            print(f"✓ Response ID: {response.id}")

        except anthropic.NotFoundError as e:
            pytest.fail(
                f"\n❌ MODEL NOT FOUND ERROR\n"
                f"Model name '{config.ANTHROPIC_MODEL}' is invalid.\n"
                f"Error: {str(e)}\n\n"
                f"FIX: Update backend/config.py line 13 with correct model name.\n"
                f"Valid models include: claude-sonnet-4-20241022, claude-opus-4-20250514, etc.\n"
                f"Check https://docs.anthropic.com/en/docs/about-claude/models for current models."
            )
        except anthropic.AuthenticationError as e:
            pytest.fail(f"\n❌ AUTHENTICATION ERROR\nAPI key is invalid: {str(e)}")
        except anthropic.RateLimitError as e:
            pytest.fail(f"\n❌ RATE LIMIT ERROR\nAPI rate limit exceeded: {str(e)}")
        except Exception as e:
            pytest.fail(f"\n❌ UNEXPECTED ERROR\n{type(e).__name__}: {str(e)}")

    @pytest.mark.slow
    def test_anthropic_api_basic_call(self):
        """Test basic Anthropic API call without tools"""
        config = Config()

        print(f"\nMaking basic API call to {config.ANTHROPIC_MODEL}...")

        try:
            client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

            response = client.messages.create(
                model=config.ANTHROPIC_MODEL,
                max_tokens=50,
                temperature=0,
                messages=[{"role": "user", "content": "What is 2+2? Answer in one word."}]
            )

            answer = response.content[0].text
            print(f"✓ API call successful")
            print(f"✓ Response: {answer}")

            assert response.stop_reason == "end_turn", f"Unexpected stop_reason: {response.stop_reason}"

        except Exception as e:
            pytest.fail(
                f"\n❌ API CALL FAILED\n"
                f"{type(e).__name__}: {str(e)}\n"
                f"This suggests a problem with API connectivity or configuration."
            )

    @pytest.mark.slow
    def test_anthropic_api_with_tools(self):
        """Test Anthropic API call WITH tool definitions"""
        config = Config()

        print(f"\nTesting API call with tools...")

        # Define a simple test tool
        tools = [{
            "name": "test_tool",
            "description": "A test tool",
            "input_schema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Test query"}
                },
                "required": ["query"]
            }
        }]

        try:
            client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

            response = client.messages.create(
                model=config.ANTHROPIC_MODEL,
                max_tokens=50,
                temperature=0,
                messages=[{"role": "user", "content": "What is the capital of France?"}],
                tools=tools,
                tool_choice={"type": "auto"}
            )

            print(f"✓ API call with tools successful")
            print(f"✓ Stop reason: {response.stop_reason}")

            # Should either answer directly or try to use tool
            assert response.stop_reason in ["end_turn", "tool_use"], \
                f"Unexpected stop_reason: {response.stop_reason}"

        except Exception as e:
            pytest.fail(
                f"\n❌ API CALL WITH TOOLS FAILED\n"
                f"{type(e).__name__}: {str(e)}\n"
                f"This suggests tool definitions are incompatible with the API."
            )


@pytest.mark.diagnostic
class TestChromaDBData:
    """Test ChromaDB data availability"""

    def test_chromadb_data_exists(self):
        """Test that real ChromaDB has data loaded"""
        config = Config()

        # Check if ChromaDB directory exists
        chroma_path = os.path.join(os.path.dirname(__file__), '..', config.CHROMA_PATH)
        assert os.path.exists(chroma_path), f"ChromaDB directory doesn't exist at {chroma_path}"

        print(f"\n✓ ChromaDB directory exists at: {chroma_path}")

        # Try to connect and check data
        try:
            from vector_store import VectorStore

            store = VectorStore(config.CHROMA_PATH, config.EMBEDDING_MODEL, config.MAX_RESULTS)

            course_count = store.get_course_count()
            course_titles = store.get_existing_course_titles()

            print(f"✓ ChromaDB connected successfully")
            print(f"✓ Courses loaded: {course_count}")
            if course_titles:
                print(f"✓ Course titles:")
                for title in course_titles:
                    print(f"  - {title}")

            assert course_count > 0, "No courses loaded in ChromaDB"

        except Exception as e:
            pytest.fail(f"\n❌ ChromaDB ERROR\n{type(e).__name__}: {str(e)}")


@pytest.mark.diagnostic
class TestToolExecution:
    """Test tool execution in isolation (without API calls)"""

    def test_course_search_tool_execution(self, vector_store_with_data):
        """Test CourseSearchTool.execute() directly without Anthropic API"""
        print("\nTesting CourseSearchTool.execute() in isolation...")

        tool = CourseSearchTool(vector_store_with_data)

        # Execute search
        result = tool.execute(query="What is MCP?", course_name="Test Course")

        print(f"✓ Tool executed successfully")
        print(f"✓ Result preview: {result[:100]}...")

        # Should return formatted results, not an error
        assert "Search error" not in result, f"Search tool returned error: {result}"
        assert isinstance(result, str), "Tool should return string"
        assert len(result) > 0, "Tool returned empty result"

    def test_course_outline_tool_execution(self, vector_store_with_data):
        """Test CourseOutlineTool.execute() directly without Anthropic API"""
        print("\nTesting CourseOutlineTool.execute() in isolation...")

        tool = CourseOutlineTool(vector_store_with_data)

        # Execute outline query
        result = tool.execute(course_name="Test Course")

        print(f"✓ Tool executed successfully")
        print(f"✓ Result:\n{result}")

        # Should return formatted outline
        assert "Course:" in result, "Outline should contain course title"
        assert "Lesson" in result, "Outline should contain lessons"
        assert isinstance(result, str), "Tool should return string"


@pytest.mark.diagnostic
@pytest.mark.slow
class TestActualProductionError:
    """Capture the ACTUAL error happening in production"""

    def test_capture_actual_error_from_query(self):
        """
        This test attempts to reproduce the production error by creating
        a real RAGSystem and making a query.

        This is the MOST IMPORTANT diagnostic test.
        """
        print("\n" + "="*60)
        print("CAPTURING ACTUAL PRODUCTION ERROR")
        print("="*60)

        config = Config()

        try:
            # Create real RAG system
            rag_system = RAGSystem(config)

            print(f"✓ RAG system initialized")
            print(f"✓ Tools registered: {len(rag_system.tool_manager.tools)}")

            # Try a simple query that should work
            print(f"\nAttempting query: 'What is MCP?'")

            answer, sources = rag_system.query("What is MCP?", session_id=None)

            print(f"\n✓✓✓ QUERY SUCCESSFUL! ✓✓✓")
            print(f"Answer: {answer[:200]}...")
            print(f"Sources: {sources}")

            # If we get here, the system is working!
            assert len(answer) > 0, "Answer should not be empty"

        except anthropic.NotFoundError as e:
            error_msg = str(e)
            print(f"\n❌ MODEL NOT FOUND ERROR - This is the root cause!")
            print(f"Error: {error_msg}")
            print(f"\nFIX: Update config.py with correct model name")

            pytest.fail(
                f"\n{'='*60}\n"
                f"ROOT CAUSE IDENTIFIED: Invalid Model Name\n"
                f"{'='*60}\n"
                f"Error: {error_msg}\n\n"
                f"The model name '{config.ANTHROPIC_MODEL}' is not found.\n"
                f"Update backend/config.py line 13 with a valid model name.\n"
            )

        except anthropic.AuthenticationError as e:
            print(f"\n❌ AUTHENTICATION ERROR")
            print(f"Error: {str(e)}")
            print(f"\nFIX: Check your ANTHROPIC_API_KEY in .env file")

            pytest.fail(f"Authentication error: {str(e)}")

        except anthropic.RateLimitError as e:
            print(f"\n❌ RATE LIMIT ERROR")
            print(f"Error: {str(e)}")
            print(f"\nFIX: Wait or upgrade your Anthropic plan")

            pytest.fail(f"Rate limit error: {str(e)}")

        except anthropic.APIError as e:
            print(f"\n❌ ANTHROPIC API ERROR")
            print(f"Error type: {type(e).__name__}")
            print(f"Error: {str(e)}")

            pytest.fail(f"Anthropic API error: {type(e).__name__}: {str(e)}")

        except Exception as e:
            print(f"\n❌ UNEXPECTED ERROR")
            print(f"Error type: {type(e).__name__}")
            print(f"Error: {str(e)}")
            print(f"\nFull traceback:")
            traceback.print_exc()

            pytest.fail(
                f"\n{'='*60}\n"
                f"ROOT CAUSE IDENTIFIED: {type(e).__name__}\n"
                f"{'='*60}\n"
                f"{str(e)}\n\n"
                f"See traceback above for details.\n"
            )


if __name__ == "__main__":
    # Allow running this file directly for quick testing
    pytest.main([__file__, "-v", "-s", "--tb=short"])
