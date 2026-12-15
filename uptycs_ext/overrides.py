"""Helper for replacing an upstream MCP tool with a fork-specific implementation."""

import logging
from typing import Any, Callable

logger = logging.getLogger(__name__)


def override_tool(*tool_args: Any, **tool_kwargs: Any) -> Callable:
    """Drop-in replacement for ``@server.tool(...)`` that replaces any tool
    already registered under the same name.

    The upstream tool module must be imported before the decorated function is
    defined (each ``uptycs_ext.tools.*`` module imports its upstream module first).
    A name upstream no longer ships is simply added as a fork-only tool.
    """
    from core.server import server

    def decorator(func: Callable) -> Callable:
        name = tool_kwargs.get("name") or func.__name__
        try:
            server.local_provider.remove_tool(name)
            logger.debug("Overriding upstream tool '%s' with Juno flavor", name)
        except KeyError:
            logger.debug("Registering fork-only tool '%s'", name)
        return server.tool(*tool_args, **tool_kwargs)(func)

    return decorator
