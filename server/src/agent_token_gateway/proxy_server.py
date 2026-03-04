"""Minimal HTTP proxy server that records request traces."""

from __future__ import annotations

import json
import traceback
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import SplitResult, urlsplit, urlunsplit
from urllib.request import Request, urlopen

from agent_token_analyzer import TraceRecorder

from .config import ProxyConfig


HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
}


class GatewayHandler(BaseHTTPRequestHandler):
    """HTTP handler that proxies requests to an upstream service."""

    protocol_version = "HTTP/1.1"
    server_version = "AgentTokenGateway/0.1"
    gateway_config: ProxyConfig

    def do_GET(self) -> None:  # noqa: N802
        self._handle_request()

    def do_POST(self) -> None:  # noqa: N802
        self._handle_request()

    def do_PUT(self) -> None:  # noqa: N802
        self._handle_request()

    def do_PATCH(self) -> None:  # noqa: N802
        self._handle_request()

    def do_DELETE(self) -> None:  # noqa: N802
        self._handle_request()

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._handle_request()

    def do_HEAD(self) -> None:  # noqa: N802
        self._handle_request()

    def log_message(self, format: str, *args: object) -> None:
        """Keep default logging concise."""
        message = format % args
        print(f"{self.address_string()} - {message}")

    def _handle_request(self) -> None:
        config = self.gateway_config
        recorder = TraceRecorder()

        request_body = self._read_request_body()
        upstream_url = _build_upstream_url(config.upstream_base_url, self.path)
        request_headers = _request_headers(self.headers)

        root_span = recorder.start_span(
            "http_proxy",
            input_data={
                "method": self.command,
                "path": self.path,
                "client_ip": self.client_address[0],
                "headers": _redact_headers(request_headers),
                "body_bytes": len(request_body),
                "upstream_url": upstream_url,
            },
        )
        forward_span = recorder.start_span(
            "http_forward",
            parent_id=root_span.id,
            input_data={
                "method": self.command,
                "url": upstream_url,
            },
        )

        try:
            upstream_status, upstream_headers, response_body = self._forward_request(
                url=upstream_url,
                body=request_body,
                timeout_seconds=config.timeout_seconds,
            )
            usage = _extract_usage(response_body, upstream_headers)

            recorder.finish_span(
                forward_span,
                prompt_tokens=usage["prompt_tokens"],
                completion_tokens=usage["completion_tokens"],
                breakdown=usage["breakdown"],
                input_data=forward_span.input_data,
                output_data={
                    "status_code": upstream_status,
                    "response_bytes": len(response_body),
                    "headers": dict(upstream_headers),
                },
                status="ok",
            )
            recorder.finish_span(
                root_span,
                prompt_tokens=usage["prompt_tokens"],
                completion_tokens=usage["completion_tokens"],
                breakdown=usage["breakdown"],
                input_data=root_span.input_data,
                output_data={
                    "status_code": upstream_status,
                    "response_bytes": len(response_body),
                    "trace_file": "",
                },
                status="ok",
            )
            trace_path = _write_trace(config.trace_output_dir, recorder.as_list(), root_span.id)
            if isinstance(root_span.output_data, dict):
                root_span.output_data["trace_file"] = str(trace_path)
                _rewrite_trace(trace_path, recorder.as_list())
            self._send_response(upstream_status, upstream_headers, response_body, root_span.id)
        except HTTPError as exc:
            response_body = exc.read()
            response_headers = dict(exc.headers.items())
            status_code = exc.code
            usage = _extract_usage(response_body, response_headers)
            recorder.finish_span(
                forward_span,
                prompt_tokens=usage["prompt_tokens"],
                completion_tokens=usage["completion_tokens"],
                breakdown=usage["breakdown"],
                input_data=forward_span.input_data,
                output_data={
                    "status_code": status_code,
                    "response_bytes": len(response_body),
                    "headers": response_headers,
                },
                status="error",
                error_data={
                    "type": "HTTPError",
                    "message": str(exc),
                },
            )
            recorder.finish_span(
                root_span,
                prompt_tokens=usage["prompt_tokens"],
                completion_tokens=usage["completion_tokens"],
                breakdown=usage["breakdown"],
                input_data=root_span.input_data,
                output_data={
                    "status_code": status_code,
                    "response_bytes": len(response_body),
                    "trace_file": "",
                },
                status="error",
                error_data={
                    "type": "HTTPError",
                    "message": str(exc),
                },
            )
            trace_path = _write_trace(config.trace_output_dir, recorder.as_list(), root_span.id)
            if isinstance(root_span.output_data, dict):
                root_span.output_data["trace_file"] = str(trace_path)
                _rewrite_trace(trace_path, recorder.as_list())
            self._send_response(status_code, response_headers, response_body, root_span.id)
        except URLError as exc:
            self._send_gateway_error(recorder, root_span, forward_span, "URLError", str(exc))
        except Exception as exc:  # pragma: no cover - defensive handler path
            self._send_gateway_error(
                recorder,
                root_span,
                forward_span,
                exc.__class__.__name__,
                str(exc),
                include_traceback=True,
            )

    def _forward_request(
        self,
        url: str,
        body: bytes,
        timeout_seconds: float,
    ) -> tuple[int, dict[str, str], bytes]:
        headers = _forward_headers(self.headers)
        request = Request(
            url=url,
            data=body if body else None,
            headers=headers,
            method=self.command,
        )
        with urlopen(request, timeout=timeout_seconds) as response:
            return response.status, dict(response.headers.items()), response.read()

    def _read_request_body(self) -> bytes:
        content_length = self.headers.get("Content-Length")
        if not content_length:
            return b""
        try:
            size = int(content_length)
        except ValueError:
            return b""
        if size <= 0:
            return b""
        return self.rfile.read(size)

    def _send_response(
        self,
        status_code: int,
        headers: dict[str, str],
        body: bytes,
        trace_id: str,
    ) -> None:
        self.send_response(status_code)
        for key, value in headers.items():
            if key.lower() in HOP_BY_HOP_HEADERS or key.lower() == "content-length":
                continue
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Agent-Trace-Id", trace_id)
        self.end_headers()
        if self.command != "HEAD" and body:
            self.wfile.write(body)

    def _send_gateway_error(
        self,
        recorder: TraceRecorder,
        root_span: Any,
        forward_span: Any,
        error_type: str,
        message: str,
        include_traceback: bool = False,
    ) -> None:
        error_data: dict[str, Any] = {
            "type": error_type,
            "message": message,
        }
        if include_traceback:
            error_data["traceback"] = traceback.format_exc()

        recorder.finish_span(
            forward_span,
            input_data=forward_span.input_data,
            status="error",
            error_data=error_data,
        )
        recorder.finish_span(
            root_span,
            input_data=root_span.input_data,
            output_data={
                "status_code": 502,
                "response_bytes": 0,
                "trace_file": "",
            },
            status="error",
            error_data=error_data,
        )
        trace_path = _write_trace(self.gateway_config.trace_output_dir, recorder.as_list(), root_span.id)
        if isinstance(root_span.output_data, dict):
            root_span.output_data["trace_file"] = str(trace_path)
            _rewrite_trace(trace_path, recorder.as_list())

        body = json.dumps(
            {
                "error": {
                    "type": error_type,
                    "message": message,
                    "trace_id": root_span.id,
                }
            }
        ).encode("utf-8")
        self.send_response(502)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Agent-Trace-Id", root_span.id)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)


