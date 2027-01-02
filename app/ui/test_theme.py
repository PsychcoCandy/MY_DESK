"""Tests for the MY DESK Warm Sand theme system and Settings switcher."""

import re

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

from app.database import db
from app.main import MyDesk
from app.modules.finance.account_management_dialog import (
    AccountManagementDialog,
)
from app.modules.finance.recycle_bin_dialog import RecycleBinDialog
from app.modules.finance.transaction_dialog import TransactionDialog
from app.modules.settings import settings_service
from app.modules.settings.settings_page import SettingsPage
from app.modules.tuition.backup_screen import BackupScreen
from app.ui import theme as theme_module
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
    ThemeManager,
    ThemeTokens,
    apply_theme,
    get_theme,
    get_theme_manager,
    get_theme_tokens,
    normalize_theme_mode,
    resolve_theme_mode,
)


HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture
def isolated_app_env(tmp_path, monkeypatch, qapp):
    database_path = tmp_path / "test_theme.db"
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DATABASE_PATH", database_path)
    db.initialize_database()
    settings_service.initialize_settings()

    original_manager = theme_module._theme_manager
    theme_module._theme_manager = ThemeManager()
    yield tmp_path
    theme_module._theme_manager = original_manager


def test_light_and_dark_theme_tokens_are_valid_and_complete():
    light_dict = LIGHT_THEME.to_dict()
    dark_dict = DARK_THEME.to_dict()

    assert set(light_dict.keys()) == set(dark_dict.keys())
    assert LIGHT_THEME.name == "light"
    assert LIGHT_THEME.is_dark is False
    assert DARK_THEME.name == "dark"
    assert DARK_THEME.is_dark is True

    # Warm Sand design characteristics + Indigo-blue accent & status tokens
    assert LIGHT_THEME.bg == "#F6F1E9"
    assert LIGHT_THEME.surface == "#FFFFFF"
    assert LIGHT_THEME.accent == "#4338CA"
    assert LIGHT_THEME.accent_button_bg == "#4338CA"
    assert LIGHT_THEME.accent_text == "#FFFFFF"
    assert LIGHT_THEME.accent_soft == "#E9E7FB"
    assert LIGHT_THEME.sidebar_text_active == "#4338CA"
    assert LIGHT_THEME.sidebar_active_bg == "#E9E7FB"
    assert LIGHT_THEME.good == "#166534"
    assert LIGHT_THEME.bad == "#B42318"
    assert LIGHT_THEME.warn == "#A16207"

    assert DARK_THEME.bg == "#161412"
    assert DARK_THEME.accent == "#A5B4FC"
    assert DARK_THEME.accent_button_bg == "#818CF8"
    assert DARK_THEME.accent_text == "#14123A"
    assert DARK_THEME.accent_soft == "#2B2A55"
    assert DARK_THEME.sidebar_text_active == "#A5B4FC"
    assert DARK_THEME.sidebar_active_bg == "#2B2A55"
    assert DARK_THEME.good == "#86EFAC"
    assert DARK_THEME.bad == "#FCA5A5"
    assert DARK_THEME.warn == "#FCD34D"

    assert LIGHT_THEME.bg != DARK_THEME.bg
    assert LIGHT_THEME.font_serif == "Georgia"
    assert LIGHT_THEME.font_sans == "Segoe UI"
    assert 16 <= LIGHT_THEME.radius_card <= 20
    assert 16 <= DARK_THEME.radius_card <= 20

    for tokens in (LIGHT_THEME, DARK_THEME):
        for field_name, value in tokens.to_dict().items():
            if isinstance(value, str) and value.startswith("#"):
                assert HEX_COLOR_RE.match(value), (
                    f"{tokens.name}.{field_name} invalid hex: {value}"
                )
                assert QColor(value).isValid()


def test_theme_tokens_support_attribute_and_mapping_access():
    assert LIGHT_THEME["bg"] == LIGHT_THEME.bg
    assert LIGHT_THEME.get("bad") == LIGHT_THEME.bad
    assert LIGHT_THEME.get("nonexistent", "fallback") == "fallback"
    assert "accent" in LIGHT_THEME
    assert "missing_token" not in LIGHT_THEME

    with pytest.raises(KeyError):
        _ = LIGHT_THEME["missing_token"]


def test_normalize_and_resolve_theme_modes(monkeypatch):
    assert THEME_MODES == ("light", "dark", "system")
    assert DEFAULT_THEME_MODE == "dark"

    assert normalize_theme_mode("LIGHT") == "light"
    assert normalize_theme_mode("  dark ") == "dark"
    assert normalize_theme_mode("System") == "system"
    assert normalize_theme_mode("invalid") == DEFAULT_THEME_MODE
    assert normalize_theme_mode(None) == DEFAULT_THEME_MODE

    assert resolve_theme_mode("light") == "light"
    assert resolve_theme_mode("dark") == "dark"
    assert resolve_theme_mode("system", system_scheme="light") == "light"
    assert resolve_theme_mode("system", system_scheme="dark") == "dark"

    monkeypatch.setattr(theme_module, "detect_system_color_scheme", lambda: "dark")
    assert resolve_theme_mode("system") == "dark"
    assert get_theme_tokens("system") == DARK_THEME

    monkeypatch.setattr(theme_module, "detect_system_color_scheme", lambda: "light")
    assert resolve_theme_mode("system") == "light"
    assert get_theme_tokens("system") == LIGHT_THEME

    with pytest.raises(ValueError):
        resolve_theme_mode("sepia")


