"""Reusable module summary card containing header, stat row, and primary CTA."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
)

from app.ui.components.stat_card import StatCard
from app.ui.theme import ThemeTokens, get_theme, get_theme_manager


class ModuleCard(QFrame):
    """Fixed summary card for a MY DESK module (e.g., Tuition or Finance)."""

    primary_clicked = Signal()

    def __init__(
        self,
        title: str,
        subtitle: str = "",
        primary_button_text: str = "Open",
        note_text: str | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self.setObjectName("moduleCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )

        self.stat_cards: list[StatCard] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 16, 22, 16)
        root.setSpacing(12)

        # Header block
        header_layout = QVBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(3)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("cardTitle")
        header_layout.addWidget(self.title_label)

        self.note_label = QLabel(note_text or "")
        self.note_label.setVisible(bool(note_text))
        header_layout.addWidget(self.note_label)

        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setObjectName("cardDescription")
        self.subtitle_label.setWordWrap(True)
        header_layout.addWidget(self.subtitle_label)

        root.addLayout(header_layout)

        # Stats row
        self.stats_layout = QHBoxLayout()
        self.stats_layout.setContentsMargins(0, 2, 0, 2)
        self.stats_layout.setSpacing(10)
        root.addLayout(self.stats_layout)

        # Primary CTA footer
        footer_layout = QHBoxLayout()
        footer_layout.setContentsMargins(0, 2, 0, 0)

        self.primary_button = QPushButton(primary_button_text)
        self.primary_button.setObjectName("primaryButton")
        self.primary_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.primary_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.primary_button.setMinimumHeight(38)
        self.primary_button.clicked.connect(self.primary_clicked.emit)
        footer_layout.addWidget(self.primary_button)
        footer_layout.addStretch()

        root.addLayout(footer_layout)

        self.apply_theme(get_theme())
        get_theme_manager().theme_changed.connect(self.apply_theme)

    def set_subtitle(self, text: str) -> None:
        """Update the descriptive subtitle under the card title."""
        self.subtitle_label.setText(text)

    def set_note(self, text: str | None) -> None:
        """Show or hide the small helper label under the title."""
        self.note_label.setText(text or "")
        self.note_label.setVisible(bool(text))

    def set_stats(
        self,
        items: list[tuple[str, str, str]],
    ) -> None:
        """Populate the 4-card stats row from (label, value, color_token) tuples."""
        if len(self.stat_cards) == len(items):
            for card, (label, value, color_token) in zip(
                self.stat_cards, items
            ):
                card.set_label(label)
                card.set_value(value, color_token=color_token)
            return

        while self.stats_layout.count():
            item = self.stats_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

        self.stat_cards.clear()
        for label, value, color_token in items:
            card = StatCard(
                label=label,
                value=value,
                color_token=color_token,
                parent=self,
            )
            self.stats_layout.addWidget(card, 1)
            self.stat_cards.append(card)

    def apply_theme(self, theme: ThemeTokens) -> None:
        """Apply Warm Sand theme tokens to the module card."""
        self.setStyleSheet(f"""
            QFrame#moduleCard {{
                background-color: {theme.surface};
                border: 1px solid {theme.border};
                border-radius: {theme.radius_card}px;
            }}
        """)
        self.title_label.setStyleSheet(
            f"font-family: '{theme.font_serif}'; font-size: 20px; "
            f"font-weight: bold; color: {theme.text_primary}; border: none;"
        )
        self.note_label.setStyleSheet(
            f"color: {theme.text_muted}; font-size: 11px; "
            "font-weight: 600; border: none;"
        )
        self.subtitle_label.setStyleSheet(
            f"color: {theme.text_secondary}; font-size: 13px; border: none;"
        )
