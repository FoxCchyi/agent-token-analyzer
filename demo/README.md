# agent-token-analyzer-demo

Demo application for the trace SDK.

## Install

Install the SDK first, then the demo:

```bash
python3 -m pip install -e ../sdk
python3 -m pip install -e .
```

If you want the real OpenAI path:

```bash
python3 -m pip install -e "../sdk[openai]"
python3 -m pip install -e .
```

## Run

```bash
python3 -m demo_app.simple_agent
```

The demo writes output to [`trace_output.json`](/Users/bytedance/playCode/agent-token-analyzer/demo/trace_output.json).

## Real Provider

Set these environment variables to use the OpenAI adapter:

```bash
export OPENAI_API_KEY="your-key"
export OPENAI_MODEL="gpt-4.1-mini"
export LLM_PROVIDER="openai"
```

If the provider is unavailable, the demo falls back to a local in-memory response.
