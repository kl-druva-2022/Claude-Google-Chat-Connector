"""MCP server exposing Google Chat review/search tools to Claude.

Tools are read-only: they list and search spaces (including direct messages)
and the messages within them. Nothing in this connector can post, edit, or
delete Chat content.
"""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from . import hosted_search
from .chat_client import GoogleChatClient
from .formatting import (
    build_time_filter,
    message_matches,
    summarize_message,
    summarize_space,
)

mcp = FastMCP("google-chat")
_client = GoogleChatClient()

# Guard rails so a broad search can't accidentally page through everything.
_MAX_SCAN_DEFAULT = 1000
_MESSAGE_PAGE = 100


def _normalize_space_name(space: str) -> str:
    """Accept either ``spaces/AAA`` or a bare ``AAA`` id."""
    space = space.strip()
    return space if space.startswith("spaces/") else f"spaces/{space}"


@mcp.tool()
def list_spaces(space_type: str | None = None, limit: int = 100) -> dict[str, Any]:
    """List Google Chat spaces the authorized user belongs to.

    Args:
        space_type: Optional filter. One of "SPACE" (named spaces),
            "GROUP_CHAT" (group conversations), or "DIRECT_MESSAGE" (1:1 DMs).
            Leave empty to return all types.
        limit: Maximum number of spaces to return (1-1000).
    """
    space_filter = None
    if space_type:
        space_filter = f'spaceType = "{space_type.strip().upper()}"'

    spaces: list[dict[str, Any]] = []
    page_token: str | None = None
    while len(spaces) < limit:
        page = _client.list_spaces(
            space_filter=space_filter,
            page_size=min(_MESSAGE_PAGE, limit - len(spaces)),
            page_token=page_token,
        )
        spaces.extend(summarize_space(s) for s in page.get("spaces", []))
        page_token = page.get("nextPageToken")
        if not page_token:
            break

    return {"count": len(spaces), "spaces": spaces[:limit]}


@mcp.tool()
def list_direct_messages(limit: int = 100) -> dict[str, Any]:
    """List the authorized user's direct-message (1:1) conversations."""
    return list_spaces(space_type="DIRECT_MESSAGE", limit=limit)


@mcp.tool()
def get_space(space: str) -> dict[str, Any]:
    """Get details about a single space or DM.

    Args:
        space: The space resource name, e.g. "spaces/AAAAAAAAAAA".
    """
    return _client.get_space(_normalize_space_name(space))


@mcp.tool()
def list_messages(
    space: str,
    limit: int = 25,
    order: str = "DESC",
    start_time: str | None = None,
    end_time: str | None = None,
) -> dict[str, Any]:
    """List messages in a space or DM, newest first by default.

    Args:
        space: The space resource name, e.g. "spaces/AAAAAAAAAAA".
        limit: Maximum number of messages to return (1-1000).
        order: "DESC" for newest first or "ASC" for oldest first.
        start_time: Optional RFC-3339 lower bound, e.g. "2024-01-01T00:00:00Z".
        end_time: Optional RFC-3339 upper bound.
    """
    parent = _normalize_space_name(space)
    order_by = f"createTime {order.strip().upper()}"
    message_filter = build_time_filter(start_time, end_time)

    messages: list[dict[str, Any]] = []
    page_token: str | None = None
    while len(messages) < limit:
        page = _client.list_messages(
            parent,
            page_size=min(_MESSAGE_PAGE, limit - len(messages)),
            page_token=page_token,
            order_by=order_by,
            message_filter=message_filter,
        )
        messages.extend(
            summarize_message(m, parent) for m in page.get("messages", [])
        )
        page_token = page.get("nextPageToken")
        if not page_token:
            break

    return {"space": parent, "count": len(messages), "messages": messages[:limit]}


@mcp.tool()
def get_message(message: str) -> dict[str, Any]:
    """Get the full content of a single message.

    Args:
        message: The message resource name, e.g.
            "spaces/AAAAAAAAAAA/messages/BBBBBBBBBBB".
    """
    return _client.get_message(message.strip())