class ThreadedGatewayServer(ThreadingHTTPServer):
    """Threaded HTTP server for concurrent proxy requests."""

    daemon_threads = True


def run_server(config: ProxyConfig) -> None:
    """Start serving requests until interrupted."""
    config.trace_output_dir.mkdir(parents=True, exist_ok=True)

    handler_class = type(
        "ConfiguredGatewayHandler",
        (GatewayHandler,),
        {"gateway_config": config},
    )
    server = ThreadedGatewayServer((config.listen_host, config.listen_port), handler_class)
    print(
        "Listening on "
        f"http://{config.listen_host}:{config.listen_port} -> {config.upstream_base_url}"
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def _request_headers(headers: Any) -> dict[str, str]:
    return {key: value for key, value in headers.items()}


def _forward_headers(headers: Any) -> dict[str, str]:
    forwarded: dict[str, str] = {}
    for key, value in headers.items():
        key_lower = key.lower()
        if key_lower in HOP_BY_HOP_HEADERS or key_lower in {"host", "content-length"}:
            continue
        if key_lower == "accept-encoding":
            continue
        forwarded[key] = value
    forwarded["Accept-Encoding"] = "identity"
    return forwarded


def _redact_headers(headers: dict[str, str]) -> dict[str, str]:
    redacted = dict(headers)
    authorization = redacted.get("Authorization")
    if authorization:
        redacted["Authorization"] = _mask_secret(authorization)
    return redacted


def _mask_secret(value: str) -> str:
    if len(value) <= 10:
        return "***"
    return f"{value[:6]}...{value[-4:]}"


def _build_upstream_url(base_url: str, request_path: str) -> str:
    base = urlsplit(base_url)
    incoming = urlsplit(request_path)
    base_path = base.path.rstrip("/")
    incoming_path = incoming.path.lstrip("/")
    merged_path = f"{base_path}/{incoming_path}" if incoming_path else base_path or "/"
    if not merged_path.startswith("/"):
        merged_path = f"/{merged_path}"
    return urlunsplit(
        SplitResult(
            scheme=base.scheme,
            netloc=base.netloc,
            path=merged_path,
            query=incoming.query,
            fragment="",
        )
    )


def _extract_usage(body: bytes, headers: dict[str, str]) -> dict[str, Any]:
    content_type = headers.get("Content-Type", headers.get("content-type", ""))
    if "json" not in content_type.lower() or not body:
        return {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "breakdown": {},
        }

    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "breakdown": {},
        }

    usage = payload.get("usage")
    if not isinstance(usage, dict):
        return {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "breakdown": {},
        }

    prompt_tokens = _usage_int(usage, "prompt_tokens", "input_tokens")
    completion_tokens = _usage_int(usage, "completion_tokens", "output_tokens")
    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "breakdown": {
            "upstream_usage": usage,
        },
    }


def _usage_int(usage: dict[str, Any], *keys: str) -> int:
    for key in keys:
        value = usage.get(key)
        try:
            return int(value)
        except (TypeError, ValueError):
            continue
    return 0


def _write_trace(trace_dir: Path, trace_payload: list[dict[str, Any]], trace_id: str) -> Path:
    trace_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = trace_dir / f"{timestamp}_{trace_id}.json"
    _rewrite_trace(path, trace_payload)
    return path


def _rewrite_trace(path: Path, trace_payload: list[dict[str, Any]]) -> None:
    path.write_text(
        json.dumps(trace_payload, indent=2, sort_keys=True),
        encoding="utf-8",
    )
