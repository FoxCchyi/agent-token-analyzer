"""OpenAI provider adapter."""

from __future__ import annotations

import os
from typing import Any

from .base import LLMResult


class OpenAIAdapter:
    """OpenAI Responses API adapter."""

    def __init__(self, api_key: str, model: str) -> None:
        self._api_key = api_key
        self._model = model

    @classmethod
    def from_env(cls) -> "OpenAIAdapter":
        """Build an adapter from environment variables."""
        api_key = os.getenv("OPENAI_API_KEY")
        model = os.getenv("OPENAI_MODEL")
        if not api_key or not model:
            raise RuntimeError("OPENAI_API_KEY and OPENAI_MODEL are required")
        return cls(api_key=api_key, model=model)

    def generate(self, prompt: str, tool_outputs: dict[str, object]) -> LLMResult:
        """Call the OpenAI SDK and normalize the response."""
        from openai import OpenAI

        client = OpenAI(api_key=self._api_key)
        response = client.responses.create(
            model=self._model,
            input=[
                {
                    "role": "system",
                    "content": [
                        {
                            "type": "input_text",
                            "text": "You are a helpful agent that explains SDK traces.",
                        }
                    ],
                },
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": (
                                f"{prompt}\n\n"
                                f"Tool outputs:\n{_format_tool_outputs(tool_outputs)}"
                            ),
                        }
                    ],
                },
            ],
        )
        return LLMResult(
            content=_response_text(response),
            usage=_response_usage(response, tool_outputs=tool_outputs),
        )


def _response_text(response: Any) -> str:
    """Extract plain text from a Responses API result."""
    output_text = getattr(response, "output_text", None)
    if isinstance(output_text, str) and output_text:
        return output_text

    output = getattr(response, "output", None)
    if isinstance(output, list):
        parts: list[str] = []
        for item in output:
            content = getattr(item, "content", None)
            if not isinstance(content, list):
                continue
            for block in content:
                text_value = getattr(block, "text", None)
                if isinstance(text_value, str):
                    parts.append(text_value)
            if parts:
                return "\n".join(parts)
    return ""


def _response_usage(response: Any, tool_outputs: dict[str, object]) -> dict[str, object]:
    """Normalize SDK usage fields into the demo trace schema."""
    usage = getattr(response, "usage", None)
    input_tokens = _usage_value(usage, "input_tokens")
    output_tokens = _usage_value(usage, "output_tokens")
    return {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cost_usd": 0.0,
        "breakdown": {
            "system": {"tokens": 0},
            "history": {"tokens": 0},
            "tool_observation": {"tokens": 0},
            "user": {"tokens": input_tokens},
        },
        "tool_outputs": tool_outputs,
    }


def _usage_value(usage: Any, field_name: str) -> int:
    """Read an integer usage field if present."""
    if usage is None:
        return 0
    value = getattr(usage, field_name, 0)
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _format_tool_outputs(tool_outputs: dict[str, object]) -> str:
    """Render tool outputs into a compact text block for the model."""
    lines: list[str] = []
    for name, value in tool_outputs.items():
        lines.append(f"{name}: {value}")
    return "\n".join(lines)
