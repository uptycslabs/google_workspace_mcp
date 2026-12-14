# ruff: noqa: F841  (unused locals carried over verbatim from the Juno tool versions)
"""
Juno flavor overrides for the upstream ``gsheets.sheets_tools`` tools.

Fork-specific (Uptycs). These tools replace the upstream tools of the same name
so the responses match the juno-mcp-proxy schema (raw Google API JSON, default
``user_google_email="@"``). Upstream's module is imported first so all other
sheets tools stay exactly as upstream ships them.

Do not edit ``gsheets/sheets_tools.py`` for Juno behaviour: change this file instead.
"""

import logging
import asyncio
import json

import gsheets.sheets_tools  # noqa: F401  (registers the upstream tools first)
from auth.service_decorator import require_google_service
from core.utils import handle_http_errors
from gsheets.sheets_helpers import _format_conditional_rules_section
from uptycs_ext.tools._sheets_helpers import _flatten_sheet_values
from uptycs_ext.overrides import override_tool

logger = logging.getLogger(__name__)


# list_spreadsheets: overrides upstream
@override_tool(
    annotations={
        "title": "Spreadsheets Lister",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
@handle_http_errors("list_spreadsheets", is_read_only=True, service_type="sheets")
@require_google_service("drive", "drive_read")
async def list_spreadsheets(
    service,
    user_google_email: str = "@",
    max_results: int = 25,
) -> str:
    """
    Lists spreadsheets from Google Drive that the user has access to.

    Args:
        user_google_email (str): The user's Google email address. Defaults to '@' (applies to all users).
        max_results (int): Maximum number of spreadsheets to return. Defaults to 25.

    Returns:
        str: JSON with list of spreadsheets including IDs, names, and modification times.
    """
    logger.info(f"[list_spreadsheets] Invoked. Email: '{user_google_email}'")

    files_response = await asyncio.to_thread(
        service.files()
        .list(
            q="mimeType='application/vnd.google-apps.spreadsheet'",
            pageSize=max_results,
            fields="files(id,name,modifiedTime,webViewLink)",
            orderBy="modifiedTime desc",
            supportsAllDrives=True,
            includeItemsFromAllDrives=True,
        )
        .execute
    )

    files = files_response.get("files", [])
    if not files:
        return f"No spreadsheets found for {user_google_email}."

    logger.info(
        f"Successfully listed {len(files)} spreadsheets for {user_google_email}."
    )
    return json.dumps(files_response)


# get_spreadsheet_info: overrides upstream
@override_tool(
    annotations={
        "title": "Spreadsheet Info Retriever",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
@handle_http_errors("get_spreadsheet_info", is_read_only=True, service_type="sheets")
@require_google_service("sheets", "sheets_read")
async def get_spreadsheet_info(
    service,
    user_google_email: str = "@",
    spreadsheet_id: str = "",
) -> str:
    """
    Gets information about a specific spreadsheet including its sheets.

    Args:
        user_google_email (str): The user's Google email address. Defaults to '@' (applies to all users).
        spreadsheet_id (str): The ID of the spreadsheet to get info for. Required.

    Returns:
        str: JSON with spreadsheet metadata including title, locale, and sheets list.
    """
    logger.info(
        f"[get_spreadsheet_info] Invoked. Email: '{user_google_email}', Spreadsheet ID: {spreadsheet_id}"
    )

    spreadsheet = await asyncio.to_thread(
        service.spreadsheets()
        .get(
            spreadsheetId=spreadsheet_id,
            fields="spreadsheetId,properties(title,locale),sheets(properties(title,sheetId,gridProperties(rowCount,columnCount)),conditionalFormats)",
        )
        .execute
    )

    properties = spreadsheet.get("properties", {})
    title = properties.get("title", "Unknown")
    locale = properties.get("locale", "Unknown")
    sheets = spreadsheet.get("sheets", [])

    sheet_titles = {}
    for sheet in sheets:
        sheet_props = sheet.get("properties", {})
        sid = sheet_props.get("sheetId")
        if sid is not None:
            sheet_titles[sid] = sheet_props.get("title", f"Sheet {sid}")

    sheets_info = []
    for sheet in sheets:
        sheet_props = sheet.get("properties", {})
        sheet_name = sheet_props.get("title", "Unknown")
        sheet_id = sheet_props.get("sheetId", "Unknown")
        grid_props = sheet_props.get("gridProperties", {})
        rows = grid_props.get("rowCount", "Unknown")
        cols = grid_props.get("columnCount", "Unknown")
        rules = sheet.get("conditionalFormats", []) or []

        sheets_info.append(
            f'  - "{sheet_name}" (ID: {sheet_id}) | Size: {rows}x{cols} | Conditional formats: {len(rules)}'
        )
        if rules:
            sheets_info.append(
                _format_conditional_rules_section(
                    sheet_name, rules, sheet_titles, indent="    "
                )
            )

    logger.info(
        f"Successfully retrieved info for spreadsheet {spreadsheet_id} for {user_google_email}."
    )
    return json.dumps(spreadsheet)


# read_sheet_values: overrides upstream
@override_tool(
    annotations={
        "title": "Sheet Values Reader",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
@handle_http_errors("read_sheet_values", is_read_only=True, service_type="sheets")
@require_google_service("sheets", "sheets_read")
async def read_sheet_values(
    service,
    user_google_email: str = "@",
    spreadsheet_id: str = "",
    range_name: str = "A1:Z1000",
) -> str:
    """
    Reads values from a specific range in a Google Sheet.

    Args:
        user_google_email (str): The user's Google email address. Defaults to '@' (applies to all users).
        spreadsheet_id (str): The ID of the spreadsheet. Required.
        range_name (str): The range to read (e.g., "Sheet1!A1:D10", "A1:D10"). Defaults to "A1:Z1000".

    Returns:
        str: JSON with the values from the specified range.
    """
    logger.info(
        f"[read_sheet_values] Invoked. Email: '{user_google_email}', Spreadsheet: {spreadsheet_id}, Range: {range_name}"
    )

    result = await asyncio.to_thread(
        service.spreadsheets()
        .values()
        .get(spreadsheetId=spreadsheet_id, range=range_name)
        .execute
    )

    values = result.get("values", [])
    if not values:
        return f"No data found in range '{range_name}' for {user_google_email}."

    rows = _flatten_sheet_values(values)

    logger.info(f"Successfully read {len(values)} rows for {user_google_email}.")
    return json.dumps(
        {
            "spreadsheetId": spreadsheet_id,
            "range": result.get("range", range_name),
            "rows": rows,
        }
    )
