"""Single source of truth for the Spektral Nabız visual theme.

The previous version injected a second, conflicting dark theme before the
premium theme. Keep this compatibility module so existing imports continue
working, but delegate all styling to premium_theme.
"""
from __future__ import annotations


def apply_theme() -> None:
    from premium_theme import apply_premium_theme

    apply_premium_theme()
