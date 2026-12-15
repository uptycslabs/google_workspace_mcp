"""Juno flavor tool overrides, one module per upstream service.

Each module imports its upstream service module first, then re-registers the
Juno versions of selected tools under the same names (see ``overrides.py``).
"""
