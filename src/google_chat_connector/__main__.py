"""CLI entry point.

Usage:
    google-chat-connector            # run the MCP server over stdio
    google-chat-connector authorize  # one-time interactive OAuth sign-in
"""

from __future__ import annotations

import sys


def main() -> None:
    args = sys.argv[1:]

    if args and args[0] == "authorize":
        from .auth import authorize

        path = authorize()
        print(f"Authorization complete. Token saved to: {path}")
        return

    if args and args[0] in {"-h", "--help", "help"}:
        print(__doc__)
        return

    from .server import main as run_server

    run_server()


if __name__ == "__main__":
    main()
