# Agent Token Gateway

Minimal HTTP proxy that records a per-request trace and forwards the request to a configured upstream base URL.

## Run

Install the SDK and server package:

```bash
python3 -m pip install -e ./sdk
python3 -m pip install -e ./server
```

Start the proxy:

```bash
python3 -m agent_token_gateway --config ./server/config.example.json
```

The proxy writes one trace JSON file per request into the configured trace directory.
