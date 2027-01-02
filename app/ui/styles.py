"""Shared QPalette and Qt stylesheet builders driven by ThemeTokens."""

from pathlib import Path
import tempfile

from PySide6.QtGui import QColor, QPalette

from app.ui.theme import ThemeTokens


def _get_chevron_icon_path(color: str) -> str:
    """Return a cached SVG chevron file path tinted with color for Qt QSS."""
    icon_dir = Path(tempfile.gettempdir()) / "my_desk_theme_icons"
    icon_dir.mkdir(parents=True, exist_ok=True)
    safe_color = color.lstrip("#")
    icon_path = icon_dir / f"chevron_down_{safe_color}.svg"
    if not icon_path.exists():
        icon_path.write_text(
            "<svg xmlns='http://www.w3.org/2000/svg' width='12' height='12' "
            f"viewBox='0 0 24 24' fill='none' stroke='{color}' "
            "stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'>"
            "<polyline points='6 9 12 15 18 9'/></svg>",
            encoding="utf-8",
        )
    return icon_path.as_posix()


def _get_checkmark_icon_path(color: str) -> str:
    """Return a cached SVG checkmark file path tinted with color for Qt QSS."""
    icon_dir = Path(tempfile.gettempdir()) / "my_desk_theme_icons"
    icon_dir.mkdir(parents=True, exist_ok=True)
    safe_color = color.lstrip("#")
    icon_path = icon_dir / f"checkmark_{safe_color}.svg"
    if not icon_path.exists():
        icon_path.write_text(
            "<svg xmlns='http://www.w3.org/2000/svg' width='12' height='12' "
            f"viewBox='0 0 24 24' fill='none' stroke='{color}' "
            "stroke-width='3' stroke-linecap='round' stroke-linejoin='round'>"
            "<polyline points='20 6 9 17 4 12'/></svg>",
            encoding="utf-8",
        )
    return icon_path.as_posix()


def build_app_palette(theme: ThemeTokens) -> QPalette:
    """Build a QPalette matching the active Warm Sand theme tokens."""
    palette = QPalette()

    window = QColor(theme.bg)
    base = QColor(theme.surface)
    alt_base = QColor(theme.surface_alt)
    text = QColor(theme.text_primary)
    muted = QColor(theme.text_muted)
    button = QColor(theme.button_secondary_bg)
    button_text = QColor(theme.button_secondary_text)
    highlight = QColor(theme.selection_bg)
    highlight_text = QColor(theme.selection_text)

    palette.setColor(QPalette.ColorRole.Window, window)
    palette.setColor(QPalette.ColorRole.WindowText, text)
    palette.setColor(QPalette.ColorRole.Base, base)
    palette.setColor(QPalette.ColorRole.AlternateBase, alt_base)
    palette.setColor(QPalette.ColorRole.ToolTipBase, alt_base)
    palette.setColor(QPalette.ColorRole.ToolTipText, text)
    palette.setColor(QPalette.ColorRole.Text, text)
    palette.setColor(QPalette.ColorRole.Button, button)
    palette.setColor(QPalette.ColorRole.ButtonText, button_text)
    palette.setColor(QPalette.ColorRole.BrightText, QColor(theme.accent_text))
    palette.setColor(QPalette.ColorRole.Link, QColor(theme.accent))
    palette.setColor(QPalette.ColorRole.Highlight, highlight)
    palette.setColor(QPalette.ColorRole.HighlightedText, highlight_text)
    palette.setColor(QPalette.ColorRole.PlaceholderText, muted)

    return palette


def build_table_stylesheet(theme: ThemeTokens) -> str:
    """Return consistent table styling using theme tokens."""
    return f"""
        QTableWidget {{
            background-color: {theme.surface};
            alternate-background-color: {theme.table_alt_bg};
            color: {theme.text_primary};
            gridline-color: {theme.table_grid};
            border: 1px solid {theme.border};
            border-radius: {theme.radius_control}px;
            selection-background-color: {theme.selection_bg};
            selection-color: {theme.selection_text};
        }}

        QTableWidget::item {{
            padding: 8px;
        }}

        QTableWidget::item:selected {{
            background-color: {theme.selection_bg};
            color: {theme.selection_text};
        }}

        QHeaderView::section {{
            background-color: {theme.table_header_bg};
            color: {theme.table_header_text};
            padding: 9px 10px;
            border: none;
            border-bottom: 1px solid {theme.border};
            font-weight: bold;
        }}

        QTableCornerButton::section {{
            background-color: {theme.table_header_bg};
            border: none;
            border-bottom: 1px solid {theme.border};
        }}
    """


