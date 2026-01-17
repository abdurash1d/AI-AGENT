"""GLM-4.6 client for AI browser agent."""
import json
import aiohttp
from typing import Dict, List, Optional, Any

from loguru import logger
from .client import LLMClient


class GLMClient(LLMClient):
    """GLM-4.6 client using z.ai API."""

    def __init__(self, api_key: str, model: str = "glm-4-6b"):
        self.api_key = api_key
        self.model = model
        self.base_url = "https://api.z.ai/v1"  # GLM API endpoint

    async def generate_response(self, prompt: str, tools: Optional[List[Dict]] = None) -> Dict[str, Any]:
        """Generate a response using GLM-4.6 API."""
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            messages = [
                {"role": "system", "content": "You are an autonomous browser agent that controls a web browser to complete complex, multi-step tasks. You work fully autonomously until the task is completed or additional information is required from the user. You discover website elements dynamically without hardcoded selectors."},
                {"role": "user", "content": prompt}
            ]

            payload = {
                "model": self.model,
                "messages": messages,
                "max_tokens": 1000,
                "temperature": 0.7
            }

            # Add tools if provided
            if tools:
                payload["tools"] = tools
                payload["tool_choice"] = "auto"

            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload
                ) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        logger.error(f"GLM API error: {response.status} - {error_text}")
                        return self._fallback_response()

                    result = await response.json()
                    return self._parse_response(result)

        except Exception as e:
            logger.error(f"GLM client error: {str(e)}")
            return self._fallback_response()

    def _parse_response(self, response_data: Dict[str, Any]) -> Dict[str, Any]:
        """Parse GLM API response."""
        try:
            if "choices" not in response_data or not response_data["choices"]:
                return self._fallback_response()

            message = response_data["choices"][0]["message"]

            # Check for tool calls
            if "tool_calls" in message and message["tool_calls"]:
                tool_call = message["tool_calls"][0]
                return {
                    "action": tool_call["function"]["name"],
                    "params": json.loads(tool_call["function"]["arguments"]),
                    "thought": message.get("content", "")
                }

            # Parse action from text content
            content = message.get("content", "")
            return self._parse_action_from_text(content)

        except Exception as e:
            logger.error(f"Error parsing GLM response: {str(e)}")
            return self._fallback_response()

    def _parse_action_from_text(self, text: str) -> Dict[str, Any]:
        """Parse action from natural language text."""
        # Try to extract JSON from the response
        try:
            # Look for JSON-like content
            start_idx = text.find('{')
            end_idx = text.rfind('}') + 1
            if start_idx != -1 and end_idx > start_idx:
                json_str = text[start_idx:end_idx]
                parsed = json.loads(json_str)
                if "action" in parsed:
                    return parsed
        except:
            pass

        # Fallback: ask for clarification
        return {
            "action": "request_user_input",
            "params": {"prompt": f"I need clarification. What should I do? LLM response: {text[:200]}"},
            "thought": "Requesting clarification on next action"
        }

    def _fallback_response(self) -> Dict[str, Any]:
        """Return a safe fallback response."""
        return {
            "action": "get_page_content",
            "params": {},
            "thought": "Analyzing current page content to determine next action."
        }
