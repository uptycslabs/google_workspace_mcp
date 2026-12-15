# Uptycs fork extensions

All Uptycs-specific behaviour lives outside upstream's files, so syncing from
`taylorwilsdon/google_workspace_mcp` merges without conflicts.

## Where the fork code lives

| Feature | Location |
|---|---|
| Admin Reports (audit log) tools, `admin` service | `gadmin/` + registration in `uptycs_ext/__init__.py` |
| Direct access token mode (`GOOGLE_OAUTH_ACCESS_TOKEN`) | `uptycs_ext/direct_token.py` |
| Juno flavor tools (raw JSON responses, `user_google_email="@"`, header-keyed sheet rows) | `uptycs_ext/tools/<service>.py` |
| Fork tests | `tests/uptycs_ext/` |
| `tmp/` scratch dir ignore | `tmp/.gitignore` |

The only edits to upstream files are one hook line each:

- `main.py` (just above `if __name__ == "__main__":`)
  `__import__("uptycs_ext").install_into_main(sys.modules[__name__])`
- `fastmcp_server.py` (after `set_enabled_tool_names(None)`)
  `__import__("uptycs_ext").install_into_fastmcp_server(all_services)`

## How it works

- `install()` adds the `admin` service to upstream's registries (`TOOL_SCOPES_MAP`,
  `TOOL_READONLY_SCOPES_MAP`, `SERVICE_CONFIGS`, `SCOPE_GROUPS`,
  `SERVICE_PERMISSION_LEVELS`). It also wraps `auth.google_auth.get_credentials`
  and `auth.oauth_callback_server.ensure_stdio_oauth_callback_available` for
  direct token mode.
- `install_into_main()` points each service in `main.SERVICE_MODULES` at its
  `uptycs_ext.tools.<service>` module and adds `admin`.
- Each `uptycs_ext/tools/<service>.py` imports the upstream module first, so all
  upstream tools register. It then uses `@override_tool(...)` to replace the
  listed tools by name. Every other tool stays exactly as upstream ships it.
  Tools upstream has removed (`search_custom_siterestrict`, `get_page`,
  `get_page_thumbnail`) are re-added as fork-only tools.

## Syncing upstream

```bash
git fetch upstream
git checkout -b sync-upstream-YYYYMMDD
git merge upstream/main
uv run pytest tests -m "not integration"   # tests/uptycs_ext guards the hooks
```

If something conflicts, it should only be one of the two hook lines: keep
upstream's version and re-add the hook line. Never put fork logic back into
upstream files.

After a sync, check whether upstream changed a helper used by
`uptycs_ext/tools/*` or a function patched by `uptycs_ext`. Most such changes
fail at startup with an `ImportError` or `RuntimeError`, or show up as a test
failure in `tests/uptycs_ext`.

## Changing Juno behaviour

Edit `uptycs_ext/tools/<service>.py`, never `g<service>/*_tools.py`. To override
another upstream tool, copy it into the matching overlay module, change
`@server.tool(` to `@override_tool(`, and make your changes there.
