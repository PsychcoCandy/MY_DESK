"""Shared Warm Sand form page layout for Add Student and Edit Student pages."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.ui.components import AmountLineEdit, PageHeader
from app.ui.theme import ThemeTokens, get_theme, get_theme_manager

_WEEKDAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


class BaseStudentFormPage(QWidget):
    """Fixed 3-card Warm Sand page shared by Add Student and Edit Student."""

    back_requested = Signal()
    cancelled = Signal()
    saved = Signal(int)

    def __init__(
        self,
        title: str,
        subtitle: str,
        save_button_text: str,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setObjectName("pageCanvas")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self._cards: list[QFrame] = []
        self._section_headings: list[QLabel] = []
        self._field_labels: list[QLabel] = []
        self._muted_labels: list[QLabel] = []
        self._calendar_edits: list[QDateEdit] = []
        self._batches_by_id: dict[int, dict] = {}

        self._build_shell(title, subtitle, save_button_text)
        self.apply_theme(get_theme())
        get_theme_manager().theme_changed.connect(self.apply_theme)

    def _build_shell(
        self,
        title: str,
        subtitle: str,
        save_button_text: str,
    ) -> None:
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.viewport().setObjectName("pageCanvas")
        self.scroll_area.viewport().setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground, True
        )

        self.content_widget = QWidget(self.scroll_area)
        self.content_widget.setObjectName("pageCanvas")
        self.content_widget.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground, True
        )

        page_layout = QVBoxLayout(self.content_widget)
        page_layout.setContentsMargins(32, 18, 32, 18)
        page_layout.setSpacing(12)

        self.page_header = PageHeader(
            title=title,
            subtitle=subtitle,
            show_back=True,
            parent=self.content_widget,
        )
        self.page_header.back_clicked.connect(self.back_requested.emit)
        page_layout.addWidget(self.page_header)

        # Card 1: Personal Details
        personal_card, personal_form = self._create_card("Personal Details")
        self.name_input = QLineEdit(personal_card)
        self.name_input.setPlaceholderText("Student's full name")
        self.name_input.setMinimumHeight(34)

        self.class_input = QLineEdit(personal_card)
        self.class_input.setPlaceholderText("e.g. Class 8")
        self.class_input.setMinimumHeight(34)

        self.school_input = QLineEdit(personal_card)
        self.school_input.setPlaceholderText("School name")
        self.school_input.setMinimumHeight(34)

        self.subjects_input = QLineEdit(personal_card)
        self.subjects_input.setPlaceholderText(
            "e.g. English, Mathematics, Science"
        )
        self.subjects_input.setMinimumHeight(34)

        self.phone_input = QLineEdit(personal_card)
        self.phone_input.setPlaceholderText("Phone number (optional)")
        self.phone_input.setMinimumHeight(34)

        self._add_form_row(personal_form, "Student name *", self.name_input)
        self._add_form_row(personal_form, "Class", self.class_input)
        self._add_form_row(personal_form, "School", self.school_input)
        self._add_form_row(personal_form, "Subjects *", self.subjects_input)
        self._add_form_row(personal_form, "Phone", self.phone_input)

        self.required_note = QLabel("* Required fields", personal_card)
        self.required_note.setObjectName("muted")
        self._muted_labels.append(self.required_note)
        personal_card.layout().addWidget(self.required_note)
        page_layout.addWidget(personal_card)

        # Card 2: Fee & Joining Date
        fee_card, self.fee_form = self._create_card("Fee & Joining Date")
        self.fee_input = AmountLineEdit(
            placeholder="Amount in ₹",
            parent=fee_card,
        )
        self.fee_input.setMinimumHeight(34)
        self._add_form_row(self.fee_form, "Monthly fee (₹) *", self.fee_input)
        self._build_joining_date_row(fee_card, self.fee_form)
        page_layout.addWidget(fee_card)

        # Card 3: Batches
        batch_card, self.batch_form = self._create_card("Batches")
        self.batch_combo = QComboBox(batch_card)
        self.batch_combo.setMinimumHeight(34)
        self.batch_combo.currentIndexChanged.connect(
            self._on_batch_selection_changed
        )
        self._add_form_row(self.batch_form, "Assigned batch", self.batch_combo)
        self._build_batch_extra_rows(batch_card, self.batch_form)

        self.batch_hint_label = QLabel("", batch_card)
        self.batch_hint_label.setObjectName("muted")
        self.batch_hint_label.setWordWrap(True)
        self._muted_labels.append(self.batch_hint_label)
        batch_card.layout().addWidget(self.batch_hint_label)
        page_layout.addWidget(batch_card)

        # Bottom Save & Cancel buttons
        actions_row = QHBoxLayout()
        actions_row.setContentsMargins(0, 4, 0, 0)
        actions_row.setSpacing(12)
        actions_row.addStretch()

        self.cancel_button = QPushButton("Cancel", self.content_widget)
        self.cancel_button.setObjectName("secondaryButton")
        self.cancel_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_button.setMinimumHeight(40)
        self.cancel_button.clicked.connect(self.cancelled.emit)

        self.save_button = QPushButton(save_button_text, self.content_widget)
        self.save_button.setObjectName("primaryButton")
        self.save_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_button.setMinimumHeight(40)
        self.save_button.clicked.connect(self._on_save_clicked)

        actions_row.addWidget(self.cancel_button)
        actions_row.addWidget(self.save_button)
        page_layout.addLayout(actions_row)
        page_layout.addStretch()

        self.scroll_area.setWidget(self.content_widget)
        outer_layout.addWidget(self.scroll_area)

    def _create_card(self, heading_text: str) -> tuple[QFrame, QFormLayout]:
        card = QFrame(self.content_widget)
        card.setObjectName("surfaceCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 14, 20, 14)
        layout.setSpacing(8)

        heading = QLabel(heading_text, card)
        heading.setObjectName("sectionHeading")
        self._section_headings.append(heading)
        layout.addWidget(heading)

        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(18)
        form.setVerticalSpacing(8)
        layout.addLayout(form)

        self._cards.append(card)
        return card, form

    def _add_form_row(
        self,
        form: QFormLayout,
        label_text: str,
        field_widget: QWidget,
    ) -> QLabel:
        label = QLabel(label_text)
        label.setObjectName("fieldLabel")
        self._field_labels.append(label)
        form.addRow(label, field_widget)
        return label

    def _register_calendar_edit(self, date_edit: QDateEdit) -> None:
        self._calendar_edits.append(date_edit)

    def _build_joining_date_row(
        self,
        card: QFrame,
        form: QFormLayout,
    ) -> None:
        """Hook for subclasses to add editable or read-only joining date."""

    def _build_batch_extra_rows(
        self,
        card: QFrame,
        form: QFormLayout,
    ) -> None:
        """Hook for subclasses to add extra batch controls."""

    def _on_batch_selection_changed(self) -> None:
        batch_id = self.batch_combo.currentData()
        batch = self._batches_by_id.get(batch_id)
        if batch is None:
            if not self._batches_by_id:
                self.batch_hint_label.setText(
                    "No active batches available yet. You can assign a batch later."
                )
            else:
                self.batch_hint_label.setText(
                    "Optional — select a batch or leave unassigned."
                )
            return

        days = batch.get("working_days", [])
        day_text = (
            ", ".join(_WEEKDAY_NAMES[d] for d in days if 0 <= d < 7)
            or "No schedule configured"
        )
        self.batch_hint_label.setText(f"Schedule: {day_text}")

    def _on_save_clicked(self) -> None:
        raise NotImplementedError

    def _parse_subjects(self) -> list[str]:
        return [
            subject.strip()
            for subject in self.subjects_input.text().split(",")
            if subject.strip()
        ]

    def apply_theme(self, theme: ThemeTokens) -> None:
        """Apply Warm Sand theme tokens across cards, labels, and calendars."""
        card_qss = f"""
            QFrame#surfaceCard {{
                background-color: {theme.surface};
                border: 1px solid {theme.border};
                border-radius: {theme.radius_card}px;
            }}
        """
        for card in self._cards:
            card.setStyleSheet(card_qss)

        heading_qss = (
            f"font-family: '{theme.font_serif}'; font-size: 18px; "
            f"font-weight: bold; color: {theme.text_primary}; border: none;"
        )
        for heading in self._section_headings:
            heading.setStyleSheet(heading_qss)

        field_label_qss = (
            f"color: {theme.text_secondary}; font-size: 13px; "
            "font-weight: 600; border: none;"
        )
        for label in self._field_labels:
            label.setStyleSheet(field_label_qss)

        muted_qss = (
            f"color: {theme.text_muted}; font-size: 12px; border: none;"
        )
        for label in self._muted_labels:
            label.setStyleSheet(muted_qss)

        calendar_qss = f"""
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
        """
        for date_edit in self._calendar_edits:
            calendar = date_edit.calendarWidget()
            if calendar is not None:
                calendar.setStyleSheet(calendar_qss)
