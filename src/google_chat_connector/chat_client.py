"""Thin wrapper around the Google Chat REST API (chat_v1).

Each method maps to a single Chat API call and returns the raw JSON dict so the
server layer can shape it for the model. The Google API client is built lazily
so the MCP server can start before the user has authorized.
"""

from __future__ import annotations

from typing import Any

from googleapiclient.discovery import build

from .auth import load_credentials


class GoogleChatClient:
    def __init__(self) -> None:
        self._service = None

    @property
    def service(self):
        if self._service is None:
            creds = load_credentials()
            # cache_discovery=False avoids the noisy file-cache warning and works
            # cleanly in headless / read-only environments.
            self._service = build(
                "chat", "v1", credentials=creds, cache_discovery=False
            )
        return self._service

    # -- Spaces -----------------------------------------------------------
    def list_spaces(
        self,
        *,
        space_filter: str | None = None,
        page_size: int = 100,
        page_token: str | None = None,
    ) -> dict[str, Any]:
        return (
            self.service.spaces()
            .list(filter=space_filter, pageSize=page_size, pageToken=page_token)
            .execute()
        )

    def get_space(self, name: str) -> dict[str, Any]:
        return self.service.spaces().get(name=name).execute()

    def find_direct_message(self, user_name: str) -> dict[str, Any]:
        return self.service.spaces().findDirectMessage(name=user_name).execute()

    # -- Messages ---------------------------------------------------------
    def list_messages(
        self,
        parent: str,
        *,
        page_size: int = 100,
        page_token: str | None = None,
        order_by: str | None = None,
        message_filter: str | None = None,
        show_deleted: bool = False,
    ) -> dict[str, Any]:
        return (
            self.service.spaces()
            .messages()
            .list(
                parent=parent,
                pageSize=page_size,
                pageToken=page_token,
                orderBy=order_by,
                filter=message_filter,
                showDeleted=show_deleted,
            )
            .execute()
        )

    def get_message(self, name: str) -> dict[str, Any]:
        return self.service.spaces().messages().get(name=name).execute()

    # -- Members ----------------------------------------------------------
    def list_members(
        self,
        parent: str,
        *,
        page_size: int = 100,
        page_token: str | None = None,
    ) -> dict[str, Any]:
        return (
            self.service.spaces()
            .members()
            .list(parent=parent, pageSize=page_size, pageToken=page_token)
            .execute()
        )
