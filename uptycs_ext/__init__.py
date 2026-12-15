"""Uptycs fork extensions for google_workspace_mcp.

Everything fork-specific lives here (plus ``gadmin/``), so upstream files stay
identical to upstream and syncs merge cleanly. Upstream entrypoints carry a
single hook each:

* ``main.py``: ``uptycs_ext.install_into_main(sys.modules[__name__])``
* ``fastmcp_server.py``: ``uptycs_ext.install_into_fastmcp_server(all_services)``

What gets installed:

* ``admin`` service: Google Admin Reports (audit log) tools from ``gadmin/``,
  its scope, service config and permission levels.
* Direct access token mode (``GOOGLE_OAUTH_ACCESS_TOKEN``): see ``direct_token``.
* Juno flavor tool overrides: see ``uptycs_ext/tools``.

See ``uptycs_ext/README.md`` for the upstream sync procedure.
"""

import logging
from importlib import import_module
from typing import List

logger = logging.getLogger(__name__)

ADMIN_REPORTS_READ_ONLY_SCOPE = (
    "https://www.googleapis.com/auth/admin.reports.audit.readonly"
)
ADMIN_SCOPES = [ADMIN_REPORTS_READ_ONLY_SCOPE]

# Fork-only services: service name -> tool module.
EXTRA_SERVICE_MODULES = {"admin": "gadmin.admin_tools"}
EXTRA_SERVICE_ICONS = {"admin": "🔒"}

# Upstream services whose tools get Juno flavor overrides. The override module
# imports the upstream module itself, so it replaces it in the import map.
JUNO_OVERRIDE_MODULES = {
    "gmail": "uptycs_ext.tools.gmail",
    "drive": "uptycs_ext.tools.drive",
    "calendar": "uptycs_ext.tools.calendar",
    "docs": "uptycs_ext.tools.docs",
    "sheets": "uptycs_ext.tools.sheets",
    "chat": "uptycs_ext.tools.chat",
    "forms": "uptycs_ext.tools.forms",
    "slides": "uptycs_ext.tools.slides",
    "tasks": "uptycs_ext.tools.tasks",
    "search": "uptycs_ext.tools.search",
}

_installed = False


def install() -> None:
    """Register fork services/scopes and auth hooks in upstream registries.

    Must run before any tool module is imported. Idempotent.
    """
    global _installed
    if _installed:
        return

    import auth.scopes as scopes
    import auth.service_decorator as service_decorator
    import auth.permissions as permissions
    from auth.scopes import has_required_scopes  # noqa: F401  (fail fast on rename)

    scopes.ADMIN_REPORTS_READ_ONLY_SCOPE = ADMIN_REPORTS_READ_ONLY_SCOPE
    scopes.ADMIN_SCOPES = ADMIN_SCOPES
    scopes.TOOL_SCOPES_MAP["admin"] = ADMIN_SCOPES
    scopes.TOOL_READONLY_SCOPES_MAP["admin"] = ADMIN_SCOPES

    service_decorator.SERVICE_CONFIGS["admin"] = {
        "service": "admin",
        "version": "reports_v1",
    }
    service_decorator.SCOPE_GROUPS["admin_reports_read"] = ADMIN_REPORTS_READ_ONLY_SCOPE

    permissions.SERVICE_PERMISSION_LEVELS.setdefault(
        "admin", [("readonly", ADMIN_SCOPES)]
    )

    from uptycs_ext import direct_token

    direct_token.install()

    _installed = True
    logger.debug("Uptycs fork extensions installed")


def install_into_main(main_module) -> None:
    """Hook for ``main.py``: add fork services and route Juno overrides."""
    install()
    service_modules = main_module.SERVICE_MODULES
    for service, module in JUNO_OVERRIDE_MODULES.items():
        if service not in service_modules:
            raise RuntimeError(
                f"uptycs_ext: upstream no longer defines service '{service}'; "
                "update JUNO_OVERRIDE_MODULES"
            )
        service_modules[service] = module
    service_modules.update(EXTRA_SERVICE_MODULES)
    main_module.VALID_SERVICES = frozenset(service_modules)
    main_module.SERVICE_ICONS.update(EXTRA_SERVICE_ICONS)


def install_into_fastmcp_server(all_services: List[str]) -> None:
    """Hook for ``fastmcp_server.py``: load overrides and fork services.

    Called after upstream tool modules are imported and before tool filtering.
    """
    install()
    from auth.scopes import set_enabled_tools

    for module in JUNO_OVERRIDE_MODULES.values():
        import_module(module)
    for service, module in EXTRA_SERVICE_MODULES.items():
        import_module(module)
        if service not in all_services:
            all_services.append(service)
    set_enabled_tools(all_services)
