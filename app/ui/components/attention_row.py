"""Reusable row widget for items in the 'Needs your attention' panel."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from app.ui.theme import ThemeTokens, get_theme, get_theme_manager


class AttentionRow(QFrame):
    """Actionable alert row with status dot, title, subtitle, and button."""

    action_clicked = Signal()

    def __init__(
        self,
        title: str,
        subtitle: str,
        action_text: str,
        dot_color_token: str = "warn",
        parent=None,
    ):
        super().__init__(parent)
        self._dot_color_token = dot_color_token
        self.setObjectName("attentionRow")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 11, 14, 11)
        layout.setSpacing(12)

        self.dot = QFrame()
        self.dot.setFixedSize(10, 10)
        layout.addWidget(self.dot, 0, Qt.AlignmentFlag.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(2)

        self.title_label = QLabel(title)
        self.title_label.setWordWrap(True)

        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setWordWrap(True)

        text_col.addWidget(self.title_label)
        text_col.addWidget(self.subtitle_label)
        layout.addLayout(text_col, 1)

        self.action_button = QPushButton(action_text)
        self.action_button.setObjectName("secondaryButton")
        self.action_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.action_button.setMinimumHeight(32)
        self.action_button.clicked.connect(self.action_clicked.emit)
        layout.addWidget(self.action_button, 0, Qt.AlignmentFlag.AlignVCenter)

        self.apply_theme(get_theme())
        get_theme_manager().theme_changed.connect(self.apply_theme)

    def apply_theme(self, theme: ThemeTokens) -> None:
        """Apply Warm Sand theme tokens to the attention row."""
        dot_color = theme.get(self._dot_color_token, theme.warn)
        self.setStyleSheet(f"""
            QFrame#attentionRow {{
                background-color: {theme.surface_alt};
                border: 1px solid {theme.border};
                border-radius: {theme.radius_inner}px;
            }}
        """)
        self.dot.setStyleSheet(
            f"background-color: {dot_color}; border-radius: 5px; border: none;"
        )
        self.title_label.setStyleSheet(
            f"color: {theme.text_primary}; font-size: 13px; "
            "font-weight: 600; border: none;"
        )
        self.subtitle_label.setStyleSheet(
            f"color: {theme.text_muted}; font-size: 12px; border: none;"
        )
