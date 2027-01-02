"""Themed popup dialog for recording a tuition fee payment."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.modules.tuition.payment_service import record_payment
from app.ui.components import AmountLineEdit, parse_amount_text
from app.ui.formatting import format_inr
from app.ui.styles import build_app_stylesheet
from app.ui.theme import get_theme


class RecordPaymentDialog(QDialog):
    """Small themed popup dialog for recording a tuition fee payment."""

    def __init__(
        self,
        summaries: list[dict],
        selected_student_id: int | None = None,
        lock_student: bool = False,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._summaries_by_id = {
            item["student_id"]: item for item in summaries
        }

        self.setWindowTitle("Record Payment")
        self.setMinimumWidth(420)
        self.setModal(True)

        self._build_ui(summaries, selected_student_id, lock_student)
        self.setStyleSheet(build_app_stylesheet(get_theme()))

    def _build_ui(
        self,
        summaries: list[dict],
        selected_student_id: int | None,
        lock_student: bool,
    ) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        heading = QLabel("Record Payment")
        heading.setObjectName("cardTitle")
        layout.addWidget(heading)

        form = QFormLayout()
        form.setSpacing(12)

        self.student_combo = QComboBox()
        for student in summaries:
            display_name = student["name"]
            if not student.get("is_active", True):
                display_name = f"{display_name} (Inactive)"
            self.student_combo.addItem(display_name, student["student_id"])

        if selected_student_id is not None:
            idx = self.student_combo.findData(selected_student_id)
            if idx >= 0:
                self.student_combo.setCurrentIndex(idx)

        self.student_combo.setEnabled(not lock_student)

        self.balance_hint = QLabel()
        self.balance_hint.setObjectName("muted")

        self.amount_input = AmountLineEdit(
            placeholder="Amount in ₹",
            parent=self,
        )
        self.amount_input.setMinimumHeight(38)

        self.notes_input = QLineEdit()
        self.notes_input.setPlaceholderText("Payment note (optional)")
        self.notes_input.setMinimumHeight(38)

        form.addRow("Student:", self.student_combo)
        form.addRow("Balance:", self.balance_hint)
        form.addRow("Amount (₹):", self.amount_input)
        form.addRow("Notes:", self.notes_input)

        layout.addLayout(form)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.addStretch()

        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setObjectName("secondaryButton")
        self.cancel_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_button.clicked.connect(self.reject)

        self.save_button = QPushButton("Record Payment")
        self.save_button.setObjectName("primaryButton")
        self.save_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_button.clicked.connect(self.save_payment)

        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.save_button)
        layout.addLayout(buttons)

        self.student_combo.currentIndexChanged.connect(self._on_student_changed)
        self._on_student_changed()

    def _on_student_changed(self) -> None:
        student_id = self.student_combo.currentData()
        summary = self._summaries_by_id.get(student_id)
        if not summary:
            self.balance_hint.setText("—")
            return

        outstanding = summary["outstanding"]
        advance = summary["advance_balance"]
        if outstanding > 0:
            self.balance_hint.setText(
                f"Outstanding: {format_inr(outstanding)}"
            )
        elif advance > 0:
            self.balance_hint.setText(
                f"Advance credit: {format_inr(advance)}"
            )
        else:
            self.balance_hint.setText(f"Status: {summary['status']}")

    def save_payment(self) -> None:
        student_id = self.student_combo.currentData()
        notes = self.notes_input.text().strip() or None

        try:
            amount = parse_amount_text(
                self.amount_input.text(),
                field_name="Payment amount",
                allow_zero=False,
            )
            record_payment(student_id, amount, notes=notes)
        except ValueError as error:
            QMessageBox.warning(self, "Invalid Payment", str(error))
            return
        except Exception as error:
            QMessageBox.critical(
                self,
                "Payment Error",
                f"Could not record payment:\n{error}",
            )
            return

        QMessageBox.information(
            self,
            "Payment Recorded",
            f"{format_inr(amount)} recorded successfully!",
        )
        self.accept()
