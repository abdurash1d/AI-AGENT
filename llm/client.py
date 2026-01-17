"""Unified LLM client interface."""
import json
from typing import Dict, List, Optional, Any
from abc import ABC, abstractmethod

from loguru import logger


class LLMClient(ABC):
    """Abstract base class for LLM clients."""

    @abstractmethod
    async def generate_response(self, prompt: str, tools: Optional[List[Dict]] = None) -> Dict[str, Any]:
        """Generate a response from the LLM."""
        pass


def get_llm_client(client_type: str = "glm", **kwargs) -> LLMClient:
    """Get an LLM client instance."""
    if client_type == "glm":
        api_key = kwargs.get("api_key")
        if not api_key:
            raise ValueError("GLM API key is required")
        return GLMClient(api_key=api_key)
    else:
        raise ValueError(f"Unknown LLM client type: {client_type}")
