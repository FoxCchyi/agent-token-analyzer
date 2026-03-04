"""Schema types for trace export payloads."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, TypedDict


class TokenBreakdown(TypedDict, total=False):
    """Optional token breakdown buckets."""

    system: Any
    history: Any
    tool_observation: Any
    user: Any
    tools: Any


class SpanData(TypedDict):
    """Serialized trace span shape."""

    id: str
    parent_id: Optional[str]
    type: str
    started_at: str
    ended_at: Optional[str]
    duration_ms: Optional[float]
    status: str
    error_data: Any
    input_data: Any
    output_data: Any
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float
    breakdown: Dict[str, Any]


TraceData = List[SpanData]
