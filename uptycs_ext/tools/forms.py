# ruff: noqa: F841  (unused locals carried over verbatim from the Juno tool versions)
"""
Juno flavor overrides for the upstream ``gforms.forms_tools`` tools.

Fork-specific (Uptycs). These tools replace the upstream tools of the same name
so the responses match the juno-mcp-proxy schema (raw Google API JSON, default
``user_google_email="@"``). Upstream's module is imported first so all other
forms tools stay exactly as upstream ships them.

Do not edit ``gforms/forms_tools.py`` for Juno behaviour: change this file instead.
"""

import logging
import asyncio
import json
from typing import Optional

import gforms.forms_tools  # noqa: F401  (registers the upstream tools first)
from auth.service_decorator import require_google_service
from core.utils import handle_http_errors
from uptycs_ext.overrides import override_tool

logger = logging.getLogger(__name__)


# get_form: overrides upstream
@override_tool(
    annotations={
        "title": "Google Form Retriever",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
@handle_http_errors("get_form", is_read_only=True, service_type="forms")
@require_google_service("forms", "forms")
async def get_form(service, user_google_email: str = "@", form_id: str = "") -> str:
    """
    Get a form.

    Args:
        user_google_email (str): The user's Google email address. Defaults to '@' (applies to all users).
        form_id (str): The ID of the form to retrieve.

    Returns:
        str: JSON with form details including title, description, questions, and URLs.
    """
    logger.info(f"[get_form] Invoked. Email: '{user_google_email}', Form ID: {form_id}")

    form = await asyncio.to_thread(service.forms().get(formId=form_id).execute)

    form_info = form.get("info", {})
    title = form_info.get("title", "No Title")
    description = form_info.get("description", "No Description")
    document_title = form_info.get("documentTitle", title)

    edit_url = f"https://docs.google.com/forms/d/{form_id}/edit"
    responder_url = form.get(
        "responderUri", f"https://docs.google.com/forms/d/{form_id}/viewform"
    )

    items = form.get("items", [])
    questions_summary = []
    for i, item in enumerate(items, 1):
        item_title = item.get("title", f"Question {i}")
        item_type = (
            item.get("questionItem", {}).get("question", {}).get("required", False)
        )
        required_text = " (Required)" if item_type else ""
        questions_summary.append(f"  {i}. {item_title}{required_text}")

    questions_text = (
        "\n".join(questions_summary) if questions_summary else "  No questions found"
    )

    logger.info(f"Successfully retrieved form for {user_google_email}. ID: {form_id}")
    return json.dumps(form)


# get_form_response: overrides upstream
@override_tool(
    annotations={
        "title": "Google Form Response Retriever",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
@handle_http_errors("get_form_response", is_read_only=True, service_type="forms")
@require_google_service("forms", "forms")
async def get_form_response(
    service, user_google_email: str = "@", form_id: str = "", response_id: str = ""
) -> str:
    """
    Get one response from the form.

    Args:
        user_google_email (str): The user's Google email address. Defaults to '@' (applies to all users).
        form_id (str): The ID of the form.
        response_id (str): The ID of the response to retrieve.

    Returns:
        str: JSON with response details including answers and metadata.
    """
    logger.info(
        f"[get_form_response] Invoked. Email: '{user_google_email}', Form ID: {form_id}, Response ID: {response_id}"
    )

    response = await asyncio.to_thread(
        service.forms().responses().get(formId=form_id, responseId=response_id).execute
    )

    response_id = response.get("responseId", "Unknown")
    create_time = response.get("createTime", "Unknown")
    last_submitted_time = response.get("lastSubmittedTime", "Unknown")

    answers = response.get("answers", {})
    answer_details = []
    for question_id, answer_data in answers.items():
        question_response = answer_data.get("textAnswers", {}).get("answers", [])
        if question_response:
            answer_text = ", ".join([ans.get("value", "") for ans in question_response])
            answer_details.append(f"  Question ID {question_id}: {answer_text}")
        else:
            answer_details.append(f"  Question ID {question_id}: No answer provided")

    answers_text = "\n".join(answer_details) if answer_details else "  No answers found"

    logger.info(
        f"Successfully retrieved response for {user_google_email}. Response ID: {response_id}"
    )
    return json.dumps(response)


# list_form_responses: overrides upstream
@override_tool(
    annotations={
        "title": "Google Form Responses Lister",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
@handle_http_errors("list_form_responses", is_read_only=True, service_type="forms")
@require_google_service("forms", "forms")
async def list_form_responses(
    service,
    user_google_email: str = "@",
    form_id: str = "",
    page_size: int = 10,
    page_token: Optional[str] = None,
) -> str:
    """
    List a form's responses.

    Args:
        user_google_email (str): The user's Google email address. Defaults to '@' (applies to all users).
        form_id (str): The ID of the form.
        page_size (int): Maximum number of responses to return. Defaults to 10.
        page_token (Optional[str]): Token for retrieving next page of results.

    Returns:
        str: JSON with list of form responses including pagination token.
    """
    logger.info(
        f"[list_form_responses] Invoked. Email: '{user_google_email}', Form ID: {form_id}"
    )

    params = {"formId": form_id, "pageSize": page_size}
    if page_token:
        params["pageToken"] = page_token

    responses_result = await asyncio.to_thread(
        service.forms().responses().list(**params).execute
    )

    responses = responses_result.get("responses", [])
    next_page_token = responses_result.get("nextPageToken")

    if not responses:
        return f"No responses found for form {form_id} for {user_google_email}."

    logger.info(
        f"Successfully retrieved {len(responses)} responses for {user_google_email}. Form ID: {form_id}"
    )
    return json.dumps(responses_result)
