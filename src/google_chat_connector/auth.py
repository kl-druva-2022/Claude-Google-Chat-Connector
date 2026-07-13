"""OAuth handling for the Google Chat connector.

The connector reads Google Chat on the user's behalf using an installed
("desktop") OAuth client. Authorization happens once via
``google-chat-connector authorize``; the resulting token is cached and refreshed
automatically afterwards.

Credentials and the cached token may each come from a file path or from inline
JSON (see :mod:`google_chat_connector.config`), so the connector runs equally
well from a local checkout or a container with secrets injected as env vars.
"""

from __future__ import annotations

import json
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from .config import DEFAULT_SCOPES, Settings, load_settings

# Kept for backwards compatibility with earlier imports.
SCOPES = list(DEFAULT_SCOPES)


def credentials_path() -> Path:
    """Path to the OAuth client secret (``credentials.json``)."""
    return load_settings().credentials_path


def token_path() -> Path:
    """Path to the cached user token (``token.json``)."""
    return load_settings().token_path


def _save(creds: Credentials, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(creds.to_json())
    # Tokens are secrets -- keep them owner-readable only where supported.
    try:
        path.chmod(0o600)
    except OSError:
        pass


def _load_cached(settings: Settings) -> Credentials | None:
    scopes = list(settings.scopes)
    if settings.token_json:
        return Credentials.from_authorized_user_info(
            json.loads(settings.token_json), scopes
        )
    if settings.token_path.exists():
        return Credentials.from_authorized_user_file(str(settings.token_path), scopes)
    return None


def _build_flow(settings: Settings) -> InstalledAppFlow:
    scopes = list(settings.scopes)
    if settings.credentials_json:
        return InstalledAppFlow.from_client_config(
            json.loads(settings.credentials_json), scopes
        )
    if not settings.credentials_path.exists():
        raise FileNotFoundError(
            f"OAuth client secret not found at {settings.credentials_path}. "
            "Download a 'Desktop app' OAuth client from the Google Cloud Console and "
            "set GOOGLE_CHAT_CREDENTIALS to its path (or GOOGLE_CHAT_CREDENTIALS_JSON "
            "to its contents). See the README."
        )
    return InstalledAppFlow.from_client_secrets_file(
        str(settings.credentials_path), scopes
    )


def load_credentials(
    allow_interactive: bool = False, settings: Settings | None = None
) -> Credentials:
    """Return valid user credentials, refreshing or prompting as needed.

    Args:
        allow_interactive: When True, launch the browser OAuth consent flow if no
            valid cached token exists. The MCP server runs headless and calls this
            with ``False``; the ``authorize`` CLI passes ``True``.
        settings: Resolved configuration; loaded from the environment if omitted.
    """
    settings = settings or load_settings()
    creds = _load_cached(settings)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        if not settings.token_json:  # can't persist an env-injected token
            _save(creds, settings.token_path)
        return creds

    if not allow_interactive:
        raise RuntimeError(
            "Google Chat connector is not authorized. Run "
            "`google-chat-connector authorize` once to sign in."
        )

    flow = _build_flow(settings)
    creds = flow.run_local_server(port=settings.oauth_port)
    _save(creds, settings.token_path)
    return creds


def authorize(settings: Settings | None = None) -> Path:
    """Run the interactive consent flow and persist the token. Returns its path."""
    settings = settings or load_settings()
    load_credentials(allow_interactive=True, settings=settings)
    return settings.token_path
