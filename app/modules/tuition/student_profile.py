"""Student Profile page (StudentProfile) inside the MY DESK page router."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.modules.tuition.attendance_service import (
    get_student_attendance_summary,
)
from app.modules.tuition.batch_service import get_student_current_batch
from app.modules.tuition.payment_service import (
    get_student_fee_summary,
    list_student_payment_history,
)
from app.modules.tuition.record_payment_dialog import RecordPaymentDialog
from app.modules.tuition.student_service import (
    get_student,
    set_student_active_status,
)
from app.ui.components import PageHeader, StatCard
from app.ui.formatting import format_inr
from app.ui.styles import build_table_stylesheet
from app.ui.theme import ThemeTokens, get_theme, get_theme_manager


class StudentProfile(QWidget):
    """Fixed Warm Sand page showing student details, fees, attendance, and history."""

    back_requested = Signal()
    edit_requested = Signal(int)
    status_changed = Signal(int, bool)

    def __init__(
        self,
        student_id: int | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.student_id: int | None = None
        self._is_active = True
        self._current_fee_status = "No dues"

        self.setObjectName("pageCanvas")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self._cards: list[QFrame] = []
        self._section_headings: list[QLabel] = []
        self._detail_caption_labels: list[QLabel] = []
        self.detail_value_labels: dict[str, QLabel] = {}
        self.fee_stat_cards: dict[str, StatCard] = {}
        self.fee_value_labels: dict[str, QLabel] = {}
        self.attendance_stat_cards: dict[str, StatCard] = {}

        self._build_ui()
        self.apply_theme(get_theme())
        get_theme_manager().theme_changed.connect(self.apply_theme)
        self.load_student(student_id)

    def _build_ui(self) -> None:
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
        page_layout.setContentsMargins(32, 24, 32, 24)
        page_layout.setSpacing(16)

        self.page_header = PageHeader(
            title="Student Profile",
            subtitle="",
            show_back=True,
            actions=[
                ("Edit", self.edit_profile, False),
                ("+ Record payment", self.open_payment_dialog, True),
            ],
            parent=self.content_widget,
        )
        self.page_header.back_clicked.connect(self.back_requested.emit)
        self.edit_button = self.page_header.action_buttons[0]
        self.record_button = self.page_header.action_buttons[1]
        page_layout.addWidget(self.page_header)

        # Card 1: Student Details
        self.details_card = self._create_card()
        details_header = QHBoxLayout()
        details_heading = QLabel("Student Details", self.details_card)
        self._section_headings.append(details_heading)

        self.status_button = QPushButton(
            "Mark Student Inactive",
            self.details_card,
        )
        self.status_button.setObjectName("secondaryButton")
        self.status_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.status_button.setMinimumHeight(34)
        self.status_button.clicked.connect(self.toggle_student_status)

        details_header.addWidget(details_heading)
        details_header.addStretch()
        details_header.addWidget(self.status_button)
        self.details_card.layout().addLayout(details_header)

        details_grid = QGridLayout()
        details_grid.setContentsMargins(0, 4, 0, 0)
        details_grid.setHorizontalSpacing(24)
        details_grid.setVerticalSpacing(10)

        detail_fields = [
            ("Class", "class_name"),
            ("School", "school"),
            ("Subjects", "subjects"),
            ("Phone", "phone"),
            ("Monthly Fee", "monthly_fee"),
            ("Joining Date", "joining_date"),
            ("Current Batch", "batch"),
            ("Status", "status"),
        ]
        for idx, (label_text, key) in enumerate(detail_fields):
            row = idx // 2
            col_offset = (idx % 2) * 2

            caption = QLabel(f"{label_text}:", self.details_card)
            value = QLabel("—", self.details_card)
            value.setWordWrap(True)

            self._detail_caption_labels.append(caption)
            self.detail_value_labels[key] = value

            details_grid.addWidget(caption, row, col_offset)
            details_grid.addWidget(value, row, col_offset + 1)

        details_grid.setColumnStretch(1, 1)
        details_grid.setColumnStretch(3, 1)
        self.details_card.layout().addLayout(details_grid)
        page_layout.addWidget(self.details_card)

        # Card 2: Fee Status
        self.fee_card = self._create_card()
        fee_header = QHBoxLayout()
        fee_heading = QLabel("Fee Status", self.fee_card)
        self._section_headings.append(fee_heading)
        self.fee_status_label = QLabel("No dues", self.fee_card)
        fee_header.addWidget(fee_heading)
        fee_header.addStretch()
        fee_header.addWidget(self.fee_status_label)
        self.fee_card.layout().addLayout(fee_header)

        fee_stats_row = QHBoxLayout()
        fee_stats_row.setSpacing(12)
        fee_specs = [
            ("total_dues", "Total Fees", "text_primary"),
            ("total_waived", "Waived", "text_primary"),
            ("total_received", "Received", "good"),
            ("outstanding", "Outstanding", "bad"),
            ("advance_balance", "Advance", "info"),
        ]
        for key, label, token in fee_specs:
            card = StatCard(
                label=label,
                value=format_inr(0),
                color_token=token,
                parent=self.fee_card,
            )
            self.fee_stat_cards[key] = card
            self.fee_value_labels[key] = card.value_widget
            fee_stats_row.addWidget(card, 1)

        self.fee_card.layout().addLayout(fee_stats_row)
        page_layout.addWidget(self.fee_card)

        # Card 3: Attendance Summary
        self.attendance_card = self._create_card()
        att_header = QHBoxLayout()
        att_heading = QLabel("Attendance Summary", self.attendance_card)
        self._section_headings.append(att_heading)
        self.attendance_note_label = QLabel(
            "No attendance recorded yet",
            self.attendance_card,
        )
        att_header.addWidget(att_heading)
        att_header.addStretch()
        att_header.addWidget(self.attendance_note_label)
        self.attendance_card.layout().addLayout(att_header)

        att_stats_row = QHBoxLayout()
        att_stats_row.setSpacing(12)
        att_specs = [
            ("percentage", "Attendance Rate", "accent"),
            ("present", "Present", "good"),
            ("absent", "Absent", "bad"),
            ("leave", "Leave", "warn"),
        ]
        for key, label, token in att_specs:
            card = StatCard(
                label=label,
                value="—",
                color_token=token,
                parent=self.attendance_card,
            )
            self.attendance_stat_cards[key] = card
            att_stats_row.addWidget(card, 1)

        self.attendance_card.layout().addLayout(att_stats_row)
        page_layout.addWidget(self.attendance_card)

        # Card 4: Payment History
        self.history_card = self._create_card()
        history_header = QHBoxLayout()
        history_heading = QLabel("Payment History", self.history_card)
        self._section_headings.append(history_heading)
        self.history_count_label = QLabel("0 payments", self.history_card)
        history_header.addWidget(history_heading)
        history_header.addStretch()
        history_header.addWidget(self.history_count_label)
        self.history_card.layout().addLayout(history_header)

        self.payment_table = QTableWidget(self.history_card)
        self.payment_table.setColumnCount(4)
        self.payment_table.setHorizontalHeaderLabels([
            "Date",
            "Amount",
            "Notes",
            "Payment ID",
        ])
        self.payment_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.payment_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.payment_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self.payment_table.setAlternatingRowColors(True)
        self.payment_table.setDragEnabled(False)
        self.payment_table.setDragDropMode(
            QTableWidget.DragDropMode.NoDragDrop
        )
        self.payment_table.verticalHeader().setVisible(False)
        self.payment_table.verticalHeader().setDefaultSectionSize(40)
        self.payment_table.setMinimumHeight(200)

        header = self.payment_table.horizontalHeader()
        header.setSectionsMovable(False)
        header.setMinimumSectionSize(72)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setStretchLastSection(False)

        self.history_card.layout().addWidget(self.payment_table)
        page_layout.addWidget(self.history_card)
        page_layout.addStretch()

        self.scroll_area.setWidget(self.content_widget)
        outer_layout.addWidget(self.scroll_area)

    def _create_card(self) -> QFrame:
        card = QFrame(self.content_widget)
        card.setObjectName("surfaceCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(12)

        self._cards.append(card)
        return card

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not event.spontaneous() and self.student_id is not None:
            self.refresh()

    def load_student(self, student_id: int | None) -> bool:
        """Load the specified student's full profile, fees, and attendance."""
        self.student_id = student_id
        return self.refresh()

    def refresh(self) -> bool:
        """Reload all profile cards from services for the current student."""
        if self.student_id is None:
            self._show_empty_state("Select a student to view their profile.")
            return False

        student = get_student(self.student_id)
        if not student:
            self._show_empty_state("Student not found.")
            return False

        self.edit_button.setEnabled(True)
        self.record_button.setEnabled(True)
        self.status_button.setEnabled(True)

        self._is_active = bool(student["is_active"])
        status_text = "Active" if self._is_active else "Inactive"

        self.page_header.set_title(student["name"])
        subtitle_parts = [
            part
            for part in (student["class_name"], student["school"], status_text)
            if part
        ]
        self.page_header.set_subtitle("  •  ".join(subtitle_parts))

        current_batch = get_student_current_batch(self.student_id)
        batch_text = (
            current_batch["batch_name"] if current_batch else "Not assigned"
        )

        self.detail_value_labels["class_name"].setText(
            student["class_name"] or "—"
        )
        self.detail_value_labels["school"].setText(student["school"] or "—")
        self.detail_value_labels["subjects"].setText(
            student["subjects"] or "—"
        )
        self.detail_value_labels["phone"].setText(student["phone"] or "—")
        self.detail_value_labels["monthly_fee"].setText(
            format_inr(student["monthly_fee"])
        )
        self.detail_value_labels["joining_date"].setText(
            student["joining_date"] or "—"
        )
        self.detail_value_labels["batch"].setText(batch_text)
        self.detail_value_labels["status"].setText(status_text)

        self.update_status_button(self._is_active)
        self.refresh_fee_summary()
        self.refresh_attendance_summary()
        self.refresh_payment_history()
        self._apply_status_colors(get_theme())
        return True

    def _show_empty_state(self, message: str) -> None:
        self.page_header.set_title("Student Profile")
        self.page_header.set_subtitle(message)
        self.edit_button.setEnabled(False)
        self.record_button.setEnabled(False)
        self.status_button.setEnabled(False)
        for label in self.detail_value_labels.values():
            label.setText("—")
        for key, card in self.fee_stat_cards.items():
            card.set_value(format_inr(0))
        for card in self.attendance_stat_cards.values():
            card.set_value("—")
        self.attendance_note_label.setText("No attendance recorded yet")
        self.fee_status_label.setText("—")
        self.history_count_label.setText("0 payments")
        self.payment_table.setRowCount(0)

    def refresh_fee_summary(self) -> None:
        if self.student_id is None:
            return
        summary = get_student_fee_summary(self.student_id)
        if summary is None:
            return

        self._current_fee_status = summary["status"]
        self.fee_status_label.setText(f"Status: {summary['status']}")

        self.fee_stat_cards["total_dues"].set_value(
            format_inr(summary["total_dues"]),
            color_token="text_primary",
        )
        self.fee_stat_cards["total_waived"].set_value(
            format_inr(summary["total_waived"]),
            color_token="text_primary",
        )
        self.fee_stat_cards["total_received"].set_value(
            format_inr(summary["total_received"]),
            color_token="good",
        )
        self.fee_stat_cards["outstanding"].set_value(
            format_inr(summary["outstanding"]),
            color_token="bad" if summary["outstanding"] > 0 else "good",
        )
        self.fee_stat_cards["advance_balance"].set_value(
            format_inr(summary["advance_balance"]),
            color_token="info" if summary["advance_balance"] > 0 else "text_muted",
        )
        self._apply_status_colors(get_theme())

    def refresh_attendance_summary(self) -> None:
        if self.student_id is None:
            return
        summary = get_student_attendance_summary(self.student_id)
        total = summary["total_recorded"]
        pct = float(summary["attendance_percentage"])
        pct_text = f"{int(pct)}%" if pct.is_integer() else f"{pct:.1f}%"

        self.attendance_stat_cards["percentage"].set_value(
            pct_text if summary["counted_days"] > 0 else "—"
        )
        self.attendance_stat_cards["present"].set_value(
            str(summary["present_days"])
        )
        self.attendance_stat_cards["absent"].set_value(
            str(summary["absent_days"])
        )
        self.attendance_stat_cards["leave"].set_value(
            str(summary["leave_days"])
        )

        if total == 0:
            self.attendance_note_label.setText("No attendance recorded yet")
        else:
            session_word = "session" if total == 1 else "sessions"
            self.attendance_note_label.setText(
                f"Based on {total} recorded {session_word}"
            )

    def refresh_payment_history(self) -> None:
        if self.student_id is None:
            return
        history = list_student_payment_history(self.student_id)
        count = len(history)
        payment_word = "payment" if count == 1 else "payments"
        self.history_count_label.setText(f"{count} {payment_word}")

        self.payment_table.setRowCount(count)
        for row_index, payment in enumerate(history):
            date_item = QTableWidgetItem(
                datetime.strptime(
                    payment["payment_date"], "%Y-%m-%d"
                ).strftime("%d-%m-%Y")
            )
            amount_item = QTableWidgetItem(format_inr(payment["amount"]))
            amount_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            notes_item = QTableWidgetItem(payment["notes"] or "—")
            id_item = QTableWidgetItem(str(payment["id"]))
            id_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )

            self.payment_table.setItem(row_index, 0, date_item)
            self.payment_table.setItem(row_index, 1, amount_item)
            self.payment_table.setItem(row_index, 2, notes_item)
            self.payment_table.setItem(row_index, 3, id_item)

    def edit_profile(self) -> None:
        if self.student_id is not None:
            self.edit_requested.emit(self.student_id)

    def open_payment_dialog(self) -> None:
        if self.student_id is None:
            return
        summary = get_student_fee_summary(self.student_id)
        if summary is None:
            QMessageBox.warning(
                self,
                "Student Not Found",
                "This student could not be found.",
            )
            return

        dialog = RecordPaymentDialog(
            [summary],
            selected_student_id=self.student_id,
            lock_student=True,
            parent=self,
        )
        if dialog.exec():
            self.refresh_fee_summary()
            self.refresh_payment_history()

    def update_status_button(self, is_active: bool) -> None:
        if is_active:
            self.status_button.setText("Mark Student Inactive")
            self.status_button.setObjectName("dangerButton")
        else:
            self.status_button.setText("Reactivate Student")
            self.status_button.setObjectName("successButton")

        self.status_button.style().unpolish(self.status_button)
        self.status_button.style().polish(self.status_button)

    def toggle_student_status(self) -> None:
        if self.student_id is None:
            return

        student = get_student(self.student_id)
        if not student:
            QMessageBox.warning(
                self,
                "Student Not Found",
                "This student could not be found.",
            )
            return

        currently_active = bool(student["is_active"])
        if currently_active:
            title = "Deactivate Student"
            message = (
                "Are you sure you want to mark this student inactive?\n\n"
                "Previous fees, payments and records will be preserved."
            )
        else:
            title = "Reactivate Student"
            message = "Do you want to reactivate this student?"

        confirmation = QMessageBox.question(
            self,
            title,
            message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirmation != QMessageBox.StandardButton.Yes:
            return

        try:
            new_status = not currently_active
            set_student_active_status(self.student_id, new_status)
            self.refresh()
            self.status_changed.emit(self.student_id, new_status)
            QMessageBox.information(
                self,
                "Status Updated",
                "Student status updated successfully.",
            )
        except Exception as error:
            QMessageBox.critical(
                self,
                "Status Error",
                f"Could not update student status:\n{error}",
            )

    def _apply_status_colors(self, theme: ThemeTokens) -> None:
        status_label = self.detail_value_labels.get("status")
        if status_label is not None:
            status_color = theme.good if self._is_active else theme.bad
            status_label.setStyleSheet(
                f"color: {status_color}; font-size: 13px; "
                "font-weight: 700; border: none;"
            )

        fee_color_map = {
            "Paid": theme.good,
            "Partial": theme.warn,
            "Unpaid": theme.bad,
            "Advance": theme.info,
            "No dues": theme.text_muted,
        }
        fee_color = fee_color_map.get(
            self._current_fee_status, theme.text_primary
        )
        self.fee_status_label.setStyleSheet(
            f"color: {fee_color}; font-size: 13px; "
            "font-weight: 700; border: none;"
        )

    def apply_theme(self, theme: ThemeTokens) -> None:
        """Apply Warm Sand theme tokens across all profile cards and table."""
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

        caption_qss = (
            f"color: {theme.text_muted}; font-size: 13px; "
            "font-weight: 600; border: none;"
        )
        for label in self._detail_caption_labels:
            label.setStyleSheet(caption_qss)

        value_qss = (
            f"color: {theme.text_primary}; font-size: 13px; "
            "font-weight: 500; border: none;"
        )
        for key, label in self.detail_value_labels.items():
            if key != "status":
                label.setStyleSheet(value_qss)

        muted_qss = (
            f"color: {theme.text_muted}; font-size: 12px; border: none;"
        )
        self.attendance_note_label.setStyleSheet(muted_qss)
        self.history_count_label.setStyleSheet(muted_qss)
        self.payment_table.setStyleSheet(build_table_stylesheet(theme))
        self._apply_status_colors(theme)
