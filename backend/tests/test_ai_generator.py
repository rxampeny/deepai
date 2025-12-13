"""
Tests for AIGenerator with sequential tool calling support
"""
import pytest
from unittest.mock import MagicMock, Mock
import sys
import os

# Add parent directory to path to import modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from ai_generator import AIGenerator


# ===== No Tools Tests =====

def test_direct_response_no_tools(mock_anthropic_client):
    """Test direct response without tool usage"""
    generator = AIGenerator(api_key="test", model="test")
    generator.client = mock_anthropic_client

    response = generator.generate_response(
        query="What is 2+2?",
        tools=None,
        tool_manager=None
    )

    # Verify single API call
    assert mock_anthropic_client.messages.create.call_count == 1

    # Verify response
    assert "test response" in response

    # Verify no tools were passed
    call_kwargs = mock_anthropic_client.messages.create.call_args[1]
    assert "tools" not in call_kwargs


def test_with_conversation_history(mock_anthropic_client):
    """Test that conversation history is included in system prompt"""
    generator = AIGenerator(api_key="test", model="test")
    generator.client = mock_anthropic_client

    history = "User: What is MCP?\nAssistant: MCP is Model Context Protocol."

    response = generator.generate_response(
        query="Tell me more",
        conversation_history=history,
        tools=None,
        tool_manager=None
    )

    # Verify history was included
    call_kwargs = mock_anthropic_client.messages.create.call_args[1]
    assert "Previous conversation" in call_kwargs["system"]
    assert history in call_kwargs["system"]


# ===== Single Tool Round Tests =====

def test_single_tool_call(mock_anthropic_client_with_tool_use, mock_tool_manager):
    """Test single tool call followed by final response"""
    generator = AIGenerator(api_key="test", model="test")
    generator.client = mock_anthropic_client_with_tool_use

    tool_definitions = [{"name": "search_course_content", "description": "Search courses"}]

    response = generator.generate_response(
        query="What is MCP?",
        tools=tool_definitions,
        tool_manager=mock_tool_manager
    )

    # Verify 2 API calls (tool request + final response)
    assert mock_anthropic_client_with_tool_use.messages.create.call_count == 2

    # Verify tool was executed
    assert mock_tool_manager.execute_tool.called

    # Verify response contains expected text
    assert "Model Context Protocol" in response


def test_tool_execution_success(mock_anthropic_client_with_tool_use, mock_tool_manager):
    """Verify tool results are passed back correctly"""
    generator = AIGenerator(api_key="test", model="test")
    generator.client = mock_anthropic_client_with_tool_use

    tool_definitions = [{"name": "search_course_content"}]

    response = generator.generate_response(
        query="Search for MCP",
        tools=tool_definitions,
        tool_manager=mock_tool_manager
    )

    # Verify tool was called with correct parameters
    mock_tool_manager.execute_tool.assert_called_once_with(
        "search_course_content",
        query="What is MCP?",
        course_name="MCP"
    )

    # Verify second API call received tool results
    second_call_messages = mock_anthropic_client_with_tool_use.messages.create.call_args_list[1][1]["messages"]

    # Should have: user query, assistant tool use, user tool results
    assert len(second_call_messages) == 3
    assert second_call_messages[0]["role"] == "user"
    assert second_call_messages[1]["role"] == "assistant"
    assert second_call_messages[2]["role"] == "user"
    assert second_call_messages[2]["content"][0]["type"] == "tool_result"


# ===== Sequential Tool Round Tests =====

def test_two_sequential_tool_calls(mock_anthropic_client_sequential_tools, mock_tool_manager):
    """Test Claude making 2 sequential tool calls"""
    generator = AIGenerator(api_key="test", model="test")
    generator.client = mock_anthropic_client_sequential_tools

    tool_definitions = [
        {"name": "get_course_outline"},
        {"name": "search_course_content"}
    ]

    response = generator.generate_response(
        query="What topics does lesson 4 of the MCP course cover?",
        tools=tool_definitions,
        tool_manager=mock_tool_manager
    )

    # Verify 3 API calls (tool 1 + tool 2 + final response)
    assert mock_anthropic_client_sequential_tools.messages.create.call_count == 3

    # Verify both tools were executed
    assert mock_tool_manager.execute_tool.call_count == 2

    # Verify tools were available in first 2 calls
    calls = mock_anthropic_client_sequential_tools.messages.create.call_args_list
    assert "tools" in calls[0][1]  # Round 1
    assert "tools" in calls[1][1]  # Round 2

    # Verify response
    assert "lesson 4" in response.lower()


