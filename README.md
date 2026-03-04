# Agent Token Analyzer

Minimal monorepo for tracing LLM agent token usage and visualizing trace output.

The repository is split into four projects:

- [`sdk/`](https://github.com/FoxCchyi/agent-token-analyzer/tree/main/sdk): Python SDK for span recording, token accounting, and provider adapters
- [`demo/`](https://github.com/FoxCchyi/agent-token-analyzer/tree/main/demo): Python demo app that produces a trace JSON file
- [`server/`](https://github.com/FoxCchyi/agent-token-analyzer/tree/main/server): Python HTTP gateway that records traces before forwarding to an upstream OpenAI-compatible base URL
- [`ui/`](https://github.com/FoxCchyi/agent-token-analyzer/tree/main/ui): Next.js trace viewer for browsing span trees and node details

## Repository Layout

```text
agent-token-analyzer/
  sdk/
    pyproject.toml
    src/agent_token_analyzer/
  demo/
    pyproject.toml
    src/demo_app/
    trace_output.json
  server/
    pyproject.toml
    src/agent_token_gateway/
  ui/
    package.json
    app/
    public/
```

## SDK

The SDK is a standalone Python package using a `src/` layout.

Install it in editable mode:

```bash
python3 -m pip install -e ./sdk
```

If you want the OpenAI provider adapter:

```bash
python3 -m pip install -e "./sdk[openai]"
```

Main exports include:

- `Span`
- `TraceRecorder`
- `trace_span`
- `write_json`
- `OpenAIAdapter`

Import path:

```python
from agent_token_analyzer import trace_span, write_json
```

## Demo

The demo is a separate Python app that imports the SDK package.

Install it after the SDK:

```bash
python3 -m pip install -e ./sdk
python3 -m pip install -e ./demo
```

Run it:

```bash
python3 -m demo_app.simple_agent
```

What it does:

- creates one root `agent_run` span
- records at least three `tool` spans
- records one `llm` span
- writes JSON output to [`demo/trace_output.json`](https://github.com/FoxCchyi/agent-token-analyzer/blob/main/demo/trace_output.json)

### Real OpenAI Call

The demo falls back to a local fake provider by default if no real provider is available.

To use the real OpenAI adapter:

```bash
python3 -m pip install -e "./sdk[openai]"
python3 -m pip install -e ./demo

export OPENAI_API_KEY="your-key"
export OPENAI_MODEL="gpt-4.1-mini"
export LLM_PROVIDER="openai"

python3 -m demo_app.simple_agent
```

If the SDK is missing, env vars are unset, or the call fails, the demo falls back to a local in-memory response so the trace flow still works.

## UI

The UI is a standalone Next.js app that reads a trace JSON file in the browser.

Install and run it:

```bash
cd ui
npm install
npm run dev
```

Features:

- choose any local `trace_output.json`
- click `Load Demo Trace` to open the bundled sample trace
- inspect spans as a tree using `id` / `parent_id`
- click any node to view timing, token usage, I/O payloads, breakdown, and errors
- expand or collapse tree branches

## Server

The server is a minimal HTTP proxy gateway intended for OpenAI-compatible APIs.

Install it after the SDK:

```bash
python3 -m pip install -e ./sdk
python3 -m pip install -e ./server
```

Create a config based on [`server/config.example.json`](https://github.com/FoxCchyi/agent-token-analyzer/blob/main/server/config.example.json), then run:

```bash
python3 -m agent_token_gateway --config ./server/config.example.json
```

What it does:

- accepts HTTP requests on the configured local address
- records one trace JSON file per request into `trace_output_dir`
- forwards the request to `upstream_base_url` using the original path and query
- returns the upstream response and adds `X-Agent-Trace-Id` to the response headers

## Trace Shape

Each trace is a JSON array of spans. Each span includes:

- `id`
- `parent_id`
- `type`
- `started_at`
- `ended_at`
- `duration_ms`
- `status`
- `error_data`
- `input_data`
- `output_data`
- `prompt_tokens`
- `completion_tokens`
- `cost_usd`
- `breakdown`

## Development Notes

- Root [`pyproject.toml`](https://github.com/FoxCchyi/agent-token-analyzer/blob/main/pyproject.toml) is only a workspace marker for this monorepo
- Packaging is handled separately by [`sdk/pyproject.toml`](https://github.com/FoxCchyi/agent-token-analyzer/blob/main/sdk/pyproject.toml) and [`demo/pyproject.toml`](https://github.com/FoxCchyi/agent-token-analyzer/blob/main/demo/pyproject.toml)
- [`ui/package.json`](https://github.com/FoxCchyi/agent-token-analyzer/blob/main/ui/package.json) is the frontend project entrypoint