def build_calendar_stylesheet(theme: ThemeTokens) -> str:
    """Return consistent QCalendarWidget styling using theme tokens."""
    return f"""
        QCalendarWidget QWidget {{
            background-color: {theme.surface};
            color: {theme.text_primary};
        }}

        QCalendarWidget QToolButton {{
            background-color: {theme.surface_alt};
            color: {theme.text_primary};
            border: 1px solid {theme.border};
            border-radius: {theme.radius_control}px;
            padding: 4px 8px;
        }}

        QCalendarWidget QToolButton:hover {{
            background-color: {theme.accent_soft};
            color: {theme.accent_soft_text};
        }}

        QCalendarWidget QMenu {{
            background-color: {theme.surface};
            color: {theme.text_primary};
            border: 1px solid {theme.border_strong};
        }}

        QCalendarWidget QSpinBox {{
            background-color: {theme.input_bg};
            color: {theme.text_primary};
            border: 1px solid {theme.input_border};
        }}

        QCalendarWidget QAbstractItemView {{
            background-color: {theme.surface};
            color: {theme.text_primary};
            selection-background-color: {theme.selection_bg};
            selection-color: {theme.selection_text};
        }}

        QCalendarWidget QAbstractItemView:disabled {{
            color: {theme.text_muted};
        }}
    """


