"""
Tool System for browser automation.
Provides function calling interface for the agent to interact with browser.
"""

import re
import asyncio
from typing import Dict, Any, Optional, Callable
from dataclasses import dataclass

from loguru import logger
try:
    # Try relative imports first (for package installation)
    from .browser_manager import BrowserManager
except ImportError:
    # Fallback to absolute imports (for direct execution)
    from browser_manager import BrowserManager


@dataclass
class Tool:
    """Represents a tool that the agent can call."""
    name: str
    description: str
    function: Callable
    parameters: Dict[str, str]  # param_name -> description


class ToolSystem:
    """
    Manages available tools for browser automation.
    Provides function calling interface compatible with LLM tool calling.
    """

    def __init__(self, browser_manager: BrowserManager):
        self.browser_manager = browser_manager
        self.tools = {}
        self._register_tools()

    def _register_tools(self) -> None:
        """Register all available tools."""

        # Navigation tool
        self.tools["navigate"] = Tool(
            name="navigate",
            description="Navigate to a specific URL",
            function=self._navigate,
            parameters={
                "url": "The URL to navigate to (must include http:// or https://)"
            }
        )

        # Click element tool
        self.tools["click_element"] = Tool(
            name="click_element",
            description="Click on an element described by its text, label, or position",
            function=self._click_element,
            parameters={
                "description": "Natural language description of the element to click (e.g., 'Login button', 'Search field', 'Submit')"
            }
        )

        # Type text tool
        self.tools["type_text"] = Tool(
            name="type_text",
            description="Type text into an input field",
            function=self._type_text,
            parameters={
                "description": "Description of the input field (e.g., 'username field', 'search box')",
                "text": "The text to type into the field"
            }
        )

        # Scroll tool
        self.tools["scroll"] = Tool(
            name="scroll",
            description="Scroll the page up or down",
            function=self._scroll,
            parameters={
                "direction": "Direction to scroll: 'up' or 'down'"
            }
        )

        # Observe page tool
        self.tools["observe_page"] = Tool(
            name="observe_page",
            description="Get detailed information about the current page including elements and content",
            function=self._observe_page,
            parameters={}
        )

        # Wait for change tool
        self.tools["wait_for_change"] = Tool(
            name="wait_for_change",
            description="Wait for the page to change (navigation, content update, etc.)",
            function=self._wait_for_change,
            parameters={}
        )

        # Extract text tool
        self.tools["extract_text"] = Tool(
            name="extract_text",
            description="Extract specific text from the page",
            function=self._extract_text,
            parameters={
                "description": "What text to extract (e.g., 'error message', 'confirmation text')"
            }
        )

    def get_available_tools(self) -> Dict[str, Dict[str, Any]]:
        """
        Get tool definitions in OpenAI function calling format.
        """
        tool_definitions = {}

        for name, tool in self.tools.items():
            tool_definitions[name] = {
                "type": "function",
                "function": {
                    "name": name,
                    "description": tool.description,
                    "parameters": {
                        "type": "object",
                        "properties": {
                            param_name: {
                                "type": "string",
                                "description": param_desc
                            }
                            for param_name, param_desc in tool.parameters.items()
                        },
                        "required": list(tool.parameters.keys())
                    }
                }
            }

        return tool_definitions

    async def execute_action(self, action_string: str) -> Dict[str, Any]:
        """
        Execute an action string from the agent.
        Action string should be in format: tool_name(param1="value1", param2="value2")
        """
        try:
            logger.info(f"Executing action: {action_string}")

            # Parse the action string
            tool_name, params = self._parse_action_string(action_string)

            if tool_name not in self.tools:
                return {
                    "success": False,
                    "error": f"Unknown tool: {tool_name}",
                    "available_tools": list(self.tools.keys())
                }

            tool = self.tools[tool_name]

            # Validate parameters
            validation_result = self._validate_parameters(tool, params)
            if not validation_result["valid"]:
                return {
                    "success": False,
                    "error": f"Parameter validation failed: {validation_result['error']}"
                }

            # Execute the tool
            result = await tool.function(**params)

            logger.info(f"Action completed: {tool_name}")
            return result

        except Exception as e:
            logger.error(f"Action execution failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "action": action_string
            }

    def _parse_action_string(self, action_string: str) -> tuple[str, Dict[str, Any]]:
        """
        Parse action string into tool name and parameters.
        Expected format: tool_name(param1="value1", param2="value2")
        """
        # Remove any extra whitespace
        action_string = action_string.strip()

        # Find tool name
        match = re.match(r'^(\w+)\s*\(', action_string)
        if not match:
            raise ValueError(f"Invalid action format: {action_string}")

        tool_name = match.group(1)

        # Extract parameters part
        params_part = action_string[len(tool_name):].strip()
        if not params_part.startswith('(') or not params_part.endswith(')'):
            raise ValueError(f"Invalid action format: {action_string}")

        params_str = params_part[1:-1].strip()  # Remove parentheses

        # Parse parameters
        params = {}
        if params_str:
            # Simple parameter parsing - can be enhanced
            param_pairs = self._parse_parameters(params_str)
            params.update(param_pairs)

        return tool_name, params

    def _parse_parameters(self, params_str: str) -> Dict[str, str]:
        """
        Parse parameter string into dictionary.
        Handles quoted strings and simple values.
        """
        params = {}
        current = ""
        in_quotes = False
        quote_char = None
        current_param = None

        i = 0
        while i < len(params_str):
            char = params_str[i]

            if not in_quotes:
                if char in ['"', "'"]:
                    # Start of quoted string
                    in_quotes = True
                    quote_char = char
                    current = ""
                elif char == '=':
                    # Parameter name ended
                    current_param = current.strip()
                    current = ""
                elif char == ',':
                    # Parameter value ended
                    if current_param:
                        params[current_param] = current.strip()
                        current_param = None
                    current = ""
                else:
                    current += char
            else:
                if char == quote_char:
                    # End of quoted string
                    in_quotes = False
                    quote_char = None
                    if current_param:
                        params[current_param] = current
                        current_param = None
                    current = ""
                else:
                    current += char

            i += 1

        # Handle last parameter
        if current_param and current:
            params[current_param] = current.strip()

        return params

    def _validate_parameters(self, tool: Tool, params: Dict[str, Any]) -> Dict[str, Any]:
        """Validate that required parameters are present."""
        missing_params = []

        for param_name in tool.parameters.keys():
            if param_name not in params:
                missing_params.append(param_name)

        if missing_params:
            return {
                "valid": False,
                "error": f"Missing required parameters: {missing_params}"
            }

        return {"valid": True}

    # Tool implementations

    async def _navigate(self, url: str) -> Dict[str, Any]:
        """Navigate to URL."""
        return await self.browser_manager.navigate(url)

    async def _click_element(self, description: str) -> Dict[str, Any]:
        """Click element by description."""
        return await self.browser_manager.click_element(description)

    async def _type_text(self, description: str, text: str) -> Dict[str, Any]:
        """Type text into element."""
        return await self.browser_manager.type_text(description, text)

    async def _scroll(self, direction: str) -> Dict[str, Any]:
        """Scroll page."""
        return await self.browser_manager.scroll(direction)

    async def _observe_page(self) -> Dict[str, Any]:
        """Observe current page."""
        observation = await self.browser_manager.observe_page()

        # Convert observation to dict format
        return {
            "success": True,
            "url": observation.url,
            "title": observation.title,
            "element_count": len(observation.elements),
            "text_preview": observation.text_content[:200],
            "structured_content": observation.structured_content
        }

    async def _wait_for_change(self) -> Dict[str, Any]:
        """Wait for page change."""
        return await self.browser_manager.wait_for_change()

    async def _extract_text(self, description: str) -> Dict[str, Any]:
        """Extract text from page."""
        return await self.browser_manager.extract_text(description)
