"""Server-side Google Chat search via Google's hosted Chat MCP server.

The Google Chat REST API (chat.googleapis.com/v1) has no full-text message
search -- it can only filter ``messages.list`` by create time and thread. The
real, permission-trimmed keyword search that runs "as the authenticated user"
lives in Google's *hosted* Chat MCP server:

    https://chatmcp.googleapis.com/mcp/v1   (Streamable HTTP + OAuth)

Its ``search_messages`` tool searches across every space the user belongs to
(``parent=spaces/-``) using a filter language of free-text keywords plus
operators such as ``is_unread()``, ``has_link()``, ``sender.name = "users/me"``,
and ``attachment:*`` combined with ``AND``.

This module makes our connector an MCP *client* of that hosted server, forwarding
the user's OAuth access token as a bearer credential. The result is a single
connector that offers our curated REST review tools plus true server-side search.
"""

from __future__ import annotations

import json
from typing import Any

from google.auth.transport.requests import Request
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from .auth import load_credentials

HOSTED_MCP_URL = "https://chatmcp.googleapis.com/mcp/v1"
SEARCH_TOOL = "search_messages"


def _pick(properties: dict[str, Any], candidates: list[str], default: str) -> str:
    """Return the first candidate present in a JSON-Schema ``properties`` map.

    When the schema is unknown (empty), fall back to ``default`` so we still send
    a reasonable argument name.
    """
    for name in candidates:
        if name in properties:
            return name
    return default


def build_search_args(
    properties: dict[str, Any],
    query: str,
    page_size: int | None,
    page_token: str | None,
) -> dict[str, Any]:
    """Map our parameters onto the hosted tool's actual input-schema field names.

    ``properties`` is the hosted ``search_messages`` tool's inputSchema
    ``properties`` (may be empty if discovery failed). Being schema-driven keeps
    us resilient to Google's exact naming (``filter`` vs ``query``, ``pageSize``
    vs ``page_size``, etc.).
    """
    unknown = not properties
    args: dict[str, Any] = {}

    args[_pick(properties, ["filter", "query", "q"], "filter")] = query

    # Search all spaces the user belongs to, per the hosted tool's contract.
    if unknown or "parent" in properties:
        args[_pick(properties, ["parent"], "parent")] = "spaces/-"

    if page_size is not None and (unknown or _pick(properties, ["pageSize", "page_size"], "") in properties):
        args[_pick(properties, ["pageSize", "page_size"], "pageSize")] = page_size

    if page_token and (unknown or _pick(properties, ["pageToken", "page_token"], "") in properties):
        args[_pick(properties, ["pageToken", "page_token"], "pageToken")] = page_token

    return args


def _access_token() -> str:
    creds = load_credentials()
    if not creds.valid and creds.refresh_token:
        creds.refresh(Request())
    if not creds.token:
        raise RuntimeError(
            "No OAuth access token available. Run `google-chat-connector authorize`."
        )
    return creds.token


def _serialize(result: Any) -> dict[str, Any]:
    """Turn an MCP CallToolResult into plain JSON-able data."""
    structured = getattr(result, "structuredContent", None)
    if structured:
        return structured

    texts: list[str] = []
    for block in getattr(result, "content", None) or []:
        text = getattr(block, "text", None)
        if text is not None:
            texts.append(text)
    joined = "\n".join(texts)

    if getattr(result, "isError", False):
        raise RuntimeError(f"Hosted search_messages returned an error: {joined}")

    try:
        return json.loads(joined)
    except (json.JSONDecodeError, ValueError):
        return {"text": joined}


async def search_messages(
    query: str,
    page_size: int | None = 25,
    page_token: str | None = None,
) -> dict[str, Any]:
    """Call the hosted Chat MCP server's ``search_messages`` tool.

    Opens a short-lived authenticated MCP session, discovers the tool's input
    schema, forwards the query, and returns the tool's result as plain data.
    """
    token = _access_token()
    headers = {"Authorization": f"Bearer {token}"}

    async with streamablehttp_client(HOSTED_MCP_URL, headers=headers) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()

            properties: dict[str, Any] = {}
            listing = await session.list_tools()
            tool = next((t for t in listing.tools if t.name == SEARCH_TOOL), None)
            if tool is None:
                available = ", ".join(t.name for t in listing.tools) or "(none)"
                raise RuntimeError(
                    f"Hosted Chat MCP server does not expose '{SEARCH_TOOL}'. "
                    f"Available tools: {available}"
                )
            if tool.inputSchema:
                properties = tool.inputSchema.get("properties", {}) or {}

            args = build_search_args(properties, query, page_size, page_token)
            result = await session.call_tool(SEARCH_TOOL, args)
            return _serialize(result)