def build_app_stylesheet(theme: ThemeTokens) -> str:
    """Build the global Qt stylesheet from Warm Sand theme tokens."""
    chevron_path = _get_chevron_icon_path(theme.text_muted)
    checkmark_path = _get_checkmark_icon_path(theme.accent_text)
    return f"""
        QMainWindow, QDialog, QMessageBox {{
            background-color: {theme.bg};
            color: {theme.text_primary};
            font-family: '{theme.font_sans}';
        }}

        QWidget {{
            color: {theme.text_primary};
            font-family: '{theme.font_sans}';
        }}

        QWidget#pageCanvas {{
            background-color: {theme.bg};
        }}

        QScrollArea {{
            background-color: transparent;
            border: none;
        }}

        QToolTip {{
            background-color: {theme.surface_alt};
            color: {theme.text_primary};
            border: 1px solid {theme.border_strong};
            border-radius: 6px;
            padding: 6px 8px;
        }}

        QFrame#sidebar {{
            background-color: {theme.sidebar_bg};
            border: none;
            border-right: 1px solid {theme.sidebar_border};
        }}

        QLabel {{
            background-color: transparent;
            color: {theme.text_primary};
        }}

        QLabel#brand {{
            font-family: '{theme.font_serif}';
            font-size: 24px;
            font-weight: bold;
            color: {theme.text_primary};
        }}

        QLabel#tagline {{
            color: {theme.text_muted};
            font-size: 10px;
            letter-spacing: 2px;
        }}

        QLabel#pageTitle {{
            font-family: '{theme.font_serif}';
            font-size: 28px;
            font-weight: bold;
            color: {theme.text_primary};
        }}

        QLabel#sectionHeading {{
            font-family: '{theme.font_serif}';
            font-size: 20px;
            font-weight: bold;
            color: {theme.text_primary};
        }}

        QLabel#cardTitle {{
            font-family: '{theme.font_serif}';
            font-size: 19px;
            font-weight: bold;
            color: {theme.text_primary};
        }}

        QLabel#cardDescription, QLabel#muted {{
            color: {theme.text_muted};
            font-size: 13px;
        }}

        QLabel#cardIndex {{
            color: {theme.accent};
            font-size: 13px;
            font-weight: bold;
        }}

        QLabel#fieldLabel {{
            color: {theme.text_secondary};
            font-size: 13px;
            font-weight: 600;
        }}

        QFrame#moduleCard, QFrame#surfaceCard {{
            background-color: {theme.surface};
            border: 1px solid {theme.border};
            border-radius: {theme.radius_card}px;
        }}

        QFrame#statCard {{
            background-color: {theme.surface_alt};
            border: 1px solid {theme.border};
            border-radius: {theme.radius_inner}px;
        }}

        QFrame#settingsMenu, QFrame#settingsContent {{
            background-color: {theme.surface};
            border: 1px solid {theme.border};
            border-radius: 14px;
        }}

        QPushButton#sidebarToggle {{
            background-color: transparent;
            color: {theme.text_primary};
            border: none;
            font-size: 22px;
            border-radius: {theme.radius_control}px;
        }}

        QPushButton#sidebarToggle:hover {{
            background-color: {theme.sidebar_hover};
        }}

        QPushButton#navButton {{
            background-color: transparent;
            color: {theme.sidebar_text};
            border: none;
            border-radius: {theme.radius_control}px;
            padding: 13px 0px 13px 9px;
            text-align: left;
            font-size: 14px;
        }}

        QPushButton#navButton:hover {{
            background-color: {theme.sidebar_hover};
            color: {theme.sidebar_text_active};
        }}

        QPushButton#navButton[active="true"] {{
            background-color: {theme.sidebar_active_bg};
            color: {theme.sidebar_text_active};
            font-weight: bold;
        }}

        QPushButton#navButton[collapsed="true"] {{
            text-align: left;
            padding: 12px 0px 12px 9px;
        }}

        QPushButton#settingsNav {{
            background-color: transparent;
            color: {theme.sidebar_text};
            border: none;
            border-radius: {theme.radius_control}px;
            text-align: left;
            padding: 12px 14px;
            font-size: 13px;
        }}

        QPushButton#settingsNav:hover {{
            background-color: {theme.sidebar_hover};
            color: {theme.sidebar_text_active};
        }}

        QPushButton#settingsNav[active="true"] {{
            background-color: {theme.sidebar_active_bg};
            color: {theme.sidebar_text_active};
            font-weight: bold;
        }}

        QPushButton#openButton, QPushButton#primaryButton {{
            background-color: {theme.accent_button_bg};
            color: {theme.accent_text};
            border: none;
            border-radius: {theme.radius_inner}px;
            padding: 10px 18px;
            font-weight: bold;
        }}

        QPushButton#openButton:hover, QPushButton#primaryButton:hover {{
            background-color: {theme.accent_hover};
        }}

        QPushButton#openButton:pressed, QPushButton#primaryButton:pressed {{
            background-color: {theme.accent_pressed};
        }}

        QPushButton#openButton:focus, QPushButton#primaryButton:focus {{
            border: 2px solid {theme.accent_soft};
            padding: 8px 16px;
        }}

        QPushButton#openButton:disabled, QPushButton#primaryButton:disabled {{
            background-color: {theme.border_strong};
            color: {theme.text_muted};
        }}

        QPushButton#secondaryButton {{
            background-color: {theme.surface};
            color: {theme.text_primary};
            border: 1px solid {theme.border};
            border-radius: {theme.radius_inner}px;
            padding: 9px 18px;
            font-weight: bold;
        }}

        QPushButton#secondaryButton:hover {{
            background-color: {theme.accent_soft};
            border-color: {theme.accent};
        }}

        QPushButton#secondaryButton:pressed {{
            background-color: {theme.accent_soft_pressed};
            border-color: {theme.accent};
        }}

        QPushButton#secondaryButton:focus {{
            background-color: {theme.accent_soft};
            border: 2px solid {theme.input_focus};
            padding: 8px 17px;
        }}

        QPushButton#secondaryButton:disabled {{
            color: {theme.text_muted};
            border-color: {theme.border_strong};
        }}

        QPushButton#navButton:focus,
        QPushButton#settingsNav:focus {{
            border: 1px solid {theme.input_focus};
        }}

        QPushButton#successButton {{
            background-color: {theme.success_button_bg};
            color: {theme.status_button_text};
            border: none;
            border-radius: {theme.radius_control}px;
            padding: 10px 18px;
            font-weight: bold;
        }}

        QPushButton#successButton:hover {{
            background-color: {theme.success_button_hover};
        }}

        QPushButton#dangerButton {{
            background-color: {theme.danger_button_bg};
            color: {theme.status_button_text};
            border: none;
            border-radius: {theme.radius_control}px;
            padding: 9px 16px;
            font-weight: bold;
        }}

        QPushButton#dangerButton:hover {{
            background-color: {theme.danger_button_hover};
        }}

        QPushButton#textLinkButton {{
            background-color: transparent;
            color: {theme.accent};
            border: none;
            padding: 4px 2px;
            font-weight: 600;
            text-align: left;
        }}

        QPushButton#textLinkButton:hover {{
            color: {theme.accent_hover};
            text-decoration: underline;
        }}

        QLineEdit, QComboBox, QDateEdit, QSpinBox, QTextEdit {{
            background-color: {theme.input_bg};
            color: {theme.text_primary};
            border: 1px solid {theme.input_border};
            border-radius: {theme.radius_control}px;
            padding: 8px 12px;
        }}

        QComboBox {{
            padding: 8px 30px 8px 12px;
        }}

        QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QSpinBox:focus, QTextEdit:focus {{
            border: 1px solid {theme.input_focus};
        }}

        QComboBox::drop-down, QDateEdit::drop-down {{
            subcontrol-origin: padding;
            subcontrol-position: center right;
            border: none;
            width: 28px;
        }}

        QComboBox::down-arrow, QDateEdit::down-arrow {{
            image: url({chevron_path});
            width: 12px;
            height: 12px;
        }}

        QComboBox QAbstractItemView {{
            background-color: {theme.surface};
            color: {theme.text_primary};
            border: 1px solid {theme.border_strong};
            selection-background-color: {theme.selection_bg};
            selection-color: {theme.selection_text};
        }}

        QTabWidget::pane {{
            background-color: {theme.surface};
            border: 1px solid {theme.border};
            border-radius: {theme.radius_control}px;
        }}

        QTabBar::tab {{
            background-color: {theme.bg_subtle};
            color: {theme.text_secondary};
            border: 1px solid {theme.border};
            border-bottom: none;
            border-top-left-radius: {theme.radius_control}px;
            border-top-right-radius: {theme.radius_control}px;
            padding: 9px 18px;
            margin-right: 4px;
        }}

        QTabBar::tab:hover:!selected {{
            background-color: {theme.surface_hover};
            color: {theme.text_primary};
        }}

        QTabBar::tab:selected {{
            background-color: {theme.accent_button_bg};
            color: {theme.accent_text};
            border-color: {theme.accent_button_bg};
            font-weight: bold;
        }}

        QCheckBox {{
            color: {theme.text_primary};
            spacing: 8px;
        }}

        QCheckBox::indicator {{
            width: 18px;
            height: 18px;
            border: 1px solid {theme.border_strong};
            border-radius: 4px;
            background-color: {theme.input_bg};
        }}

        QCheckBox::indicator:hover, QCheckBox::indicator:focus {{
            border: 1px solid {theme.input_focus};
        }}

        QCheckBox::indicator:checked {{
            background-color: {theme.accent_button_bg};
            border: 1px solid {theme.accent_button_bg};
            image: url({checkmark_path});
        }}

        {build_table_stylesheet(theme)}

        QListWidget {{
            background-color: {theme.surface};
            color: {theme.text_primary};
            border: 1px solid {theme.border};
            border-radius: {theme.radius_control}px;
            padding: 6px;
        }}

        QListWidget::item {{
            padding: 9px;
            border-radius: 5px;
        }}

        QListWidget::item:selected {{
            background-color: {theme.selection_bg};
            color: {theme.selection_text};
        }}

        QScrollBar:vertical {{
            background: {theme.scrollbar_bg};
            width: 10px;
            margin: 0px;
            border-radius: 5px;
        }}

        QScrollBar::handle:vertical {{
            background: {theme.scrollbar_handle};
            min-height: 24px;
            border-radius: 5px;
        }}

        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0px;
        }}

        QScrollBar:horizontal {{
            background: {theme.scrollbar_bg};
            height: 10px;
            margin: 0px;
            border-radius: 5px;
        }}

        QScrollBar::handle:horizontal {{
            background: {theme.scrollbar_handle};
            min-width: 24px;
            border-radius: 5px;
        }}

        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
            width: 0px;
        }}
    """
