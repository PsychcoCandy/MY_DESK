"""Shared UI styling and theme helpers for MY DESK."""

from app.ui.styles import (
    build_app_palette,
    build_app_stylesheet,
    build_table_stylesheet,
)
from app.ui.theme import (
    DARK_THEME,
    DEFAULT_THEME_MODE,
    LIGHT_THEME,
    THEME_MODES,
    THEME_TOKENS_BY_NAME,
    ThemeManager,
    ThemeTokens,
    apply_theme,
    detect_system_color_scheme,
    get_theme,
    get_theme_manager,
    get_theme_tokens,
    normalize_theme_mode,
    resolve_theme_mode,
)

__all__ = [
    "DARK_THEME",
    "DEFAULT_THEME_MODE",
    "LIGHT_THEME",
    "THEME_MODES",
    "THEME_TOKENS_BY_NAME",
    "ThemeManager",
    "ThemeTokens",
    "apply_theme",
    "build_app_palette",
    "build_app_stylesheet",
    "build_table_stylesheet",
    "detect_system_color_scheme",
    "get_theme",
    "get_theme_manager",
    "get_theme_tokens",
    "normalize_theme_mode",
    "resolve_theme_mode",
]
