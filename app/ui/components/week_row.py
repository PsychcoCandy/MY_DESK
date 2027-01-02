"""Reusable row widget for upcoming days in the 'This week' panel."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from app.ui.theme import ThemeTokens, get_theme, get_theme_manager


class WeekRow(QFrame):
    """Upcoming day row with a day/date chip, title, and subtitle."""

    def __init__(
        self,
        day_abbr: str,
        day_number: str,
        title: str,
        subtitle: str,
        is_today: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self._is_today = is_today
        self.setObjectName("weekRow")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(12)

        self.chip = QFrame()
        self.chip.setObjectName("weekChip")
        self.chip.setFixedSize(46, 44)
        self.chip.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        chip_layout = QVBoxLayout(self.chip)
        chip_layout.setContentsMargins(4, 5, 4, 5)
        chip_layout.setSpacing(0)

        self.abbr_label = QLabel(day_abbr.upper())
        self.abbr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.num_label = QLabel(day_number)
        self.num_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        chip_layout.addWidget(self.abbr_label)
        chip_layout.addWidget(self.num_label)
        layout.addWidget(self.chip, 0, Qt.AlignmentFlag.AlignVCenter)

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

        self.apply_theme(get_theme())
        get_theme_manager().theme_changed.connect(self.apply_theme)

    def apply_theme(self, theme: ThemeTokens) -> None:
        """Apply Warm Sand theme tokens, highlighting today's chip with accent."""
        self.setStyleSheet(f"""
            QFrame#weekRow {{
                background-color: {theme.surface_alt};
                border: 1px solid {theme.border};
                border-radius: {theme.radius_inner}px;
            }}
        """)

        if self._is_today:
            self.chip.setStyleSheet(f"""
                QFrame#weekChip {{
                    background-color: {theme.accent_button_bg};
                    border: 1px solid {theme.accent_button_bg};
                    border-radius: {theme.radius_control}px;
                }}
            """)
            self.abbr_label.setStyleSheet(
                f"color: {theme.accent_text}; font-size: 10px; "
                "font-weight: 700; border: none;"
            )
            self.num_label.setStyleSheet(
                f"color: {theme.accent_text}; font-size: 15px; "
                "font-weight: bold; border: none;"
            )
        else:
            self.chip.setStyleSheet(f"""
                QFrame#weekChip {{
                    background-color: {theme.surface};
                    border: 1px solid {theme.border};
                    border-radius: {theme.radius_control}px;
                }}
            """)
            self.abbr_label.setStyleSheet(
                f"color: {theme.text_muted}; font-size: 10px; "
                "font-weight: 700; border: none;"
            )
            self.num_label.setStyleSheet(
                f"color: {theme.text_primary}; font-size: 15px; "
                "font-weight: bold; border: none;"
            )

        self.title_label.setStyleSheet(
            f"color: {theme.text_primary}; font-size: 13px; "
            "font-weight: 600; border: none;"
        )
        self.subtitle_label.setStyleSheet(
            f"color: {theme.text_muted}; font-size: 12px; border: none;"
        )
