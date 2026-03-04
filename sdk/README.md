# agent-token-analyzer-sdk

Python SDK for recording LLM agent traces as span trees.

## Install

Core SDK only:

```bash
python3 -m pip install -e .
```

With OpenAI adapter:

```bash
python3 -m pip install -e ".[openai]"
```

## Main Exports

```python
from agent_token_analyzer import (
    Span,
    TraceRecorder,
    trace_span,
    write_json,
    OpenAIAdapter,
)
```

## Features

- nested span recording via `id` / `parent_id`
- prompt/completion token tracking
- `cost_usd` and token `breakdown`
- `input_data` / `output_data`
- `status` / `error_data`
- `started_at` / `ended_at` / `duration_ms`

## Source Layout

```text
src/agent_token_analyzer/
  agent_trace.py
  recording.py
  schema.py
  providers/
```