@mcp.tool()
def list_members(space: str, limit: int = 100) -> dict[str, Any]:
    """List the members of a space or DM (useful to resolve sender identities).

    Args:
        space: The space resource name, e.g. "spaces/AAAAAAAAAAA".
        limit: Maximum number of members to return.
    """
    parent = _normalize_space_name(space)
    members: list[dict[str, Any]] = []
    page_token: str | None = None
    while len(members) < limit:
        page = _client.list_members(
            parent,
            page_size=min(_MESSAGE_PAGE, limit - len(members)),
            page_token=page_token,
        )
        members.extend(page.get("memberships", []))
        page_token = page.get("nextPageToken")
        if not page_token:
            break
    return {"space": parent, "count": len(members), "members": members[:limit]}


@mcp.tool()
async def search_messages(
    query: str,
    page_size: int = 25,
    page_token: str | None = None,
) -> dict[str, Any]:
    """Server-side full-text search across all your Google Chat spaces and DMs.

    Runs as the authenticated user: results are permission-trimmed to messages
    you can see, searched across every space you belong to. This delegates to
    Google's hosted Chat MCP server (`search_messages`) — the only Google API
    that offers true keyword search for end users (the Chat REST API cannot).

    The `query` is a Google Chat search filter. It accepts free-text keywords and
    can be combined (with `AND`) with operators such as:
      - `is_unread()`                         — only unread messages
      - `has_link()` / `attachment:*`         — messages with links / attachments
      - `sender.name = "users/me"`            — messages you sent
      - `annotations.user_mentions.user.name:"users/me"` — messages mentioning you

    Examples:
      - `tasks AND is_unread()`
      - `"quarterly planning"`
      - `budget AND has_link()`

    Args:
        query: Google Chat search filter (keywords and/or operators).
        page_size: Maximum number of results to return.
        page_token: Token from a previous response to fetch the next page.
    """
    return await hosted_search.search_messages(
        query, page_size=page_size, page_token=page_token
    )


@mcp.tool()
def search_messages_local(
    query: str,
    space: str | None = None,
    max_results: int = 20,
    start_time: str | None = None,
    end_time: str | None = None,
    max_scanned: int = _MAX_SCAN_DEFAULT,
) -> dict[str, Any]:
    """Client-side substring search — a fallback when hosted search is unavailable.

    Prefer `search_messages` (server-side). Use this only if your account can't
    reach Google's hosted Chat MCP server (e.g. some consumer accounts). It scans
    recent messages via the REST API (newest first) and returns those whose text
    contains the query (case-insensitive). Narrow the scan with `space` and/or a
    `start_time`/`end_time` window for faster, more relevant results.

    Args:
        query: Text to look for within message bodies.
        space: Optional space/DM to restrict the search to. If omitted, all of
            the user's spaces are scanned (bounded by `max_scanned`).
        max_results: Maximum number of matching messages to return.
        start_time: Optional RFC-3339 lower bound, e.g. "2024-01-01T00:00:00Z".
        end_time: Optional RFC-3339 upper bound.
        max_scanned: Safety cap on how many messages are examined in total.
    """
    if space:
        target_spaces = [_normalize_space_name(space)]
    else:
        target_spaces = [
            s["name"]
            for s in _client.list_spaces(page_size=_MESSAGE_PAGE).get("spaces", [])
            if s.get("name")
        ]

    message_filter = build_time_filter(start_time, end_time)
    results: list[dict[str, Any]] = []
    scanned = 0

    for parent in target_spaces:
        page_token: str | None = None
        while True:
            page = _client.list_messages(
                parent,
                page_size=_MESSAGE_PAGE,
                page_token=page_token,
                order_by="createTime DESC",
                message_filter=message_filter,
            )
            for m in page.get("messages", []):
                scanned += 1
                if message_matches(m, query):
                    results.append(summarize_message(m, parent))
                    if len(results) >= max_results:
                        return _search_result(query, results, scanned, truncated=True)
            page_token = page.get("nextPageToken")
            if not page_token or scanned >= max_scanned:
                break
        if scanned >= max_scanned:
            return _search_result(query, results, scanned, truncated=True)

    return _search_result(query, results, scanned, truncated=False)


def _search_result(
    query: str, results: list[dict[str, Any]], scanned: int, truncated: bool
) -> dict[str, Any]:
    return {
        "query": query,
        "matches": len(results),
        "messages_scanned": scanned,
        "truncated": truncated,
        "results": results,
    }


def main() -> None:
    """Run the connector over stdio (the transport Claude Desktop expects)."""
    mcp.run()


if __name__ == "__main__":
    main()
