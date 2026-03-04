"""Shared provider contracts and normalized result types."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass
class LLMResult:
    """Normalized LLM output returned by provider adapters."""

    content: str
    usage: dict[str, object]


class LLMAdapter(Protocol):
    """Adapter contract for interchangeable LLM providers."""

    def generate(self, prompt: str, tool_outputs: dict[str, object]) -> LLMResult:
        """Return normalized content and usage data."""
