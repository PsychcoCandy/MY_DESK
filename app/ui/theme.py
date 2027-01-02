"""Warm Sand theme system for MY DESK (light, dark, and system modes)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import sys
from typing import Any

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QGuiApplication

from app.modules.settings.settings_service import get_setting, save_setting

THEME_MODES = ("light", "dark", "system")
DEFAULT_THEME_MODE = "dark"


@dataclass(frozen=True)
class ThemeTokens:
    """Immutable collection of design tokens for a resolved theme."""

    name: str
    is_dark: bool

    # Canvas & surfaces
    bg: str
    bg_subtle: str
    surface: str
    surface_alt: str
    surface_hover: str

    # Sidebar
    sidebar_bg: str
    sidebar_border: str
    sidebar_hover: str
    sidebar_active_bg: str
    sidebar_text: str
    sidebar_text_active: str
    sidebar_icon: str
    sidebar_icon_active: str

    # Borders
    border: str
    border_strong: str

    # Typography colors
    text_primary: str
    text_secondary: str
    text_muted: str

    # Accent (Warm Sand terracotta)
    accent: str
    accent_button_bg: str
    accent_hover: str
    accent_pressed: str
    accent_soft: str
    accent_soft_pressed: str
    accent_soft_text: str
    accent_text: str

    # Semantic status colors
    good: str
    good_soft: str
    warn: str
    warn_soft: str
    bad: str
    bad_soft: str
    info: str
    info_soft: str

    # Controls & tables
    input_bg: str
    input_border: str
    input_focus: str
    button_secondary_bg: str
    button_secondary_hover: str
    button_secondary_text: str
    success_button_bg: str
    success_button_hover: str
    danger_button_bg: str
    danger_button_hover: str
    status_button_text: str
    table_header_bg: str
    table_header_text: str
    table_alt_bg: str
    table_grid: str
    selection_bg: str
    selection_text: str
    scrollbar_bg: str
    scrollbar_handle: str

    # Charts
    chart_bg: str
    chart_plot_bg: str
    chart_grid: str
    chart_text: str

    # Typography & radii
    font_serif: str
    font_sans: str
    radius_card: int
    radius_inner: int
    radius_control: int

    def __getitem__(self, key: str) -> Any:
        try:
            return getattr(self, key)
        except AttributeError as error:
            raise KeyError(key) from error

    def __contains__(self, key: object) -> bool:
        return isinstance(key, str) and hasattr(self, key)

    def get(self, key: str, default: Any = None) -> Any:
        """Return a token value by name, or default if not defined."""
        return getattr(self, key, default)

    def to_dict(self) -> dict[str, Any]:
        """Return all theme tokens as a plain dictionary."""
        return asdict(self)


LIGHT_THEME = ThemeTokens(
    name="light",
    is_dark=False,
    bg="#F6F1E9",
    bg_subtle="#EFE8DC",
    surface="#FFFFFF",
    surface_alt="#FAF7F2",
    surface_hover="#F2ECE1",
    sidebar_bg="#EFE8DC",
    sidebar_border="#E2D9CB",
    sidebar_hover="#E5DDD0",
    sidebar_active_bg="#E9E7FB",
    sidebar_text="#5C5349",
    sidebar_text_active="#4338CA",
    sidebar_icon="#6D6257",
    sidebar_icon_active="#4338CA",
    border="#E4DDD2",
    border_strong="#CFC4B4",
    text_primary="#231F1B",
    text_secondary="#5C5349",
    text_muted="#786E63",
    accent="#4338CA",
    accent_button_bg="#4338CA",
    accent_hover="#3730A3",
    accent_pressed="#312E81",
    accent_soft="#E9E7FB",
    accent_soft_pressed="#D7D3F8",
    accent_soft_text="#4338CA",
    accent_text="#FFFFFF",
    good="#166534",
    good_soft="#E6F4EC",
    warn="#A16207",
    warn_soft="#FDF2DF",
    bad="#B42318",
    bad_soft="#FCEAE8",
    info="#2B6CB0",
    info_soft="#EBF3FC",
    input_bg="#FFFFFF",
    input_border="#CFC4B4",
    input_focus="#4338CA",
    button_secondary_bg="#EDE5D8",
    button_secondary_hover="#E2D7C5",
    button_secondary_text="#231F1B",
    success_button_bg="#166534",
    success_button_hover="#14532D",
    danger_button_bg="#B42318",
    danger_button_hover="#911D13",
    status_button_text="#FFFFFF",
    table_header_bg="#F3EDE3",
    table_header_text="#231F1B",
    table_alt_bg="#FAF7F2",
    table_grid="#E4DDD2",
    selection_bg="#4338CA",
    selection_text="#FFFFFF",
    scrollbar_bg="#EFE8DC",
    scrollbar_handle="#C9BFAE",
    chart_bg="#FFFFFF",
    chart_plot_bg="#FAF7F2",
    chart_grid="#E4DDD2",
    chart_text="#5C5349",
    font_serif="Georgia",
    font_sans="Segoe UI",
    radius_card=18,
    radius_inner=12,
    radius_control=8,
)


DARK_THEME = ThemeTokens(
    name="dark",
    is_dark=True,
    bg="#161412",
    bg_subtle="#1D1A17",
    surface="#211E1B",
    surface_alt="#292521",
    surface_hover="#302B26",
    sidebar_bg="#1B1815",
    sidebar_border="#2E2924",
    sidebar_hover="#26221E",
    sidebar_active_bg="#2B2A55",
    sidebar_text="#BFB4A8",
    sidebar_text_active="#A5B4FC",
    sidebar_icon="#AFA396",
    sidebar_icon_active="#A5B4FC",
    border="#332E29",
    border_strong="#4A423B",
    text_primary="#F5EFE6",
    text_secondary="#C9BEB2",
    text_muted="#9D9185",
    accent="#A5B4FC",
    accent_button_bg="#818CF8",
    accent_hover="#939DFB",
    accent_pressed="#6E78F5",
    accent_soft="#2B2A55",
    accent_soft_pressed="#222146",
    accent_soft_text="#A5B4FC",
    accent_text="#14123A",
    good="#86EFAC",
    good_soft="#1B3226",
    warn="#FCD34D",
    warn_soft="#362A16",
    bad="#FCA5A5",
    bad_soft="#3A201E",
    info="#73A9E8",
    info_soft="#1D2C3D",
    input_bg="#1A1715",
    input_border="#443D36",
    input_focus="#A5B4FC",
    button_secondary_bg="#2D2823",
    button_secondary_hover="#38322C",
    button_secondary_text="#F5EFE6",
    success_button_bg="#166534",
    success_button_hover="#15803D",
    danger_button_bg="#B42318",
    danger_button_hover="#991B1B",
    status_button_text="#FFFFFF",
    table_header_bg="#292521",
    table_header_text="#F5EFE6",
    table_alt_bg="#26221E",
    table_grid="#332E29",
    selection_bg="#818CF8",
    selection_text="#14123A",
    scrollbar_bg="#1B1815",
    scrollbar_handle="#474039",
    chart_bg="#211E1B",
    chart_plot_bg="#292521",
    chart_grid="#3D3630",
    chart_text="#C9BEB2",
    font_serif="Georgia",
    font_sans="Segoe UI",
    radius_card=18,
    radius_inner=12,
    radius_control=8,
)

THEME_TOKENS_BY_NAME: dict[str, ThemeTokens] = {
    "light": LIGHT_THEME,
    "dark": DARK_THEME,
}


def normalize_theme_mode(
    mode: str | None,
    fallback: str = DEFAULT_THEME_MODE,
) -> str:
    """Normalize an appearance setting value to light, dark, or system."""
    if isinstance(mode, str):
        cleaned = mode.strip().lower()
        if cleaned in THEME_MODES:
            return cleaned
    return fallback


def _detect_windows_theme() -> str | None:
    """Read the Windows light/dark app preference from the registry."""
    if sys.platform != "win32":
        return None

    try:
        import winreg

        key_path = (
            r"Software\Microsoft\Windows\CurrentVersion"
            r"\Themes\Personalize"
        )
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return "light" if int(value) != 0 else "dark"
    except OSError:
        return None


def detect_system_color_scheme() -> str:
    """Detect whether the host OS currently uses light or dark mode."""
    app = QGuiApplication.instance()
    if app is not None:
        scheme = app.styleHints().colorScheme()
        if scheme == Qt.ColorScheme.Dark:
            return "dark"
        if scheme == Qt.ColorScheme.Light:
            return "light"

    windows_scheme = _detect_windows_theme()
    if windows_scheme in ("light", "dark"):
        return windows_scheme

    return "light"


def resolve_theme_mode(
    mode: str,
    system_scheme: str | None = None,
) -> str:
    """Resolve light, dark, or system into a concrete theme name."""
    if not isinstance(mode, str):
        raise ValueError("Theme mode must be 'light', 'dark', or 'system'.")

    cleaned = mode.strip().lower()
    if cleaned not in THEME_MODES:
        raise ValueError("Theme mode must be 'light', 'dark', or 'system'.")

    if cleaned == "system":
        if system_scheme is not None:
            resolved = system_scheme.strip().lower()
            if resolved not in ("light", "dark"):
                raise ValueError("System scheme must be 'light' or 'dark'.")
            return resolved
        return detect_system_color_scheme()

    return cleaned


def get_theme_tokens(
    mode: str | None = None,
    system_scheme: str | None = None,
) -> ThemeTokens:
    """Return ThemeTokens for a mode, or the active app theme if omitted."""
    if mode is None:
        return get_theme_manager().current_theme

    resolved_name = resolve_theme_mode(mode, system_scheme=system_scheme)
    return THEME_TOKENS_BY_NAME[resolved_name]


class ThemeManager(QObject):
    """Centralized manager for Warm Sand theme state and live updates."""

    mode_changed = Signal(str)
    theme_changed = Signal(object)

    def __init__(self, initial_mode: str = DEFAULT_THEME_MODE):
        super().__init__()
        self._mode = normalize_theme_mode(initial_mode)
        resolved = resolve_theme_mode(self._mode)
        self._current_theme = THEME_TOKENS_BY_NAME[resolved]
        self._connected_hints_id: int | None = None

    @property
    def mode(self) -> str:
        """Configured appearance preference ('light', 'dark', or 'system')."""
        return self._mode

    @property
    def current_theme(self) -> ThemeTokens:
        """Active resolved ThemeTokens ('light' or 'dark')."""
        return self._current_theme

    def _ensure_system_listener(self) -> None:
        app = QGuiApplication.instance()
        if app is None:
            return

        hints = app.styleHints()
        hints_id = id(hints)
        if self._connected_hints_id == hints_id:
            return

        hints.colorSchemeChanged.connect(self._on_system_color_scheme_changed)
        self._connected_hints_id = hints_id

    def _on_system_color_scheme_changed(
        self,
        color_scheme: Qt.ColorScheme,
    ) -> None:
        if self._mode != "system":
            return

        system_name = (
            "dark" if color_scheme == Qt.ColorScheme.Dark else "light"
        )
        resolved = resolve_theme_mode("system", system_scheme=system_name)
        new_theme = THEME_TOKENS_BY_NAME[resolved]
        if new_theme == self._current_theme:
            return

        self._current_theme = new_theme
        self._apply_to_qapplication(new_theme)
        self.theme_changed.emit(new_theme)

    def _apply_to_qapplication(self, theme: ThemeTokens) -> None:
        from PySide6.QtWidgets import QApplication
        from app.ui.styles import build_app_palette, build_app_stylesheet

        app = QApplication.instance()
        if isinstance(app, QApplication):
            app.setPalette(build_app_palette(theme))
            app.setStyleSheet(build_app_stylesheet(theme))

    def set_mode(
        self,
        mode: str,
        persist: bool = False,
        apply_to_app: bool = True,
        system_scheme: str | None = None,
    ) -> ThemeTokens:
        """Switch appearance mode, optionally persist it, and notify listeners."""
        resolved = resolve_theme_mode(mode, system_scheme=system_scheme)
        normalized_mode = mode.strip().lower()

        if persist:
            save_setting("appearance", normalized_mode)

        self._mode = normalized_mode
        self._current_theme = THEME_TOKENS_BY_NAME[resolved]
        self._ensure_system_listener()

        if apply_to_app:
            self._apply_to_qapplication(self._current_theme)

        self.mode_changed.emit(self._mode)
        self.theme_changed.emit(self._current_theme)
        return self._current_theme

    def refresh_system_theme(self, apply_to_app: bool = True) -> ThemeTokens:
        """Re-evaluate system appearance when in 'system' mode."""
        return self.set_mode(
            self._mode,
            persist=False,
            apply_to_app=apply_to_app,
        )

    def load_from_settings(self, apply_to_app: bool = True) -> ThemeTokens:
        """Load the saved appearance mode from settings and apply it."""
        saved_mode = get_setting("appearance", DEFAULT_THEME_MODE)
        normalized = normalize_theme_mode(saved_mode, fallback=DEFAULT_THEME_MODE)
        return self.set_mode(
            normalized,
            persist=False,
            apply_to_app=apply_to_app,
        )


_theme_manager: ThemeManager | None = None


def get_theme_manager() -> ThemeManager:
    """Return the process-wide ThemeManager singleton."""
    global _theme_manager
    if _theme_manager is None:
        _theme_manager = ThemeManager()
    return _theme_manager


def get_theme() -> ThemeTokens:
    """Return the currently active ThemeTokens."""
    return get_theme_manager().current_theme


def apply_theme(mode: str, persist: bool = False) -> ThemeTokens:
    """Convenience helper to switch the application theme."""
    return get_theme_manager().set_mode(mode, persist=persist)
