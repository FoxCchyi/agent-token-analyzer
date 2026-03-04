"""CLI entrypoint for the proxy gateway."""

from __future__ import annotations

import argparse

from .config import load_config
from .proxy_server import run_server


def main() -> None:
    """Load configuration and start the server."""
    parser = argparse.ArgumentParser(description="Run the agent token proxy gateway.")
    parser.add_argument(
        "--config",
        default="server/config.example.json",
        help="Path to the JSON config file.",
    )
    args = parser.parse_args()
    config = load_config(args.config)
    run_server(config)


if __name__ == "__main__":
    main()
