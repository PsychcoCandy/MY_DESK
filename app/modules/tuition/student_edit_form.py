
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QHBoxLayout,
    QMessageBox,
)

from app.modules.tuition.student_service import (
    get_student,
    update_student,
)
from app.ui.components import AmountLineEdit, parse_amount_text


class StudentEditForm(QDialog):

    def __init__(self, student_id, parent=None):
        super().__init__(parent)

        self.student_id = student_id

        self.setWindowTitle("Edit Student")
        self.setMinimumWidth(420)

        self.setStyleSheet("""
            QDialog {
                background-color: #0F172A;
                color: #F1F5F9;
            }

            QLabel {
                color: #F1F5F9;
                font-size: 14px;
            }

            QLineEdit {
                background-color: #1E293B;
                color: #F8FAFC;
                border: 1px solid #475569;
                border-radius: 5px;
                padding: 8px;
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
        """)

        student = get_student(student_id)

        if not student:
            QMessageBox.warning(
                self,
                "Student Not Found",
                "This student could not be found."
            )
            self.reject()
            return

        layout = QVBoxLayout(self)

        title = QLabel("Edit Student Details")
        title.setObjectName("cardTitle")
        layout.addWidget(title)

        form = QFormLayout()

        self.name_input = QLineEdit(student["name"])
        self.class_input = QLineEdit(student["class_name"] or "")
        self.school_input = QLineEdit(student["school"] or "")
        self.subjects_input = QLineEdit(student["subjects"] or "")
        self.phone_input = QLineEdit(student["phone"] or "")
        self.fee_input = AmountLineEdit(
            placeholder="Amount in ₹",
            initial_text=str(student["monthly_fee"]),
            parent=self,
        )

        self.subjects_input.setPlaceholderText(
            "Separate subjects with commas"
        )

        form.addRow("Name:", self.name_input)
        form.addRow("Class:", self.class_input)
        form.addRow("School:", self.school_input)
        form.addRow("Subjects:", self.subjects_input)
        form.addRow("Phone:", self.phone_input)
        form.addRow("Monthly Fee (₹):", self.fee_input)

        layout.addLayout(form)

        buttons = QHBoxLayout()

        save_button = QPushButton("Save Changes")
        cancel_button = QPushButton("Cancel")

        save_button.clicked.connect(self.save_changes)
        cancel_button.clicked.connect(self.reject)

        buttons.addWidget(cancel_button)
        buttons.addWidget(save_button)

        layout.addLayout(buttons)

    def save_changes(self):

        try:
            monthly_fee = parse_amount_text(
                self.fee_input.text(),
                field_name="Monthly fee",
                allow_zero=True,
            )

            update_student(
                self.student_id,
                self.name_input.text(),
                self.class_input.text(),
                self.school_input.text(),
                self.subjects_input.text().split(","),
                self.phone_input.text(),
                monthly_fee,
            )

        except ValueError as error:
            QMessageBox.warning(
                self,
                "Invalid Details",
                str(error)
            )
            return

        QMessageBox.information(
            self,
            "Success",
            "Student details updated successfully!"
        )

        self.accept()
