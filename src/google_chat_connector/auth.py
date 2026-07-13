"""OAuth handling for the Google Chat connector.

The connector reads Google Chat on the user's behalf, so it uses an installed
("desktop") OAuth client. Authorization happens once via
``google-chat-connector authorize``; the resulting token is cached on disk and
refreshed automatically afterwards.
"""

from __future__ import annotations

import os
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

# Read-only scopes -- this connector never writes to Google Chat.
# These match the scopes Google's hosted Chat MCP server uses, so the same
# token works for both the REST review tools and server-side `search_messages`.
# `chat.users.readstate.readonly` powers the `is_unread()` search operator.
SCOPES = [
    "https://www.googleapis.com/auth/chat.spaces.readonly",
    "https://www.googleapis.com/auth/chat.messages.readonly",
    "https://www.googleapis.com/auth/chat.memberships.readonly",
    "https://www.googleapis.com/auth/chat.users.readstate.readonly",
]

DEFAULT_CREDENTIALS = "credentials.json"
DEFAULT_TOKEN = "token.json"


def credentials_path() -> Path:
    """Path to the OAuth client secret (``credentials.json``)."""
    return Path(os.environ.get("GOOGLE_CHAT_CREDENTIALS", DEFAULT_CREDENTIALS)).expanduser()


def token_path() -> Path:
    """Path to the cached user token (``token.json``)."""
    return Path(os.environ.get("GOOGLE_CHAT_TOKEN", DEFAULT_TOKEN)).expanduser()


def _save(creds: Credentials, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(creds.to_json())
    # Tokens are secrets -- keep them owner-readable only where supported.
    try:
        path.chmod(0o600)
    except OSError:
        pass


def load_credentials(allow_interactive: bool = False) -> Credentials:
    """Return valid user credentials, refreshing or prompting as needed.

    Args:
        allow_interactive: When True, launch the browser OAuth consent flow if
            no valid cached token exists. The MCP server runs headless and so
            calls this with ``False``; the ``authorize`` CLI passes ``True``.
    """
    tok = token_path()
    creds: Credentials | None = None

    if tok.exists():
        creds = Credentials.from_authorized_user_file(str(tok), SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        _save(creds, tok)
        return creds

    if not allow_interactive:
        raise RuntimeError(
            "Google Chat connector is not authorized. Run "
            "`google-chat-connector authorize` once to sign in."
        )

    cred_file = credentials_path()
    if not cred_file.exists():
        raise FileNotFoundError(
            f"OAuth client secret not found at {cred_file}. Download a 'Desktop app' "
            "OAuth client from the Google Cloud Console and set GOOGLE_CHAT_CREDENTIALS "
            "to its path (see README)."
        )

    flow = InstalledAppFlow.from_client_secrets_file(str(cred_file), SCOPES)
    creds = flow.run_local_server(port=0)
    _save(creds, tok)
    return creds


def authorize() -> Path:
    """Run the interactive consent flow and persist the token. Returns its path."""
    load_credentials(allow_interactive=True)
    return token_path()
