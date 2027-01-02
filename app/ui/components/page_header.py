"""Reusable PageHeader component for MY DESK pages."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QByteArray, QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.ui.theme import ThemeTokens, get_theme, get_theme_manager

_BACK_ARROW_SVG = """
<svg xmlns="http://www.w3.org/2000/svg"
    width="24" height="24" viewBox="0 0 24 24"
    fill="none" stroke="{stroke}"
    stroke-width="2" stroke-linecap="round"
    stroke-linejoin="round">
    <path d="M19 12H5"/>
    <path d="M12 19l-7-7 7-7"/>
</svg>
"""


class PageHeader(QWidget):
    """Consistent page header with Back button, serif title, subtitle, and actions."""

    back_clicked = Signal()

    def __init__(
        self,
        title: str,
        subtitle: str | None = None,
        show_back: bool = True,
        actions: list[tuple[str, Callable[[], None] | None, bool]] | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )

        root_layout = QHBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(16)

        self.back_button = QPushButton("Back", self)
        self.back_button.setObjectName("secondaryButton")
        self.back_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.back_button.setMinimumHeight(38)
        self.back_button.setIconSize(QSize(16, 16))
        self.back_button.setToolTip("Go back to the previous page")
        self.back_button.setVisible(show_back)
        self.back_button.clicked.connect(self.back_clicked.emit)
        root_layout.addWidget(
            self.back_button,
            0,
            Qt.AlignmentFlag.AlignVCenter,
        )

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(3)

        self.title_label = QLabel(title, self)
        self.title_label.setObjectName("pageTitle")

        self.subtitle_label = QLabel(subtitle or "", self)
        self.subtitle_label.setObjectName("muted")
        self.subtitle_label.setWordWrap(True)
        self.subtitle_label.setVisible(bool(subtitle))

        text_layout.addWidget(self.title_label)
        text_layout.addWidget(self.subtitle_label)
        root_layout.addLayout(text_layout, 1)

        self.actions_container = QWidget(self)
        self.actions_layout = QHBoxLayout(self.actions_container)
        self.actions_layout.setContentsMargins(0, 0, 0, 0)
        self.actions_layout.setSpacing(10)
        self.action_buttons: list[QPushButton] = []
        self.actions_container.setVisible(False)
        root_layout.addWidget(
            self.actions_container,
            0,
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
        )

        if actions:
            for label, callback, is_primary in actions:
                self.add_action(label, callback=callback, primary=is_primary)

        self.apply_theme(get_theme())
        get_theme_manager().theme_changed.connect(self.apply_theme)

    def add_action(
        self,
        label: str,
        callback: Callable[[], None] | None = None,
        primary: bool = False,
    ) -> QPushButton:
        """Add an action button to the right-side action row."""
        button = QPushButton(label, self.actions_container)
        button.setObjectName("primaryButton" if primary else "secondaryButton")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        button.setMinimumHeight(38)
        if callback is not None:
            button.clicked.connect(callback)

        self.actions_layout.addWidget(button)
        self.action_buttons.append(button)
        self.actions_container.setVisible(True)
        return button

    def set_title(self, title: str) -> None:
        """Update the page title text."""
        self.title_label.setText(title)

    def set_subtitle(self, subtitle: str | None) -> None:
        """Update or hide the optional subtitle text."""
        self.subtitle_label.setText(subtitle or "")
        self.subtitle_label.setVisible(bool(subtitle))

    def set_back_visible(self, visible: bool) -> None:
        """Show or hide the Back button."""
        self.back_button.setVisible(visible)

    @staticmethod
    def _create_back_icon(color: str) -> QIcon:
        svg_data = _BACK_ARROW_SVG.replace("{stroke}", color)
        renderer = QSvgRenderer(QByteArray(svg_data.encode("utf-8")))

        pixmap = QPixmap(16, 16)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        renderer.render(painter)
        painter.end()

        return QIcon(pixmap)

    def apply_theme(self, theme: ThemeTokens) -> None:
        """Apply Warm Sand theme tokens to the header and Back icon."""
        self.title_label.setStyleSheet(
            f"font-family: '{theme.font_serif}'; font-size: 28px; "
            f"font-weight: bold; color: {theme.text_primary}; border: none;"
        )
        self.subtitle_label.setStyleSheet(
            f"color: {theme.text_muted}; font-size: 13px; border: none;"
        )
        self.back_button.setIcon(self._create_back_icon(theme.text_primary))