def test_theme_manager_persists_and_emits_signals(isolated_app_env, monkeypatch):
    manager = get_theme_manager()
    seen_modes = []
    seen_themes = []
    manager.mode_changed.connect(seen_modes.append)
    manager.theme_changed.connect(seen_themes.append)

    loaded = manager.load_from_settings()
    assert manager.mode == "dark"
    assert loaded == DARK_THEME

    applied_light = apply_theme("light", persist=True)
    assert applied_light == LIGHT_THEME
    assert get_theme() == LIGHT_THEME
    assert settings_service.get_setting("appearance") == "light"
    assert seen_modes[-1] == "light"
    assert seen_themes[-1] == LIGHT_THEME

    monkeypatch.setattr(theme_module, "detect_system_color_scheme", lambda: "dark")
    applied_system = manager.set_mode("system", persist=True)
    assert manager.mode == "system"
    assert applied_system == DARK_THEME
    assert settings_service.get_setting("appearance") == "system"


def test_system_color_scheme_change_updates_only_in_system_mode(isolated_app_env):
    manager = get_theme_manager()
    emitted = []
    manager.theme_changed.connect(emitted.append)

    # Explicit light mode ignores OS dark changes
    manager.set_mode("light", persist=False)
    emitted.clear()
    manager._on_system_color_scheme_changed(Qt.ColorScheme.Dark)
    assert manager.current_theme == LIGHT_THEME
    assert emitted == []

    # System mode follows OS colorSchemeChanged live
    manager.set_mode("system", persist=False, system_scheme="light")
    emitted.clear()
    manager._on_system_color_scheme_changed(Qt.ColorScheme.Dark)
    assert manager.current_theme == DARK_THEME
    assert emitted == [DARK_THEME]

    manager._on_system_color_scheme_changed(Qt.ColorScheme.Light)
    assert manager.current_theme == LIGHT_THEME
    assert emitted[-1] == LIGHT_THEME


def test_stylesheet_and_palette_builders(qapp):
    for tokens in (LIGHT_THEME, DARK_THEME):
        qss = build_app_stylesheet(tokens)
        table_qss = build_table_stylesheet(tokens)
        palette = build_app_palette(tokens)

        assert tokens.bg in qss
        assert tokens.surface in qss
        assert tokens.accent in qss
        assert tokens.accent_button_bg in qss
        assert tokens.accent_text in qss
        assert "QTabBar::tab:selected" in qss
        assert "QCheckBox::indicator:checked" in qss
        assert "QPushButton#secondaryButton" in qss
        assert f"background-color: {tokens.surface};" in qss
        assert f"border: 1px solid {tokens.border};" in qss
        assert tokens.accent_soft in qss
        assert tokens.accent_soft_pressed in qss
        assert "QPushButton#textLinkButton" in qss
        assert tokens.input_focus in qss
        assert tokens.table_header_bg in table_qss
        assert palette.color(palette.ColorRole.Window).name().lower() == tokens.bg.lower()
        assert palette.color(palette.ColorRole.Base).name().lower() == tokens.surface.lower()


def test_settings_page_appearance_switcher_persists_and_applies(
    isolated_app_env, monkeypatch
):
    monkeypatch.setattr(theme_module, "detect_system_color_scheme", lambda: "light")

    settings_service.save_setting("appearance", "dark")
    manager = get_theme_manager()
    manager.load_from_settings()

    page = SettingsPage()
    assert page.appearance_combo.count() == 3
    assert page.appearance_combo.currentData() == "dark"

    # Switch to Light via Settings combo
    light_idx = page.appearance_combo.findData("light")
    page.appearance_combo.setCurrentIndex(light_idx)
    assert settings_service.get_setting("appearance") == "light"
    assert manager.mode == "light"
    assert manager.current_theme == LIGHT_THEME

    # Switch to System via Settings combo
    system_idx = page.appearance_combo.findData("system")
    page.appearance_combo.setCurrentIndex(system_idx)
    assert settings_service.get_setting("appearance") == "system"
    assert manager.mode == "system"
    assert manager.current_theme == LIGHT_THEME

    page.close()
    page.deleteLater()


def test_main_window_renders_across_all_themes_and_resolutions(
    isolated_app_env, monkeypatch, qapp
):
    monkeypatch.setattr(theme_module, "detect_system_color_scheme", lambda: "light")
    settings_service.save_setting("appearance", "dark")

    window = MyDesk()
    try:
        for size in ((1280, 720), (1920, 1080)):
            window.resize(*size)
            for mode, expected_theme in (
                ("light", LIGHT_THEME),
                ("dark", DARK_THEME),
                ("system", LIGHT_THEME),
            ):
                idx = window.settings_page.appearance_combo.findData(mode)
                window.settings_page.appearance_combo.setCurrentIndex(idx)
                for page_index in range(window.pages.count()):
                    window.navigate(page_index)
                    qapp.processEvents()
                assert window.theme_manager.current_theme == expected_theme
                assert expected_theme.bg in window.styleSheet()
    finally:
        window.close()
        window.deleteLater()
        qapp.processEvents()


def test_themed_dialogs_instantiate_in_light_and_dark(isolated_app_env, qapp):
    for mode, expected_theme in (("light", LIGHT_THEME), ("dark", DARK_THEME)):
        apply_theme(mode, persist=False)
        for dialog_cls in (
            BackupScreen,
            TransactionDialog,
            AccountManagementDialog,
            RecycleBinDialog,
        ):
            dialog = dialog_cls()
            try:
                assert expected_theme.bg in dialog.styleSheet()
            finally:
                dialog.close()
                dialog.deleteLater()
                qapp.processEvents()
