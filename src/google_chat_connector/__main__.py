"""CLI entry point.

Usage:
    google-chat-connector             # run the MCP server over stdio
    google-chat-connector authorize   # one-time interactive OAuth sign-in
    google-chat-connector config      # print the resolved (non-secret) config
    google-chat-connector version     # print the version
"""

from __future__ import annotations

import json
import sys

from . import __version__


def _print_config() -> None:
    from .config import load_settings

    settings = load_settings()
    summary = settings.describe()
    # Add a quick "authorized?" hint without touching secrets.
    if settings.has_inline_token:
        summary["authorized"] = "token provided inline"
    else:
        summary["authorized"] = settings.token_path.exists()
    print(json.dumps(summary, indent=2))


def main() -> None:
    args = sys.argv[1:]
    command = args[0] if args else None

    if command in {"-h", "--help", "help"}:
        print(__doc__)
        return

    if command in {"-V", "--version", "version"}:
        print(f"google-chat-connector {__version__}")
        return

    if command == "config":
        _print_config()
        return

    if command == "authorize":
        from .auth import authorize

        path = authorize()
        print(f"Authorization complete. Token saved to: {path}")
        return

    if command is not None:
        print(f"Unknown command: {command}\n", file=sys.stderr)
        print(__doc__, file=sys.stderr)
        raise SystemExit(2)

    from .server import main as run_server

    run_server()


if __name__ == "__main__":
    main()
