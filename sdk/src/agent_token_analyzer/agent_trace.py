"""Minimal tracing helpers for token-aware LLM calls."""

from __future__ import annotations

import json
import traceback
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import wraps
from time import perf_counter
from typing import Any, Callable, Dict, Generator, List, Mapping, Optional, TypeVar, cast
from uuid import uuid4

from .schema import SpanData, TraceData


F = TypeVar("F", bound=Callable[..., Any])
_MISSING = object()


class Span:
    """A single trace span for one logical operation."""

    def __init__(
        self,
        span_type: str,
        parent_id: Optional[str] = None,
        span_id: Optional[str] = None,
        input_data: Any = None,
    ) -> None:
        self.id = span_id or str(uuid4())
        self.parent_id = parent_id
        self.type = span_type
        self.started_at = _utc_now()
        self.ended_at: Optional[str] = None
        self.duration_ms: Optional[float] = None
        self._started_perf = perf_counter()
        self.status = "running"
        self.error_data = None
        self.input_data = input_data
        self.output_data = None
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.cost_usd = 0.0
        self.breakdown: Dict[str, Any] = {}

    def set_input(self, input_data: Any) -> None:
        """Attach input details to the span."""
        self.input_data = input_data

    def set_output(self, output_data: Any) -> None:
        """Attach output details to the span."""
        self.output_data = output_data

    def set_io(self, input_data: Any = _MISSING, output_data: Any = _MISSING) -> None:
        """Attach input and output details to the span."""
        if input_data is not _MISSING:
            self.input_data = input_data
        if output_data is not _MISSING:
            self.output_data = output_data

    def apply_usage(
        self,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        cost_usd: float = 0.0,
        breakdown: Optional[Mapping[str, Any]] = None,
        input_data: Any = _MISSING,
        output_data: Any = _MISSING,
        status: str = "ok",
        error_data: Any = _MISSING,
    ) -> None:
        """Apply usage data to the span."""
        self.set_io(input_data=input_data, output_data=output_data)
        self.ended_at = _utc_now()
        self.duration_ms = round((perf_counter() - self._started_perf) * 1000.0, 3)
        self.status = status
        if error_data is not _MISSING:
            self.error_data = error_data
        self.prompt_tokens = int(prompt_tokens)
        self.completion_tokens = int(completion_tokens)
        self.cost_usd = float(cost_usd)
        self.breakdown = dict(breakdown or {})

    def to_dict(self) -> SpanData:
        """Return a JSON-serializable representation."""
        return cast(
            SpanData,
            {
                "id": self.id,
                "parent_id": self.parent_id,
                "type": self.type,
                "started_at": self.started_at,
                "ended_at": self.ended_at,
                "duration_ms": self.duration_ms,
                "status": self.status,
                "error_data": self.error_data,
                "input_data": self.input_data,
                "output_data": self.output_data,
                "prompt_tokens": self.prompt_tokens,
                "completion_tokens": self.completion_tokens,
                "cost_usd": self.cost_usd,
                "breakdown": self.breakdown,
            },
        )


class TraceRecorder:
    """Collects spans in call order and manages nesting."""

    def __init__(self) -> None:
        self._spans: List[Span] = []
        self._active_stack: List[Span] = []

    def current_span(self) -> Optional[Span]:
        """Return the current active span, if any."""
        if not self._active_stack:
            return None
        return self._active_stack[-1]

    def start_span(
        self,
        span_type: str,
        parent_id: Optional[str] = None,
        input_data: Any = None,
    ) -> Span:
        """Create and activate a span."""
        if parent_id is None:
            current = self.current_span()
            parent_id = current.id if current is not None else None
        span = Span(span_type=span_type, parent_id=parent_id, input_data=input_data)
        self._spans.append(span)
        self._active_stack.append(span)
        return span

    def finish_span(
        self,
        span: Span,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        cost_usd: float = 0.0,
        breakdown: Optional[Mapping[str, Any]] = None,
        input_data: Any = _MISSING,
        output_data: Any = _MISSING,
        status: str = "ok",
        error_data: Any = _MISSING,
    ) -> Span:
        """Finalize usage on an active span."""
        span.apply_usage(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=cost_usd,
            breakdown=breakdown,
            input_data=input_data,
            output_data=output_data,
            status=status,
            error_data=error_data,
        )
        if self._active_stack and self._active_stack[-1].id == span.id:
            self._active_stack.pop()
        elif span in self._active_stack:
            self._active_stack.remove(span)
        return span

    @contextmanager
    def span(
        self,
        span_type: str,
        parent_id: Optional[str] = None,
        input_data: Any = None,
    ) -> Generator[Span, None, None]:
        """Context manager for manual span control."""
        span = self.start_span(
            span_type=span_type,
            parent_id=parent_id,
            input_data=input_data,
        )
        try:
            yield span
        finally:
            if span in self._active_stack:
                self.finish_span(span)

    def spans(self) -> List[Span]:
        """Return collected span objects."""
        return list(self._spans)

    def as_list(self) -> TraceData:
        """Return spans as a JSON-ready list."""
        return [span.to_dict() for span in self._spans]

    def clear(self) -> None:
        """Drop collected spans and active state."""
        self._spans.clear()
        self._active_stack.clear()


