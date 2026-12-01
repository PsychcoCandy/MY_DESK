from app.modules.tuition.payment_service import (
    preview_monthly_fee_waiver,
    waive_monthly_fees,
)
from datetime import date

from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QLineEdit,
    QPushButton,
    QFrame,
    QMessageBox
)


class BulkFeeWaiver(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setStyleSheet("""
            QComboBox, QLineEdit {
                background-color: #172033;
                color: #F1F5F9;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 9px;
            }

            QLabel#sectionTitle {
                font-size: 19px;
                font-weight: bold;
                color: white;
            }

            QLabel#fieldLabel {
                color: #CBD5E1;
                font-size: 13px;
            }

            QPushButton#previewButton {
                background-color: #356CCB;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 11px 18px;
                font-weight: bold;
            }

            QPushButton#previewButton:hover {
                background-color: #477FDF;
            }

            QPushButton#applyButton {
                background-color: #16845B;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 11px 18px;
                font-weight: bold;
            }

            QPushButton#applyButton:hover {
                background-color: #1B9B6B;
            }

        """)

        layout = QVBoxLayout(self)
        layout.setSpacing(18)

        heading = QLabel("Bulk Fee Waiver")
        heading.setObjectName("sectionTitle")

        description = QLabel(
            "Waive tuition fees for all eligible active students "
            "for a selected month."
        )
        description.setObjectName("muted")
        description.setWordWrap(True)

        # Main form card
        card = QFrame()
        card.setObjectName("moduleCard")

        form_layout = QVBoxLayout(card)
        form_layout.setContentsMargins(22, 22, 22, 22)
        form_layout.setSpacing(12)

        # Month selector
        month_label = QLabel("Select Fee Month")
        month_label.setObjectName("fieldLabel")

        self.month_selector = QComboBox()

        current_date = date.today()

        for offset in range(12):
            month_number = current_date.month - offset
            year = current_date.year

            while month_number <= 0:
                month_number += 12
                year -= 1

            month_value = f"{year}-{month_number:02d}"

            month_name = date(
                year, month_number, 1
            ).strftime("%B %Y")

            self.month_selector.addItem(
                month_name, month_value
            )

        # Waiver reason
        reason_label = QLabel("Reason (Optional)")
        reason_label.setObjectName("fieldLabel")

        self.reason_input = QLineEdit()
        self.reason_input.setPlaceholderText(
            "Example: December holiday fee waiver"
        )

        # Preview button
        self.preview_button = QPushButton("Preview Waiver")
        self.preview_button.setObjectName("previewButton")

        self.apply_button = QPushButton("Apply Bulk Waiver")
        self.apply_button.setObjectName("applyButton")
        self.apply_button.setCursor(Qt.CursorShape.PointingHandCursor)

        # Connect buttons
        self.preview_button.clicked.connect(self.show_preview)
        self.apply_button.clicked.connect(self.apply_waiver)

        self.preview_result = QLabel(
            "Select a month and click Preview Waiver to see the summary."
        )
        self.preview_result.setObjectName("muted")
        self.preview_result.setWordWrap(True)

        form_layout.addWidget(month_label)
        form_layout.addWidget(self.month_selector)
        form_layout.addWidget(reason_label)
        form_layout.addWidget(self.reason_input)
        form_layout.addSpacing(8)

        form_layout.addWidget(self.preview_button)
        form_layout.addWidget(self.apply_button)
        form_layout.addWidget(self.preview_result)

        layout.addWidget(heading)
        layout.addWidget(description)
        layout.addWidget(card)
        layout.addStretch()

        self.preview_button.clicked.connect(self.show_preview)

    def show_preview(self):
        fee_month = self.month_selector.currentData()

        try:
            result = preview_monthly_fee_waiver(fee_month)

            self.preview_result.setText(
                f"Preview for {result['fee_month']}\n\n"
                f"Students to receive waiver: "
                f"{result['students_to_waive']}\n"
                f"Total waiver amount: "
                f"₹{result['total_amount']:,.2f}\n"
                f"New dues to be generated: "
                f"{result['dues_to_generate']}"
            )

        except (ValueError, Exception) as error:
            self.preview_result.setText(
                f"Could not generate preview: {error}"
            )

    def apply_waiver(self):
        fee_month = self.month_selector.currentData()
        reason = self.reason_input.text().strip() or None

        try:
            # Generate a fresh preview before applying.
            preview = preview_monthly_fee_waiver(fee_month)

            if preview["students_to_waive"] == 0:
                QMessageBox.information(
                    self,
                    "Nothing to Waive",
                    "There are no outstanding fees to waive for this month."
                )
                return

            confirmation = QMessageBox.question(
                self,
                "Confirm Bulk Fee Waiver",
                (
                    f"Apply fee waiver for {fee_month}?\n\n"
                    f"Students affected: "
                    f"{preview['students_to_waive']}\n"
                    f"Total waiver amount: "
                    f"₹{preview['total_amount']:,.2f}\n\n"
                    "This action will modify student fee records."
                ),
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )

            if confirmation != QMessageBox.StandardButton.Yes:
                return

            result = waive_monthly_fees(fee_month, reason)

            QMessageBox.information(
                self,
                "Waiver Applied",
                (
                    "Bulk fee waiver applied successfully!\n\n"
                    f"Students affected: {result['students_waived']}\n"
                    f"Total waived: ₹{result['total_waived']:,.2f}\n"
                    f"New dues generated: {result['dues_generated']}"
                )
            )

            self.show_preview()

        except Exception as error:
            QMessageBox.critical(
                self,
                "Fee Waiver Error",
                f"Could not apply the fee waiver:\n{error}"
            )
