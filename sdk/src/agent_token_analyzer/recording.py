"""Convenience helpers around the default trace recorder."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Generator, Mapping, Optional

from .agent_trace import DEFAULT_RECORDER, Span, TraceRecorder


def get_recorder() -> TraceRecorder:
    """Return the process-wide default recorder."""
    return DEFAULT_RECORDER


def current_span() -> Optional[Span]:
    """Return the active span from the default recorder."""
    return DEFAULT_RECORDER.current_span()


def start_span(
    span_type: str,
    parent_id: Optional[str] = None,
    input_data: object = None,
) -> Span:
    """Start a span on the default recorder."""
    return DEFAULT_RECORDER.start_span(
        span_type=span_type,
        parent_id=parent_id,
        input_data=input_data,
    )


def finish_span(
    span: Span,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    cost_usd: float = 0.0,
    breakdown: Optional[Mapping[str, object]] = None,
    input_data: object = None,
    output_data: object = None,
    status: str = "ok",
    error_data: object = None,
) -> Span:
    """Finish a span on the default recorder."""
    return DEFAULT_RECORDER.finish_span(
        span,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        cost_usd=cost_usd,
        breakdown=breakdown,
        input_data=input_data,
        output_data=output_data,
        status=status,
        error_data=error_data,
    )


@contextmanager
def record_span(
    span_type: str,
    parent_id: Optional[str] = None,
    input_data: object = None,
) -> Generator[Span, None, None]:
    """Context manager that records a span on the default recorder."""
    with DEFAULT_RECORDER.span(
        span_type=span_type,
        parent_id=parent_id,
        input_data=input_data,
    ) as span:
        yield span


def list_spans() -> list[Span]:
    """Return collected spans from the default recorder."""
    return DEFAULT_RECORDER.spans()


def clear_spans() -> None:
    """Remove all spans from the default recorder."""
    DEFAULT_RECORDER.clear()
