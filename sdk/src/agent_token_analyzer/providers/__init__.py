"""Provider adapters for external LLM SDKs."""

from .base import LLMAdapter, LLMResult
from .openai_adapter import OpenAIAdapter

__all__ = [
    "LLMAdapter",
    "LLMResult",
    "OpenAIAdapter",
]
