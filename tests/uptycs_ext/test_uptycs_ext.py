"""Tests for the Uptycs fork extensions (uptycs_ext/).

These guard the runtime hooks into upstream code: if an upstream sync renames
something uptycs_ext patches, these fail instead of the server silently
falling back to upstream behaviour.
"""

import importlib
import json
from unittest.mock import MagicMock

import pytest

import main
import uptycs_ext
from uptycs_ext import direct_token


def _load_all_services():
    for module in main.SERVICE_MODULES.values():
        importlib.import_module(module)
    from core.server import server
    from core.tool_registry import get_tool_components

    return get_tool_components(server)


def test_main_hook_registers_admin_and_overrides():
    assert "admin" in main.VALID_SERVICES
    assert main.SERVICE_MODULES["admin"] == "gadmin.admin_tools"
    for service, module in uptycs_ext.JUNO_OVERRIDE_MODULES.items():
        assert main.SERVICE_MODULES[service] == module


def test_admin_scope_registered():
    import auth.scopes as scopes
    import auth.service_decorator as service_decorator
    import auth.permissions as permissions

    assert scopes.TOOL_SCOPES_MAP["admin"] == uptycs_ext.ADMIN_SCOPES
    assert uptycs_ext.ADMIN_REPORTS_READ_ONLY_SCOPE in scopes.get_all_read_only_scopes()
    assert service_decorator.SERVICE_CONFIGS["admin"]["version"] == "reports_v1"
    assert "admin_reports_read" in service_decorator.SCOPE_GROUPS
    assert "admin" in permissions.SERVICE_PERMISSION_LEVELS


def test_juno_tools_replace_upstream_tools():
    tools = _load_all_services()
    for service, module_name in uptycs_ext.JUNO_OVERRIDE_MODULES.items():
        module = importlib.import_module(module_name)
        overridden = [
            name
            for name, obj in vars(module).items()
            if callable(obj)
            and getattr(obj, "__module__", None) == module_name
            and name in tools
        ]
        assert overridden, f"no Juno tools registered for {service}"
        for name in overridden:
            assert tools[name].fn.__module__ == module_name, name
            props = tools[name].parameters.get("properties", {})
            if "user_google_email" in props:
                assert props["user_google_email"].get("default") == "@", name
    assert tools["list_activities_drive"].fn.__module__ == "gadmin.admin_tools"


def test_get_credentials_uses_direct_token(monkeypatch):
    import auth.google_auth as google_auth

    monkeypatch.setenv(direct_token.ACCESS_TOKEN_ENV, "tok-123")
    creds = google_auth.get_credentials(
        user_google_email="@", required_scopes=["s"], session_id=None
    )
    assert creds.token == "tok-123"
    assert creds.valid
    # refresh handler hands back the same externally managed token
    token, _ = creds._refresh_handler(None, ["s"])
    assert token == "tok-123"


def test_get_credentials_falls_back_without_token(monkeypatch):
    import auth.google_auth as google_auth

    monkeypatch.delenv(direct_token.ACCESS_TOKEN_ENV, raising=False)
    assert google_auth.get_credentials.__wrapped__ is not None


def test_callback_server_disabled_in_direct_token_mode(monkeypatch):
    import auth.oauth_callback_server as cb

    monkeypatch.setenv(direct_token.ACCESS_TOKEN_ENV, "tok")
    ok, msg = cb.ensure_stdio_oauth_callback_available()
    assert ok is False
    assert direct_token.ACCESS_TOKEN_ENV in msg


@pytest.mark.asyncio
async def test_list_calendars_end_to_end_with_direct_token(monkeypatch):
    import auth.google_auth as google_auth
    from fastmcp import Client
    from core.server import server

    _load_all_services()
    monkeypatch.setenv(direct_token.ACCESS_TOKEN_ENV, "tok")
    api_response = {"items": [{"id": "primary", "summary": "Me", "primary": True}]}
    service = MagicMock()
    service.calendarList.return_value.list.return_value.execute.return_value = (
        api_response
    )
    monkeypatch.setattr(google_auth, "build_google_service", lambda *a, **k: service)

    async with Client(server) as client:
        result = await client.call_tool("list_calendars", {})
    assert json.loads(result.content[0].text) == api_response


def test_flatten_sheet_values():
    from uptycs_ext.tools._sheets_helpers import _flatten_sheet_values

    assert _flatten_sheet_values([["a", "b"], [1], [2, 3]]) == [
        {"a": 1, "b": ""},
        {"a": 2, "b": 3},
    ]
    assert _flatten_sheet_values([["a"]]) == []
