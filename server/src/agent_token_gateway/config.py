"""Configuration loading for the proxy gateway."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ProxyConfig:
    """Runtime configuration for the proxy server."""

    listen_host: str
    listen_port: int
    upstream_base_url: str
    trace_output_dir: Path
    timeout_seconds: float = 60.0


def load_config(config_path: str) -> ProxyConfig:
    """Load a JSON config file from disk."""
    path = Path(config_path).expanduser().resolve()
    payload = json.loads(path.read_text(encoding="utf-8"))

    trace_output_dir = Path(payload.get("trace_output_dir", "./traces"))
    if not trace_output_dir.is_absolute():
        trace_output_dir = (path.parent / trace_output_dir).resolve()

    upstream_base_url = str(payload["upstream_base_url"]).rstrip("/")
    return ProxyConfig(
        listen_host=str(payload.get("listen_host", "127.0.0.1")),
        listen_port=int(payload.get("listen_port", 8080)),
        upstream_base_url=upstream_base_url,
        trace_output_dir=trace_output_dir,
        timeout_seconds=float(payload.get("timeout_seconds", 60.0)),
    )
