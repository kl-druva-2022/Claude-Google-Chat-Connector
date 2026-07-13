"""Centralized, environment-driven configuration for the connector.

Everything the connector needs to run is read from ``GOOGLE_CHAT_*`` environment
variables so it can be configured entirely through a Claude Desktop / Claude Code
``env`` block, a shell, or a container's environment -- no code changes required.

Secrets can be provided either as a **file path** (handy for local use) or
**inline JSON** (handy for containers/hosted deployments where mounting a file is
awkward):

    GOOGLE_CHAT_CREDENTIALS       Path to the OAuth client secret JSON.
    GOOGLE_CHAT_CREDENTIALS_JSON  ...or the client secret JSON itself, inline.
    GOOGLE_CHAT_TOKEN             Path to the cached user token JSON.
    GOOGLE_CHAT_TOKEN_JSON        ...or the token JSON itself, inline.

Other tunables:

    GOOGLE_CHAT_SCOPES            Space-separated OAuth scopes (defaults below).
    GOOGLE_CHAT_OAUTH_PORT        Local port for the consent flow (0 = auto).
    GOOGLE_CHAT_PAGE_SIZE         Per-request API page size (default 100).
    GOOGLE_CHAT_MAX_SCAN          Cap on messages scanned by search (default 1000).
    GOOGLE_CHAT_SERVER_NAME       MCP server name shown to clients (default google-chat).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

ENV_PREFIX = "GOOGLE_CHAT_"

# Read-only scopes -- this connector never writes to Google Chat.
DEFAULT_SCOPES: tuple[str, ...] = (
    "https://www.googleapis.com/auth/chat.spaces.readonly",
    "https://www.googleapis.com/auth/chat.messages.readonly",
    "https://www.googleapis.com/auth/chat.memberships.readonly",
)

DEFAULT_CREDENTIALS = "credentials.json"
DEFAULT_TOKEN = "token.json"


@dataclass(frozen=True)
class Settings:
    """Resolved connector configuration."""

    credentials_path: Path
    credentials_json: str | None
    token_path: Path
    token_json: str | None
    scopes: tuple[str, ...]
    oauth_port: int
    page_size: int
    max_scan: int
    server_name: str

    @property
    def has_inline_credentials(self) -> bool:
        return bool(self.credentials_json)

    @property
    def has_inline_token(self) -> bool:
        return bool(self.token_json)

    def describe(self) -> dict[str, Any]:
        """Non-secret summary suitable for logging or a `config` command.

        Never includes the contents of inline JSON secrets.
        """
        return {
            "credentials_source": (
                "inline (GOOGLE_CHAT_CREDENTIALS_JSON)"
                if self.has_inline_credentials
                else str(self.credentials_path)
            ),
            "token_source": (
                "inline (GOOGLE_CHAT_TOKEN_JSON)"
                if self.has_inline_token
                else str(self.token_path)
            ),
            "scopes": list(self.scopes),
            "oauth_port": self.oauth_port,
            "page_size": self.page_size,
            "max_scan": self.max_scan,
            "server_name": self.server_name,
        }


def _clean(value: str | None) -> str | None:
    """Treat missing/whitespace-only env values as unset."""
    if value is None:
        return None
    value = value.strip()
    return value or None


def load_settings(environ: Mapping[str, str] | None = None) -> Settings:
    """Build :class:`Settings` from the environment (or a supplied mapping)."""
    env = os.environ if environ is None else environ

    def get(name: str, default: str | None = None) -> str | None:
        return env.get(ENV_PREFIX + name, default)

    def get_int(name: str, default: int) -> int:
        raw = _clean(get(name))
        if raw is None:
            return default
        try:
            return int(raw)
        except ValueError as exc:
            raise ValueError(
                f"{ENV_PREFIX + name} must be an integer, got {raw!r}"
            ) from exc

    scopes_raw = _clean(get("SCOPES"))
    scopes = (
        tuple(s for s in scopes_raw.split() if s) if scopes_raw else DEFAULT_SCOPES
    )

    return Settings(
        credentials_path=Path(get("CREDENTIALS", DEFAULT_CREDENTIALS)).expanduser(),
        credentials_json=_clean(get("CREDENTIALS_JSON")),
        token_path=Path(get("TOKEN", DEFAULT_TOKEN)).expanduser(),
        token_json=_clean(get("TOKEN_JSON")),
        scopes=scopes,
        oauth_port=get_int("OAUTH_PORT", 0),
        page_size=get_int("PAGE_SIZE", 100),
        max_scan=get_int("MAX_SCAN", 1000),
        server_name=_clean(get("SERVER_NAME")) or "google-chat",
    )
