"""Minimal demo that records an agent run with three tool calls."""

from __future__ import annotations

import os
import traceback
from pathlib import Path

from agent_token_analyzer import (
    LLMAdapter,
    LLMResult,
    OpenAIAdapter,
    clear_spans,
    finish_span,
    start_span,
    trace_span,
    write_json,
)


TRACE_OUTPUT = Path(__file__).resolve().parents[2] / "trace_output.json"


class FallbackAdapter:
    """Local fallback used when no real provider is configured."""

    def generate(self, prompt: str, tool_outputs: dict[str, object]) -> LLMResult:
        content = (
            "Planned next step: summarize the trace SDK and estimate cost using the "
            f"tool outputs for prompt: {prompt}"
        )
        return LLMResult(
            content=content,
            usage={
                "prompt_tokens": 220,
                "completion_tokens": 64,
                "cost_usd": 0.0016,
                "breakdown": {
                    "system": {"tokens": 40},
                    "history": {"tokens": 30},
                    "tool_observation": {"tokens": 90},
                    "user": {"tokens": 60},
                },
                "tool_outputs": tool_outputs,
            },
        )


def _run_tool(name: str, input_data: dict[str, object], output_data: object) -> object:
    span = start_span(
        "tool",
        input_data={
            "tool_name": name,
            "arguments": input_data,
        },
    )
    finish_span(
        span,
        input_data=span.input_data,
        output_data=output_data,
        status="ok",
    )
    return output_data


def tool_search_docs(query: str) -> list[str]:
    """Pretend to search docs."""
    return _run_tool(
        "search_docs",
        {"query": query},
        [
            "agent_trace.py records spans",
            "recording.py exposes helper functions",
        ],
    )


def tool_read_file(path: str) -> str:
    """Pretend to read a file."""
    return _run_tool(
        "read_file",
        {"path": path},
        "Span.to_dict returns the serialized payload.",
    )


def tool_calculate_cost(prompt_tokens: int, completion_tokens: int) -> float:
    """Pretend to estimate token cost."""
    total_tokens = prompt_tokens + completion_tokens
    return _run_tool(
        "calculate_cost",
        {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
        },
        round(total_tokens * 0.000002, 6),
    )


@trace_span(span_type="llm")
def call_llm(prompt: str, tool_outputs: dict[str, object]) -> LLMResult:
    """Call a real LLM SDK when configured, otherwise use a local fallback."""
    try:
        return _select_adapter().generate(prompt=prompt, tool_outputs=tool_outputs)
    except Exception:
        return FallbackAdapter().generate(prompt=prompt, tool_outputs=tool_outputs)


def _select_adapter() -> LLMAdapter:
    """Choose the active LLM provider for the demo."""
    provider = os.getenv("LLM_PROVIDER", "openai").strip().lower()
    if provider == "openai":
        return OpenAIAdapter.from_env()
    raise RuntimeError(f"Unsupported LLM_PROVIDER: {provider}")


def run_agent() -> str:
    """Run one toy agent pass with three tool calls and one LLM call."""
    clear_spans()

    root_span = start_span(
        "agent_run",
        input_data={
            "goal": "Explain the SDK and compute a rough token cost.",
        },
    )

    try:
        docs = tool_search_docs("trace recorder helpers")
        snippet = tool_read_file("agent_token_analyzer/agent_trace.py")
        estimated_cost = tool_calculate_cost(prompt_tokens=220, completion_tokens=64)

        result = call_llm(
            prompt="Summarize the tracing SDK using the collected tool results.",
            tool_outputs={
                "search_docs": docs,
                "read_file": snippet,
                "calculate_cost": estimated_cost,
            },
        )

        finish_span(
            root_span,
            input_data=root_span.input_data,
            output_data={"final_answer": result.content},
            status="ok",
        )
        return result.content
    except Exception as exc:
        finish_span(
            root_span,
            input_data=root_span.input_data,
            status="error",
            error_data={
                "type": exc.__class__.__name__,
                "message": str(exc),
                "traceback": "".join(
                    traceback.format_exception(type(exc), exc, exc.__traceback__)
                ),
            },
        )
        raise


def main() -> None:
    """Run the demo and export the trace file."""
    answer = run_agent()
    write_json(str(TRACE_OUTPUT))
    print(answer)


if __name__ == "__main__":
    main()
