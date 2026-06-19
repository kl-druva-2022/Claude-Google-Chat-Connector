"""Pure helpers for shaping Chat API responses and building filters.

Kept free of network/SDK dependencies so they can be unit tested in isolation.
"""

from __future__ import annotations

from typing import Any


def build_time_filter(start_time: str | None, end_time: str | None) -> str | None:
    """Build a ``spaces.messages.list`` filter from RFC-3339 timestamps.

    The Chat API supports filtering on ``createTime``. Both bounds are optional.
    Example output: ``createTime > "2024-01-01T00:00:00Z" AND createTime < "..."``.
    """
    clauses: list[str] = []
    if start_time:
        clauses.append(f'createTime > "{start_time}"')
    if end_time:
        clauses.append(f'createTime < "{end_time}"')
    return " AND ".join(clauses) if clauses else None


def summarize_space(space: dict[str, Any]) -> dict[str, Any]:
    """Project a Space resource down to the fields a model cares about."""
    return {
        "name": space.get("name"),
        "displayName": space.get("displayName"),
        "spaceType": space.get("spaceType"),
        "singleUserBotDm": space.get("singleUserBotDm"),
        "spaceHistoryState": space.get("spaceHistoryState"),
    }


def _sender_label(sender: dict[str, Any] | None) -> dict[str, Any] | None:
    if not sender:
        return None
    return {
        "name": sender.get("name"),
        "displayName": sender.get("displayName"),
        "type": sender.get("type"),
    }


def message_text(message: dict[str, Any]) -> str:
    """Best-effort plain text of a message for searching/display."""
    return message.get("text") or message.get("formattedText") or message.get("argumentText") or ""


def summarize_message(message: dict[str, Any], space_name: str | None = None) -> dict[str, Any]:
    """Project a Message resource down to the fields a model cares about."""
    return {
        "name": message.get("name"),
        "space": space_name or message.get("space", {}).get("name"),
        "thread": message.get("thread", {}).get("name"),
        "sender": _sender_label(message.get("sender")),
        "createTime": message.get("createTime"),
        "text": message_text(message),
    }


def message_matches(message: dict[str, Any], query: str) -> bool:
    """Case-insensitive substring match against a message's text."""
    return query.casefold() in message_text(message).casefold()
