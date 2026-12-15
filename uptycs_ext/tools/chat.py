"""
Juno flavor overrides for the upstream ``gchat.chat_tools`` tools.

Fork-specific (Uptycs). These tools replace the upstream tools of the same name
so the responses match the juno-mcp-proxy schema (raw Google API JSON, default
``user_google_email="@"``). Upstream's module is imported first so all other
chat tools stay exactly as upstream ships them.

Do not edit ``gchat/chat_tools.py`` for Juno behaviour: change this file instead.
"""

import logging
import asyncio
import json
from typing import Optional

import gchat.chat_tools  # noqa: F401  (registers the upstream tools first)
from auth.service_decorator import require_google_service
from core.utils import handle_http_errors
from googleapiclient.errors import HttpError
from uptycs_ext.overrides import override_tool

logger = logging.getLogger(__name__)


# list_spaces: overrides upstream
@override_tool(
    annotations={
        "title": "Chat Spaces Lister",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
@require_google_service("chat", "chat_read")
@handle_http_errors("list_spaces", service_type="chat")
async def list_spaces(
    service,
    user_google_email: str = "@",
    page_size: int = 100,
    space_type: str = "all",  # "all", "room", "dm"
) -> str:
    """
    Lists Google Chat spaces (rooms and direct messages) accessible to the user.

    Args:
        user_google_email (str): The user's Google email address. Defaults to '@' (applies to all users).

    Returns:
        str: JSON with list of accessible Chat spaces and metadata.
    """
    logger.info(f"[list_spaces] Email={user_google_email}, Type={space_type}")

    # Build filter based on space_type
    filter_param = None
    if space_type == "room":
        filter_param = "spaceType = SPACE"
    elif space_type == "dm":
        filter_param = "spaceType = DIRECT_MESSAGE"

    request_params = {"pageSize": page_size}
    if filter_param:
        request_params["filter"] = filter_param

    response = await asyncio.to_thread(service.spaces().list(**request_params).execute)

    spaces = response.get("spaces", [])
    if not spaces:
        return f"No Chat spaces found for type '{space_type}'."

    return json.dumps(response)


# get_messages: overrides upstream
@override_tool(
    annotations={
        "title": "Chat Messages Retriever",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
@require_google_service("chat", "chat_read")
@handle_http_errors("get_messages", service_type="chat")
async def get_messages(
    service,
    user_google_email: str = "@",
    space_id: str = "",
    page_size: int = 50,
    order_by: str = "createTime desc",
) -> str:
    """
    Retrieves messages from a Google Chat space.

    Args:
        user_google_email (str): The user's Google email address. Defaults to '@' (applies to all users).

    Returns:
        str: JSON with messages from the specified space including sender, time, and content.
    """
    logger.info(f"[get_messages] Space ID: '{space_id}' for user '{user_google_email}'")

    # Get space info first
    space_info = await asyncio.to_thread(service.spaces().get(name=space_id).execute)
    space_name = space_info.get("displayName", "Unknown Space")

    # Get messages
    response = await asyncio.to_thread(
        service.spaces()
        .messages()
        .list(parent=space_id, pageSize=page_size, orderBy=order_by)
        .execute
    )

    messages = response.get("messages", [])
    if not messages:
        return f"No messages found in space '{space_name}' (ID: {space_id})."

    return json.dumps({"space": space_info, "messages": response})


# search_messages: overrides upstream
@override_tool(
    annotations={
        "title": "Chat Messages Search",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
@require_google_service("chat", "chat_read")
@handle_http_errors("search_messages", service_type="chat")
async def search_messages(
    service,
    user_google_email: str = "@",
    query: str = "",
    space_id: Optional[str] = None,
    page_size: int = 25,
) -> str:
    """
    Searches for messages in Google Chat spaces by text content.

    Args:
        user_google_email (str): The user's Google email address. Defaults to '@' (applies to all users).

    Returns:
        str: JSON with messages matching the search query across Chat spaces.
    """
    logger.info(f"[search_messages] Email={user_google_email}, Query='{query}'")

    # If specific space provided, search within that space
    if space_id:
        response = await asyncio.to_thread(
            service.spaces()
            .messages()
            .list(parent=space_id, pageSize=page_size, filter=f'text:"{query}"')
            .execute
        )
        messages = response.get("messages", [])
        context = f"space '{space_id}'"
    else:
        # Search across all accessible spaces (this may require iterating through spaces)
        # For simplicity, we'll search the user's spaces first
        spaces_response = await asyncio.to_thread(
            service.spaces().list(pageSize=100).execute
        )
        spaces = spaces_response.get("spaces", [])

        messages = []
        for space in spaces[:10]:  # Limit to first 10 spaces to avoid timeout
            try:
                space_messages = await asyncio.to_thread(
                    service.spaces()
                    .messages()
                    .list(
                        parent=space.get("name"), pageSize=5, filter=f'text:"{query}"'
                    )
                    .execute
                )
                space_msgs = space_messages.get("messages", [])
                for msg in space_msgs:
                    msg["_space_name"] = space.get("displayName", "Unknown")
                messages.extend(space_msgs)
            except HttpError:
                continue  # Skip spaces we can't access
        context = "all accessible spaces"

    if not messages:
        return f"No messages found matching '{query}' in {context}."

    return json.dumps(
        {"count": len(messages), "context": context, "messages": messages}
    )
