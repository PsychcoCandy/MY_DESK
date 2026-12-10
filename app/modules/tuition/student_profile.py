
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QFormLayout,
    QLabel,
    QPushButton,
    QInputDialog,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView
)

from datetime import datetime

from app.modules.tuition.student_service import (
    get_student,
    set_student_active_status
)

from app.modules.tuition.payment_service import (
    get_student_fee_summary,
    record_payment,
    list_student_payment_history
)
from app.modules.tuition.student_edit_form import StudentEditForm

class StudentProfile(QDialog):

    def __init__(self, student_id, parent=None):
        super().__init__(parent)
        self.student_id = student_id

        self.setWindowTitle("Student Profile")
        self.setMinimumWidth(400)

        self.setStyleSheet("""
            QDialog {
                background-color: #0F172A;
                color: #F1F5F9;
            }

            QLabel {
                color: #F1F5F9;
                font-size: 14px;
            }

            QPushButton {
                background-color: #334155;
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 9px 18px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #475569;
            }

            QPushButton#recordButton {
                background-color: #16845B;
                color: white;
            }

            QPushButton#recordButton:hover {
                background-color: #1B9B6B;
            }

            QPushButton#editButton {
                background-color: #356CCB;
                color: white;
            }

            QPushButton#editButton:hover {
                background-color: #477FDF;
            }

            QPushButton#closeButton {
                background-color: #334155;
                color: white;
            }

            QPushButton#closeButton:hover {
                background-color: #475569;
            }

            QPushButton#inactiveButton {
                background-color: #B45309;
                color: white;
            }

            QPushButton#inactiveButton:hover {
                background-color: #D97706;
            }

            QPushButton#reactivateButton {
                background-color: #16845B;
                color: white;
            }

            QPushButton#reactivateButton:hover {
                background-color: #1B9B6B;
            }

        """)

        student = get_student(student_id)

        layout = QVBoxLayout(self)

        if not student:
            layout.addWidget(QLabel("Student not found."))
            return

        title = QLabel(student["name"])
        title.setObjectName("cardTitle")

        layout.addWidget(title)

        details = QFormLayout()

        details.addRow("Class:", QLabel(student["class_name"] or "—"))
        details.addRow("School:", QLabel(student["school"] or "—"))
        details.addRow("Subjects:", QLabel(student["subjects"] or "—"))
        details.addRow("Phone:", QLabel(student["phone"] or "—"))
        details.addRow(
            "Monthly Fee:",
            QLabel(f"₹{student['monthly_fee']:,}")
        )
        details.addRow(
            "Joining Date:",
            QLabel(student["joining_date"] or "—")
        )
        details.addRow(
            "Status:",
            QLabel("Active" if student["is_active"] else "Inactive")
        )

        layout.addLayout(details)

        # Student Status Management
        self.status_button = QPushButton()
        self.status_button.clicked.connect(self.toggle_student_status)

        layout.addWidget(self.status_button)

        self.update_status_button(student["is_active"])

        # Fee Summary
        fee_title = QLabel("Fee Summary")
        fee_title.setObjectName("cardTitle")
        layout.addWidget(fee_title)

        self.fee_details = QFormLayout()
        self.fee_value_labels = {}

        fee_fields = [
            ("Total Fees:", "total_dues"),
            ("Total Waived:", "total_waived"),
            ("Payments Received:", "total_received"),
            ("Outstanding:", "outstanding"),
            ("Advance Balance:", "advance_balance"),
        ]

        for label, key in fee_fields:
            value_label = QLabel("₹0.00")
            self.fee_value_labels[key] = value_label
            self.fee_details.addRow(label, value_label)

        layout.addLayout(self.fee_details)

        self.refresh_fee_summary()

        # Payment History
        history_title = QLabel("Payment History")
        history_title.setObjectName("cardTitle")
        layout.addWidget(history_title)

        self.payment_table = QTableWidget()
        self.payment_table.setColumnCount(4)

        self.payment_table.setHorizontalHeaderLabels([
            "Date",
            "Amount",
            "Notes",
            "Payment ID"
        ])

        self.payment_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )

        self.payment_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )

        self.payment_table.setAlternatingRowColors(True)

        self.payment_table.setStyleSheet("""
            QTableWidget {
                background-color: #1E293B;
                alternate-background-color: #263449;
                color: #F1F5F9;
                gridline-color: #334155;
                border: none;
                border-radius: 8px;
            }

            QHeaderView::section {
                background-color: #334155;
                color: #F1F5F9;
                padding: 9px;
                border: none;
                font-weight: bold;
            }

            QTableWidget::item {
                padding: 7px;
            }

            QTableWidget::item:selected {
                background-color: #356CCB;
                color: white;
            }
        """)

        self.payment_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )

        self.payment_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )

        self.payment_table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )

        self.payment_table.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )

        self.payment_table.setMinimumHeight(160)

        layout.addWidget(self.payment_table)

        self.refresh_payment_history()

        record_button = QPushButton("Record Payment")
        record_button.setObjectName("recordButton")
        record_button.clicked.connect(self.open_payment_dialog)

        layout.addWidget(record_button)

        edit_button = QPushButton("Edit Profile")
        edit_button.setObjectName("editButton")
        edit_button.clicked.connect(self.edit_profile)

        close_button = QPushButton("Close")
        close_button.setObjectName("closeButton")
        close_button.clicked.connect(self.accept)

        layout.addWidget(edit_button)
        layout.addWidget(close_button)

    def edit_profile(self):

        dialog = StudentEditForm(self.student_id, self)

        if dialog.exec():
            self.accept()

    def refresh_fee_summary(self):
        summary = get_student_fee_summary(self.student_id)

        for key, label in self.fee_value_labels.items():
            label.setText(f"₹{summary[key]:,.2f}")

    def refresh_payment_history(self):

        history = list_student_payment_history(self.student_id)

        self.payment_table.setRowCount(len(history))

        for row_index, payment in enumerate(history):

            self.payment_table.setItem(
                row_index,
                0,
                QTableWidgetItem(
                    datetime.strptime(
                        payment["payment_date"], "%Y-%m-%d"
                    ).strftime("%d-%m-%Y")
                )
            )

            self.payment_table.setItem(
                row_index,
                1,
                QTableWidgetItem(
                    f"₹{payment['amount']:,}"
                )
            )

            self.payment_table.setItem(
                row_index,
                2,
                QTableWidgetItem(payment["notes"] or "—")
            )

            self.payment_table.setItem(
                row_index,
                3,
                QTableWidgetItem(str(payment["id"]))
            )

    def open_payment_dialog(self):

        amount, accepted = QInputDialog.getInt(
            self,
            "Record Payment",
            "Enter amount received (₹):",
            1,
            1,
            10000000,
            1
        )

        if not accepted:
            return

        notes, accepted = QInputDialog.getText(
            self,
            "Payment Notes",
            "Payment note (optional):"
        )

        if not accepted:
            return

        try:
            record_payment(
                self.student_id,
                amount,
                notes=notes.strip() or None
            )

            self.refresh_fee_summary()
            self.refresh_payment_history()

            QMessageBox.information(
                self,
                "Payment Recorded",
                f"₹{amount:,.2f} recorded successfully!"
            )

        except Exception as error:
            QMessageBox.critical(
                self,
                "Payment Error",
                f"Could not record payment:\n{error}"
            )


    def update_status_button(self, is_active):
        if is_active:
            self.status_button.setText("Mark Student Inactive")
            self.status_button.setObjectName("inactiveButton")
        else:
            self.status_button.setText("Reactivate Student")
            self.status_button.setObjectName("reactivateButton")

        # Reapply the stylesheet after changing the object name.
        self.status_button.style().unpolish(self.status_button)
        self.status_button.style().polish(self.status_button)

    def toggle_student_status(self):

        student = get_student(self.student_id)

        if not student:
            QMessageBox.warning(
                self,
                "Student Not Found",
                "This student could not be found."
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
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if confirmation != QMessageBox.StandardButton.Yes:
            return

        try:
            set_student_active_status(
                self.student_id,
                not currently_active
            )

            self.update_status_button(not currently_active)

            QMessageBox.information(
                self,
                "Status Updated",
                "Student status updated successfully."
            )

            self.accept()

        except Exception as error:
            QMessageBox.critical(
                self,
                "Status Error",
                f"Could not update student status:\n{error}"
            )