DEFAULT_RECORDER = TraceRecorder()


def trace_span(
    func: Optional[F] = None,
    *,
    recorder: Optional[TraceRecorder] = None,
    span_type: str = "llm",
) -> Callable[[F], F] | F:
    """Decorator that records token usage for an LLM call."""

    active_recorder = recorder or DEFAULT_RECORDER

    def decorator(inner: F) -> F:
        @wraps(inner)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            span = active_recorder.start_span(
                span_type=span_type,
                input_data=_extract_input(args, kwargs),
            )
            try:
                result = inner(*args, **kwargs)
            except Exception as exc:
                active_recorder.finish_span(
                    span,
                    status="error",
                    error_data=_extract_error(exc),
                )
                raise

            usage = _extract_usage(result)
            active_recorder.finish_span(
                span,
                prompt_tokens=usage["prompt_tokens"],
                completion_tokens=usage["completion_tokens"],
                cost_usd=usage["cost_usd"],
                breakdown=usage["breakdown"],
                output_data=_extract_output(result),
                status="ok",
            )
            return result

        return cast(F, wrapper)

    if func is None:
        return decorator
    return decorator(func)


def write_json(path: str, recorder: Optional[TraceRecorder] = None) -> None:
    """Write collected spans as a JSON array."""
    active_recorder = recorder or DEFAULT_RECORDER
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(active_recorder.as_list(), handle, indent=2, sort_keys=True)


def _extract_usage(result: Any) -> Dict[str, Any]:
    usage = _coerce_mapping(getattr(result, "usage", result))
    prompt_tokens = _read_int(usage, ("prompt_tokens", "input_tokens"))
    completion_tokens = _read_int(usage, ("completion_tokens", "output_tokens"))
    cost_usd = _read_float(usage, ("cost_usd",))
    breakdown = _extract_breakdown(usage)
    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "cost_usd": cost_usd,
        "breakdown": breakdown,
    }


def _extract_input(args: tuple[Any, ...], kwargs: Mapping[str, Any]) -> Dict[str, Any]:
    return {
        "args": _make_json_safe(list(args)),
        "kwargs": _make_json_safe(dict(kwargs)),
    }


def _extract_output(result: Any) -> Any:
    if hasattr(result, "output"):
        return _make_json_safe(getattr(result, "output"))
    if hasattr(result, "content"):
        return _make_json_safe(getattr(result, "content"))
    if isinstance(result, Mapping) and "output" in result:
        return _make_json_safe(result["output"])
    return _make_json_safe(result)


def _extract_error(exc: BaseException) -> Dict[str, Any]:
    return {
        "type": exc.__class__.__name__,
        "message": str(exc),
        "traceback": "".join(
            traceback.format_exception(type(exc), exc, exc.__traceback__)
        ),
    }


def _extract_breakdown(usage: Mapping[str, Any]) -> Dict[str, Any]:
    raw_breakdown = usage.get("breakdown")
    if isinstance(raw_breakdown, Mapping):
        return dict(raw_breakdown)

    breakdown: Dict[str, Any] = {}
    for key in ("system", "history", "tool_observation", "user", "tools"):
        value = usage.get(key)
        if isinstance(value, Mapping):
            breakdown[key] = dict(value)
        elif value is not None:
            breakdown[key] = value
    return breakdown


def _coerce_mapping(value: Any) -> Mapping[str, Any]:
    if isinstance(value, Mapping):
        return value

    mapping: Dict[str, Any] = {}
    for key in dir(value):
        if key.startswith("_"):
            continue
        item = getattr(value, key)
        if callable(item):
            continue
        mapping[key] = item
    return mapping


def _make_json_safe(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, list):
        return [_make_json_safe(item) for item in value]
    if isinstance(value, tuple):
        return [_make_json_safe(item) for item in value]
    if isinstance(value, Mapping):
        return {str(key): _make_json_safe(item) for key, item in value.items()}
    if hasattr(value, "__dict__"):
        return _make_json_safe(vars(value))
    return repr(value)


def _read_int(source: Mapping[str, Any], names: tuple[str, ...]) -> int:
    for name in names:
        value = source.get(name)
        if value is not None:
            return int(value)
    return 0


def _read_float(source: Mapping[str, Any], names: tuple[str, ...]) -> float:
    for name in names:
        value = source.get(name)
        if value is not None:
            return float(value)
    return 0.0


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()
