"""Direct access token mode (``GOOGLE_OAUTH_ACCESS_TOKEN``).

Fork-specific (Uptycs). When ``GOOGLE_OAUTH_ACCESS_TOKEN`` is set, authentication
is handled externally (e.g. by the Juno proxy): every credential lookup returns
credentials built from that token, and the server never starts its own OAuth
flow or binds the OAuth callback server.

Installed by patching ``auth.google_auth.get_credentials`` and
``auth.oauth_callback_server.ensure_stdio_oauth_callback_available`` at startup,
so the upstream files stay untouched. ``install()`` fails loudly if upstream
renames either function.
"""

import functools
import logging
import os
from datetime import datetime, timedelta
from typing import Optional, Sequence, Tuple

from google.oauth2.credentials import Credentials

logger = logging.getLogger(__name__)

ACCESS_TOKEN_ENV = "GOOGLE_OAUTH_ACCESS_TOKEN"

_installed = False


def get_direct_access_token() -> Optional[str]:
    return os.getenv(ACCESS_TOKEN_ENV) or None


def is_direct_access_token_mode() -> bool:
    """True when a direct access token is supplied via GOOGLE_OAUTH_ACCESS_TOKEN."""
    return get_direct_access_token() is not None


def build_direct_credentials(
    token: str, required_scopes: Optional[Sequence[str]] = None
) -> Credentials:
    """Build credentials from an externally managed access token.

    There is no refresh token. google-auth still tries to refresh on 401s
    (e.g. insufficient permissions), so a refresh handler returns the same token
    with an arbitrary expiry instead of failing; the token provider is expected
    to handle real refreshes.
    """

    def refresh_handler(request, scopes) -> Tuple[str, datetime]:
        return token, datetime.now() + timedelta(hours=1)

    return Credentials(
        token=token,
        scopes=list(required_scopes) if required_scopes else None,
        refresh_token=None,
        enable_reauth_refresh=False,
        refresh_handler=refresh_handler,
    )


def install() -> None:
    """Patch the upstream auth hooks. Safe to call more than once."""
    global _installed
    if _installed:
        return

    import auth.google_auth as google_auth
    import auth.oauth_callback_server as oauth_callback_server

    original_get_credentials = google_auth.get_credentials
    original_ensure_callback = (
        oauth_callback_server.ensure_stdio_oauth_callback_available
    )

    @functools.wraps(original_get_credentials)
    def get_credentials(*args, **kwargs):
        token = get_direct_access_token()
        if token is None:
            return original_get_credentials(*args, **kwargs)
        logger.info(
            "[get_credentials] Using direct access token from %s", ACCESS_TOKEN_ENV
        )
        credentials = build_direct_credentials(token, kwargs.get("required_scopes"))
        if not credentials.valid:
            logger.warning("[get_credentials] Direct access token is not valid.")
        return credentials

    @functools.wraps(original_ensure_callback)
    def ensure_stdio_oauth_callback_available(*args, **kwargs):
        if is_direct_access_token_mode():
            # Upstream turns this into GoogleAuthenticationError before any
            # auth flow starts, so no callback server is bound.
            return (
                False,
                f"the access token provided via {ACCESS_TOKEN_ENV} is missing or "
                "invalid. Refresh the token externally and retry; the internal "
                "OAuth flow is disabled in this mode",
            )
        return original_ensure_callback(*args, **kwargs)

    google_auth.get_credentials = get_credentials
    oauth_callback_server.ensure_stdio_oauth_callback_available = (
        ensure_stdio_oauth_callback_available
    )
    _installed = True
