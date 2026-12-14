# ruff: noqa: F841  (unused locals carried over verbatim from the Juno tool versions)
"""
Juno flavor overrides for the upstream ``gslides.slides_tools`` tools.

Fork-specific (Uptycs). These tools replace the upstream tools of the same name
so the responses match the juno-mcp-proxy schema (raw Google API JSON, default
``user_google_email="@"``). Upstream's module is imported first so all other
slides tools stay exactly as upstream ships them.

Do not edit ``gslides/slides_tools.py`` for Juno behaviour: change this file instead.
"""

import logging
import asyncio
import json

import gslides.slides_tools  # noqa: F401  (registers the upstream tools first)
from auth.service_decorator import require_google_service
from core.utils import handle_http_errors
from uptycs_ext.overrides import override_tool

logger = logging.getLogger(__name__)


# get_presentation: overrides upstream
@override_tool(
    annotations={
        "title": "Presentation Retriever",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
@handle_http_errors("get_presentation", is_read_only=True, service_type="slides")
@require_google_service("slides", "slides_read")
async def get_presentation(
    service, user_google_email: str = "@", presentation_id: str = ""
) -> str:
    """
    Get details about a Google Slides presentation.

    Args:
        user_google_email (str): The user's Google email address. Defaults to '@' (applies to all users).
        presentation_id (str): The ID of the presentation to retrieve.

    Returns:
        str: JSON with presentation details including title, slides, and page size.
    """
    logger.info(
        f"[get_presentation] Invoked. Email: '{user_google_email}', ID: '{presentation_id}'"
    )

    result = await asyncio.to_thread(
        service.presentations().get(presentationId=presentation_id).execute
    )

    title = result.get("title", "Untitled")
    slides = result.get("slides", [])
    page_size = result.get("pageSize", {})

    logger.info(f"Presentation retrieved successfully for {user_google_email}")
    return json.dumps(result)


# get_page: fork-only (removed upstream)
@override_tool(
    annotations={
        "title": "Presentation Page Retriever",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
@handle_http_errors("get_page", is_read_only=True, service_type="slides")
@require_google_service("slides", "slides_read")
async def get_page(
    service,
    user_google_email: str = "@",
    presentation_id: str = "",
    page_object_id: str = "",
) -> str:
    """
    Get details about a specific page (slide) in a presentation.

    Args:
        user_google_email (str): The user's Google email address. Defaults to '@' (applies to all users).
        presentation_id (str): The ID of the presentation.
        page_object_id (str): The object ID of the page/slide to retrieve.

    Returns:
        str: JSON with page details including elements and layout.
    """
    logger.info(
        f"[get_page] Invoked. Email: '{user_google_email}', Presentation: '{presentation_id}', Page: '{page_object_id}'"
    )

    result = await asyncio.to_thread(
        service.presentations()
        .pages()
        .get(presentationId=presentation_id, pageObjectId=page_object_id)
        .execute
    )

    logger.info(f"Page retrieved successfully for {user_google_email}")
    return json.dumps(result)


# get_page_thumbnail: fork-only (removed upstream)
@override_tool(
    annotations={
        "title": "Presentation Page Thumbnail Generator",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
@handle_http_errors("get_page_thumbnail", is_read_only=True, service_type="slides")
@require_google_service("slides", "slides_read")
async def get_page_thumbnail(
    service,
    user_google_email: str = "@",
    presentation_id: str = "",
    page_object_id: str = "",
    thumbnail_size: str = "MEDIUM",
) -> str:
    """
    Generate a thumbnail URL for a specific page (slide) in a presentation.

    Args:
        user_google_email (str): The user's Google email address. Defaults to '@' (applies to all users).
        presentation_id (str): The ID of the presentation.
        page_object_id (str): The object ID of the page/slide.
        thumbnail_size (str): Size of thumbnail ("LARGE", "MEDIUM", "SMALL"). Defaults to "MEDIUM".

    Returns:
        str: JSON with thumbnail URL and metadata.
    """
    logger.info(
        f"[get_page_thumbnail] Invoked. Email: '{user_google_email}', Presentation: '{presentation_id}', Page: '{page_object_id}', Size: '{thumbnail_size}'"
    )

    result = await asyncio.to_thread(
        service.presentations()
        .pages()
        .getThumbnail(
            presentationId=presentation_id,
            pageObjectId=page_object_id,
            thumbnailProperties_thumbnailSize=thumbnail_size,
            thumbnailProperties_mimeType="PNG",
        )
        .execute
    )

    logger.info(f"Thumbnail generated successfully for {user_google_email}")
    return json.dumps(result)
