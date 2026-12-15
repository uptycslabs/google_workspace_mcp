# ruff: noqa: F841  (unused locals carried over verbatim from the Juno tool versions)
"""
Juno flavor overrides for the upstream ``gtasks.tasks_tools`` tools.

Fork-specific (Uptycs). These tools replace the upstream tools of the same name
so the responses match the juno-mcp-proxy schema (raw Google API JSON, default
``user_google_email="@"``). Upstream's module is imported first so all other
tasks tools stay exactly as upstream ships them.

Do not edit ``gtasks/tasks_tools.py`` for Juno behaviour: change this file instead.
"""

import logging
import asyncio
import json
from typing import Any, Dict, Optional

import gtasks.tasks_tools  # noqa: F401  (registers the upstream tools first)
from auth.service_decorator import require_google_service
from core.utils import handle_http_errors
from googleapiclient.errors import HttpError
from gtasks.tasks_tools import (
    LIST_TASKS_MAX_RESULTS_DEFAULT,
    LIST_TASKS_MAX_RESULTS_MAX,
    _adjust_due_max_for_tasks_api,
)
from mcp import Resource
from uptycs_ext.overrides import override_tool

logger = logging.getLogger(__name__)


# list_task_lists: overrides upstream
@override_tool(  # type: ignore
    annotations={
        "title": "Task Lists Retriever",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
@require_google_service("tasks", "tasks_read")  # type: ignore
@handle_http_errors("list_task_lists", service_type="tasks")  # type: ignore
async def list_task_lists(
    service: Resource,
    user_google_email: str = "@",
    max_results: int = 1000,
    page_token: Optional[str] = None,
) -> str:
    """
    List all task lists for the user.

    Args:
        user_google_email (str): The user's Google email address. Defaults to '@' (applies to all users).
        max_results (int): Maximum number of task lists to return (default: 1000, max: 1000).
        page_token (Optional[str]): Token for pagination.

    Returns:
        str: JSON with list of task lists including IDs, titles, and details.
    """
    logger.info(f"[list_task_lists] Invoked. Email: '{user_google_email}'")

    try:
        params: Dict[str, Any] = {}
        if max_results is not None:
            params["maxResults"] = max_results
        if page_token:
            params["pageToken"] = page_token

        result = await asyncio.to_thread(service.tasklists().list(**params).execute)

        task_lists = result.get("items", [])
        next_page_token = result.get("nextPageToken")

        if not task_lists:
            return f"No task lists found for {user_google_email}."

        logger.info(f"Found {len(task_lists)} task lists for {user_google_email}")
        return json.dumps(result)

    except HttpError as error:
        message = f"API error: {error}. You might need to re-authenticate. LLM: Try 'start_google_auth' with the user's email ({user_google_email}) and service_name='Google Tasks'."
        logger.error(message, exc_info=True)
        raise Exception(message)
    except Exception as e:
        message = f"Unexpected error: {e}."
        logger.exception(message)
        raise Exception(message)


# get_task_list: overrides upstream
@override_tool(  # type: ignore
    annotations={
        "title": "Task List Retriever",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
@require_google_service("tasks", "tasks_read")  # type: ignore
@handle_http_errors("get_task_list", service_type="tasks")  # type: ignore
async def get_task_list(
    service: Resource, user_google_email: str = "@", task_list_id: str = ""
) -> str:
    """
    Get details of a specific task list.

    Args:
        user_google_email (str): The user's Google email address. Defaults to '@' (applies to all users).
        task_list_id (str): The ID of the task list to retrieve.

    Returns:
        str: JSON with task list details including title, ID, and last updated time.
    """
    logger.info(
        f"[get_task_list] Invoked. Email: '{user_google_email}', Task List ID: {task_list_id}"
    )

    try:
        task_list = await asyncio.to_thread(
            service.tasklists().get(tasklist=task_list_id).execute
        )

        logger.info(
            f"Retrieved task list '{task_list['title']}' for {user_google_email}"
        )
        return json.dumps(task_list)

    except HttpError as error:
        message = f"API error: {error}. You might need to re-authenticate. LLM: Try 'start_google_auth' with the user's email ({user_google_email}) and service_name='Google Tasks'."
        logger.error(message, exc_info=True)
        raise Exception(message)
    except Exception as e:
        message = f"Unexpected error: {e}."
        logger.exception(message)
        raise Exception(message)


# list_tasks: overrides upstream
@override_tool(  # type: ignore
    annotations={
        "title": "Tasks Lister",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
@require_google_service("tasks", "tasks_read")  # type: ignore
@handle_http_errors("list_tasks", service_type="tasks")  # type: ignore
async def list_tasks(
    service: Resource,
    user_google_email: str = "@",
    task_list_id: str = "",
    max_results: int = LIST_TASKS_MAX_RESULTS_DEFAULT,
    page_token: Optional[str] = None,
    show_completed: bool = True,
    show_deleted: bool = False,
    show_hidden: bool = False,
    show_assigned: bool = False,
    completed_max: Optional[str] = None,
    completed_min: Optional[str] = None,
    due_max: Optional[str] = None,
    due_min: Optional[str] = None,
    updated_min: Optional[str] = None,
) -> str:
    """
    List all tasks in a specific task list.

    Args:
        user_google_email (str): The user's Google email address. Defaults to '@' (applies to all users).
        task_list_id (str): The ID of the task list to retrieve tasks from.
        max_results (int): Maximum number of tasks to return. (default: 20, max: 10000).
        page_token (Optional[str]): Token for pagination.
        show_completed (bool): Whether to include completed tasks (default: True). Note that show_hidden must also be true to show tasks completed in first party clients, such as the web UI and Google's mobile apps.
        show_deleted (bool): Whether to include deleted tasks (default: False).
        show_hidden (bool): Whether to include hidden tasks (default: False).
        show_assigned (bool): Whether to include assigned tasks (default: False).
        completed_max (Optional[str]): Upper bound for completion date (RFC 3339 timestamp).
        completed_min (Optional[str]): Lower bound for completion date (RFC 3339 timestamp).
        due_max (Optional[str]): Upper bound for due date (RFC 3339 timestamp).
        due_min (Optional[str]): Lower bound for due date (RFC 3339 timestamp).
        updated_min (Optional[str]): Lower bound for last modification time (RFC 3339 timestamp).

    Returns:
        str: JSON with list of tasks including status, due dates, and hierarchy.
    """
    logger.info(
        f"[list_tasks] Invoked. Email: '{user_google_email}', Task List ID: {task_list_id}"
    )

    try:
        params: Dict[str, Any] = {"tasklist": task_list_id}
        if max_results is not None:
            params["maxResults"] = max_results
        if page_token:
            params["pageToken"] = page_token
        if show_completed is not None:
            params["showCompleted"] = show_completed
        if show_deleted is not None:
            params["showDeleted"] = show_deleted
        if show_hidden is not None:
            params["showHidden"] = show_hidden
        if show_assigned is not None:
            params["showAssigned"] = show_assigned
        if completed_max:
            params["completedMax"] = completed_max
        if completed_min:
            params["completedMin"] = completed_min
        if due_max:
            adjusted_due_max = _adjust_due_max_for_tasks_api(due_max)
            if adjusted_due_max != due_max:
                logger.info(
                    "[list_tasks] Adjusted due_max from '%s' to '%s' to include due date boundary",
                    due_max,
                    adjusted_due_max,
                )
            params["dueMax"] = adjusted_due_max
        if due_min:
            params["dueMin"] = due_min
        if updated_min:
            params["updatedMin"] = updated_min

        result = await asyncio.to_thread(service.tasks().list(**params).execute)

        tasks = result.get("items", [])
        next_page_token = result.get("nextPageToken")

        # In order to return a sorted and organized list of tasks all at once, we support retrieving more than a single
        # page from the Google tasks API.
        results_remaining = (
            min(max_results, LIST_TASKS_MAX_RESULTS_MAX)
            if max_results
            else LIST_TASKS_MAX_RESULTS_DEFAULT
        )
        results_remaining -= len(tasks)
        while results_remaining > 0 and next_page_token:
            params["pageToken"] = next_page_token
            params["maxResults"] = str(results_remaining)
            result = await asyncio.to_thread(service.tasks().list(**params).execute)
            more_tasks = result.get("items", [])
            next_page_token = result.get("nextPageToken")
            if len(more_tasks) == 0:
                # For some unexpected reason, no more tasks were returned. Break to avoid an infinite loop.
                break
            tasks.extend(more_tasks)
            results_remaining -= len(more_tasks)

        if not tasks:
            return (
                f"No tasks found in task list {task_list_id} for {user_google_email}."
            )

        logger.info(
            f"Found {len(tasks)} tasks in list {task_list_id} for {user_google_email}"
        )
        return json.dumps(
            {
                "task_list_id": task_list_id,
                "count": len(tasks),
                "items": tasks,
                "nextPageToken": next_page_token,
            }
        )

    except HttpError as error:
        message = f"API error: {error}. You might need to re-authenticate. LLM: Try 'start_google_auth' with the user's email ({user_google_email}) and service_name='Google Tasks'."
        logger.error(message, exc_info=True)
        raise Exception(message)
    except Exception as e:
        message = f"Unexpected error: {e}."
        logger.exception(message)
        raise Exception(message)


# get_task: overrides upstream
@override_tool(  # type: ignore
    annotations={
        "title": "Task Retriever",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
@require_google_service("tasks", "tasks_read")  # type: ignore
@handle_http_errors("get_task", service_type="tasks")  # type: ignore
async def get_task(
    service: Resource,
    user_google_email: str = "@",
    task_list_id: str = "",
    task_id: str = "",
) -> str:
    """
    Get details of a specific task.

    Args:
        user_google_email (str): The user's Google email address. Defaults to '@' (applies to all users).
        task_list_id (str): The ID of the task list containing the task.
        task_id (str): The ID of the task to retrieve.

    Returns:
        str: JSON with task details including title, notes, status, due date, and links.
    """
    logger.info(
        f"[get_task] Invoked. Email: '{user_google_email}', Task List ID: {task_list_id}, Task ID: {task_id}"
    )

    try:
        task = await asyncio.to_thread(
            service.tasks().get(tasklist=task_list_id, task=task_id).execute
        )

        logger.info(
            f"Retrieved task '{task.get('title', 'Untitled')}' for {user_google_email}"
        )
        return json.dumps(task)

    except HttpError as error:
        message = f"API error: {error}. You might need to re-authenticate. LLM: Try 'start_google_auth' with the user's email ({user_google_email}) and service_name='Google Tasks'."
        logger.error(message, exc_info=True)
        raise Exception(message)
    except Exception as e:
        message = f"Unexpected error: {e}."
        logger.exception(message)
        raise Exception(message)
