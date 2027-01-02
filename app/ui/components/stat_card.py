"""Reusable card and row widgets shared across MY DESK pages."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout

from app.ui.theme import ThemeTokens, get_theme, get_theme_manager


class StatCard(QFrame):
    """Compact stat well showing a muted label and colored value."""

    def __init__(
        self,
        label: str,
        value: str = "—",
        color: str | None = None,
        color_token: str | None = "text_primary",
        parent=None,
    ):
        super().__init__(parent)
        self._explicit_color = color
        self._color_token = color_token

        self.setObjectName("statCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 11, 12, 11)
        layout.setSpacing(5)

        self.label_widget = QLabel(label)
        self.label_widget.setWordWrap(False)

        self.value_widget = QLabel(value)
        self.value_widget.setWordWrap(False)

        layout.addWidget(self.label_widget)
        layout.addWidget(self.value_widget)

        self.apply_theme(get_theme())
        get_theme_manager().theme_changed.connect(self.apply_theme)

    def set_value(
        self,
        value: str,
        color: str | None = None,
        color_token: str | None = None,
    ) -> None:
        """Update the displayed value and optional color/token."""
        self.value_widget.setText(str(value))
        if color is not None:
            self._explicit_color = color
            self._color_token = None
        elif color_token is not None:
            self._color_token = color_token
            self._explicit_color = None
        self.apply_theme(get_theme())

    def set_label(self, label: str) -> None:
        """Update the metric label."""
        self.label_widget.setText(label)

    def apply_theme(self, theme: ThemeTokens) -> None:
        """Apply Warm Sand theme tokens to the stat card."""
        if self._explicit_color is not None:
            value_color = self._explicit_color
        else:
            token_name = self._color_token or "text_primary"
            value_color = theme.get(token_name, theme.text_primary)

        self.setStyleSheet(f"""
            QFrame#statCard {{
                background-color: {theme.surface_alt};
                border: 1px solid {theme.border};
                border-radius: {theme.radius_inner}px;
            }}
        """)
        self.label_widget.setStyleSheet(
            f"color: {theme.text_muted}; font-size: 12px; border: none;"
        )
        self.value_widget.setStyleSheet(
            f"color: {value_color}; font-size: 17px; font-weight: bold; "
            "border: none;"
        )