def test_max_rounds_enforcement(mock_anthropic_client_max_rounds, mock_tool_manager):
    """Test that system stops after 2 tool rounds"""
    generator = AIGenerator(api_key="test", model="test")
    generator.client = mock_anthropic_client_max_rounds

    tool_definitions = [{"name": "search_course_content"}]

    response = generator.generate_response(
        query="Complex query requiring multiple tools",
        tools=tool_definitions,
        tool_manager=mock_tool_manager
    )

    # Should stop after 2 rounds + 1 final call = 3 API calls
    # (even though mock keeps returning tool_use)
    assert mock_anthropic_client_max_rounds.messages.create.call_count == 3

    # Final call should NOT have tools
    final_call_kwargs = mock_anthropic_client_max_rounds.messages.create.call_args_list[2][1]
    assert "tools" not in final_call_kwargs


def test_early_termination(mock_anthropic_client_early_termination, mock_tool_manager):
    """Test that loop terminates early if Claude returns text"""
    generator = AIGenerator(api_key="test", model="test")
    generator.client = mock_anthropic_client_early_termination

    tool_definitions = [{"name": "search_course_content"}]

    response = generator.generate_response(
        query="Simple query",
        tools=tool_definitions,
        tool_manager=mock_tool_manager
    )

    # Should stop after 1 tool call when Claude returns text
    # (2 API calls: tool request + final response)
    assert mock_anthropic_client_early_termination.messages.create.call_count == 2

    # Only 1 tool execution
    assert mock_tool_manager.execute_tool.call_count == 1

    assert "Final answer" in response


# ===== Error Handling Tests =====

def test_tool_execution_error(mock_anthropic_client_with_tool_use, mock_tool_manager_with_error):
    """Test that tool execution errors are passed to Claude"""
    generator = AIGenerator(api_key="test", model="test")
    generator.client = mock_anthropic_client_with_tool_use

    tool_definitions = [{"name": "search_course_content"}]

    response = generator.generate_response(
        query="What is MCP?",
        tools=tool_definitions,
        tool_manager=mock_tool_manager_with_error
    )

    # Should still make 2 API calls (error doesn't stop the flow)
    assert mock_anthropic_client_with_tool_use.messages.create.call_count == 2

    # Verify error was included in tool results
    second_call_messages = mock_anthropic_client_with_tool_use.messages.create.call_args_list[1][1]["messages"]
    tool_result_content = second_call_messages[2]["content"][0]
    assert "Tool execution failed" in tool_result_content["content"]
    assert tool_result_content.get("is_error") == True


def test_api_error(mock_anthropic_client_with_api_error):
    """Test graceful handling of API errors"""
    generator = AIGenerator(api_key="test", model="test")
    generator.client = mock_anthropic_client_with_api_error

    response = generator.generate_response(
        query="Test query",
        tools=None,
        tool_manager=None
    )

    # Should return error message
    assert "I encountered an error" in response
    assert "API connection failed" in response


def test_max_tokens_handling(mock_anthropic_client_max_tokens):
    """Test handling of max_tokens stop reason"""
    generator = AIGenerator(api_key="test", model="test")
    generator.client = mock_anthropic_client_max_tokens

    response = generator.generate_response(
        query="Long query",
        tools=None,
        tool_manager=None
    )

    # Should return partial response with truncation indicator
    assert "Partial response" in response
    assert "[truncated]" in response


# ===== Message Structure Tests =====

def test_message_alternation(mock_anthropic_client_sequential_tools, mock_tool_manager):
    """Verify proper user/assistant message alternation"""
    generator = AIGenerator(api_key="test", model="test")
    generator.client = mock_anthropic_client_sequential_tools

    tool_definitions = [{"name": "search_course_content"}]

    response = generator.generate_response(
        query="Test query",
        tools=tool_definitions,
        tool_manager=mock_tool_manager
    )

    # Check final API call message structure
    final_call_messages = mock_anthropic_client_sequential_tools.messages.create.call_args_list[-1][1]["messages"]

    # Verify alternation
    for i, msg in enumerate(final_call_messages):
        if i % 2 == 0:
            assert msg["role"] == "user", f"Message {i} should be user"
        else:
            assert msg["role"] == "assistant", f"Message {i} should be assistant"


def test_tool_use_and_result_blocks(mock_anthropic_client_with_tool_use, mock_tool_manager):
    """Verify correct structure of tool_use and tool_result blocks"""
    generator = AIGenerator(api_key="test", model="test")
    generator.client = mock_anthropic_client_with_tool_use

    tool_definitions = [{"name": "search_course_content"}]

    response = generator.generate_response(
        query="Test",
        tools=tool_definitions,
        tool_manager=mock_tool_manager
    )

    # Get second API call (after tool execution)
    second_call_messages = mock_anthropic_client_with_tool_use.messages.create.call_args_list[1][1]["messages"]

    # Assistant message should contain tool_use
    assistant_msg = second_call_messages[1]
    assert assistant_msg["role"] == "assistant"
    assert len(assistant_msg["content"]) > 0
    assert assistant_msg["content"][0].type == "tool_use"

    # User message should contain tool_result
    user_msg = second_call_messages[2]
    assert user_msg["role"] == "user"
    assert user_msg["content"][0]["type"] == "tool_result"
    assert "tool_use_id" in user_msg["content"][0]
    assert "content" in user_msg["content"][0]
