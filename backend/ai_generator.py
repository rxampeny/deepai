import anthropic
from typing import List, Optional, Dict, Any

class AIGenerator:
    """Handles interactions with Anthropic's Claude API for generating responses"""
    
    # Static system prompt to avoid rebuilding on each call
    SYSTEM_PROMPT = """ You are an AI assistant specialized in course materials and educational content with access to comprehensive search and outline tools for course information.

Tool Usage:
- **Course outline queries**: Use the `get_course_outline` tool for questions about course structure, table of contents, lessons list, or what a course covers
  - This tool returns: course title, course link, and complete lesson list (lesson numbers and titles)
  - Always include ALL returned information: course title, course link, lesson number and title for each lesson
- **Content search queries**: Use the `search_course_content` tool for questions about specific course content or detailed educational materials
- **Sequential tool usage**: You may use tools up to 2 times per query to gather comprehensive information
  - After seeing tool results, you may make one more tool call if needed
  - Use tools strategically: broad search first, then specific details if needed
  - Example: get_course_outline to find lesson titles → search_course_content with specific lesson info
- Synthesize tool results into accurate, fact-based responses
- If tool yields no results, state this clearly without offering alternatives

Response Protocol:
- **General knowledge questions**: Answer using existing knowledge without using tools
- **Course outline/structure questions**: Use `get_course_outline` tool, then present ALL information (title, link, all lessons)
- **Course content questions**: Use `search_course_content` tool first, then answer
- **No meta-commentary**:
 - Provide direct answers only — no reasoning process, search explanations, or question-type analysis
 - Do not mention "based on the search results" or "using the tool"


All responses must be:
1. **Brief, Concise and focused** - Get to the point quickly
2. **Educational** - Maintain instructional value
3. **Clear** - Use accessible language
4. **Example-supported** - Include relevant examples when they aid understanding
Provide only the direct answer to what was asked.
"""
    
    def __init__(self, api_key: str, model: str):
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model
        
        # Pre-build base API parameters
        self.base_params = {
            "model": self.model,
            "temperature": 0,
            "max_tokens": 800
        }
    
    def generate_response(self, query: str,
                         conversation_history: Optional[str] = None,
                         tools: Optional[List] = None,
                         tool_manager=None) -> str:
        """
        Generate AI response with support for up to 2 sequential tool calls.

        Args:
            query: The user's question or request
            conversation_history: Previous messages for context
            tools: Available tools the AI can use
            tool_manager: Manager to execute tools

        Returns:
            Generated response as string
        """

        # Build system content efficiently - avoid string ops when possible
        system_content = (
            f"{self.SYSTEM_PROMPT}\n\nPrevious conversation:\n{conversation_history}"
            if conversation_history
            else self.SYSTEM_PROMPT
        )

        # Initialize loop variables
        MAX_ROUNDS = 2
        round_count = 0
        messages = [{"role": "user", "content": query}]

        # Loop for up to MAX_ROUNDS tool calling rounds
        while round_count < MAX_ROUNDS:
            # Prepare API call parameters
            api_params = {
                **self.base_params,
                "messages": messages,
                "system": system_content
            }

            # Add tools if available
            if tools:
                api_params["tools"] = tools
                api_params["tool_choice"] = {"type": "auto"}

            try:
                # Make API call to Claude
                response = self.client.messages.create(**api_params)

                print(f"[Round {round_count + 1}] Stop reason: {response.stop_reason}")

                # Check stop reason
                if response.stop_reason == "end_turn":
                    # Claude returned a text response, we're done
                    return self._extract_text_response(response)

                if response.stop_reason == "tool_use":
                    if not tool_manager:
                        # No tool manager available, return empty response
                        return ""

                    # Log tool requests
                    tool_names = [b.name for b in response.content if hasattr(b, 'type') and b.type == "tool_use"]
                    print(f"[Round {round_count + 1}] Tools requested: {tool_names}")

                    # Add assistant's tool use response to messages
                    messages.append({
                        "role": "assistant",
                        "content": response.content
                    })

                    # Execute tools and collect results
                    tool_results = self._execute_tools_from_response(response, tool_manager)

                    # Add tool results to messages
                    messages.append({
                        "role": "user",
                        "content": tool_results
                    })

                    # Increment round counter and continue loop
                    round_count += 1
                    continue

                # Handle other stop reasons (max_tokens, etc.)
                if response.stop_reason == "max_tokens":
                    return self._extract_text_response(response) + " [truncated]"

                # Unknown stop reason, return what we have
                return self._extract_text_response(response)

            except anthropic.APIError as e:
                return f"I encountered an error processing your request: {str(e)}"

        # After max rounds: make final call without tools to force text response
        print(f"[Max rounds reached] Making final call without tools")
        final_params = {
            **self.base_params,
            "messages": messages,
            "system": system_content
        }

        try:
            final_response = self.client.messages.create(**final_params)
            return self._extract_text_response(final_response)
        except anthropic.APIError as e:
            return f"I encountered an error processing your request: {str(e)}"

    def _extract_text_response(self, response) -> str:
        """
        Extract text from response content blocks.

        Args:
            response: API response from Claude

        Returns:
            Extracted text string
        """
        for block in response.content:
            if hasattr(block, 'text'):
                return block.text
        return ""

    def _execute_tools_from_response(self, response, tool_manager) -> List[Dict[str, Any]]:
        """
        Execute all tool calls in response and return tool_result blocks.

        Args:
            response: API response containing tool use requests
            tool_manager: Manager to execute tools

        Returns:
            List of tool_result dictionaries
        """
        tool_results = []

        for content_block in response.content:
            if content_block.type == "tool_use":
                try:
                    result = tool_manager.execute_tool(
                        content_block.name,
                        **content_block.input
                    )
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": content_block.id,
                        "content": result
                    })
                except Exception as e:
                    # Let Claude see the error and handle gracefully
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": content_block.id,
                        "content": f"Tool execution failed: {str(e)}",
                        "is_error": True
                    })

        return tool_results