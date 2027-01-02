
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QDateEdit, QPushButton,
    QMessageBox, QFormLayout
)
from PySide6.QtCore import QDate, Qt

from app.modules.tuition.student_service import (
    find_duplicate_students,
    register_student,
)
from app.ui.components import AmountLineEdit, parse_amount_text


class StudentForm(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Add New Student")
        self.setMinimumWidth(480)

        self.setStyleSheet("""
            QDialog {
                background-color: #172235;
            }
            QLabel {
                color: #E5E7EB;
                font-size: 13px;
            }
            QLineEdit, QSpinBox, QDateEdit {
                background-color: #26364D;
                color: white;
                border: 1px solid #40536D;
                border-radius: 6px;
                padding: 9px;
                min-height: 22px;
            }
            QPushButton {
                background-color: #356CCB;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 10px 18px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #477FDF;
            }
            QPushButton#cancelButton {
                background-color: #344256;
            }
        """)

        self.build_form()

    def build_form(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(18)

        heading = QLabel("Register a Student")
        heading.setStyleSheet(
            "font-size: 22px; font-weight: bold; color: white;"
        )

        subtitle = QLabel(
            "Enter the student's details below."
        )
        subtitle.setStyleSheet("color: #94A3B8;")

        layout.addWidget(heading)
        layout.addWidget(subtitle)

        form = QFormLayout()
        form.setSpacing(13)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Student's full name")

        self.class_input = QLineEdit()
        self.class_input.setPlaceholderText("e.g. Class 8")

        self.school_input = QLineEdit()
        self.school_input.setPlaceholderText("School name")

        self.subjects_input = QLineEdit()
        self.subjects_input.setPlaceholderText(
            "e.g. English, Mathematics, Science"
        )

        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("Phone number (optional)")

        self.fee_input = AmountLineEdit(
            placeholder="Amount in ₹",
            parent=self,
        )

        self.joining_date_input = QDateEdit()
        self.joining_date_input.setCalendarPopup(True)

        self.joining_date_input.calendarWidget().setStyleSheet("""
            QCalendarWidget QWidget {
                background-color: #172033;
                color: #F1F5F9;
            }

            QCalendarWidget QToolButton {
                background-color: #263449;
                color: white;
                padding: 5px;
                border: none;
            }

            QCalendarWidget QToolButton:hover {
                background-color: #356CCB;
            }

            QCalendarWidget QSpinBox {
                background-color: #263449;
                color: white;
            }

            QCalendarWidget QAbstractItemView {
                background-color: #172033;
                color: #F1F5F9;
                selection-background-color: #356CCB;
                selection-color: white;
            }
        """)

        self.joining_date_input.setDisplayFormat("dd MMM yyyy")
        self.joining_date_input.setDate(QDate.currentDate())

        form.addRow("Student name *", self.name_input)
        form.addRow("Class", self.class_input)
        form.addRow("School", self.school_input)
        form.addRow("Subjects *", self.subjects_input)
        form.addRow("Phone", self.phone_input)
        form.addRow("Monthly fee (₹)", self.fee_input)
        form.addRow("Joining date", self.joining_date_input)

        layout.addLayout(form)

        note = QLabel("* Required fields")
        note.setStyleSheet("color: #94A3B8; font-size: 11px;")
        layout.addWidget(note)

        buttons = QHBoxLayout()

        cancel_button = QPushButton("Cancel")
        cancel_button.setObjectName("cancelButton")
        cancel_button.clicked.connect(self.reject)

        save_button = QPushButton("Save Student")
        save_button.clicked.connect(self.save_student)

        buttons.addStretch()
        buttons.addWidget(cancel_button)
        buttons.addWidget(save_button)

        layout.addLayout(buttons)

    def save_student(self):
        subjects = [
            subject.strip()
            for subject in self.subjects_input.text().split(",")
            if subject.strip()
        ]

        joining_date = (
            self.joining_date_input.date().toString("yyyy-MM-dd")
        )

        if subjects and find_duplicate_students(
            self.name_input.text(),
            self.phone_input.text().strip(),
        ):
            confirmation = QMessageBox.question(
                self,
                "Possible Duplicate Student",
                (
                    "A student with the same name and phone number "
                    "already exists.\n\n"
                    "Do you still want to register this student?"
                ),
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            )
            if confirmation != QMessageBox.StandardButton.Yes:
                return

        try:
            monthly_fee = parse_amount_text(
                self.fee_input.text(),
                field_name="Monthly fee",
                allow_zero=True,
            )

            student_id = register_student(
                name=self.name_input.text(),
                class_name=self.class_input.text().strip(),
                school=self.school_input.text().strip(),
                subjects=subjects,
                phone=self.phone_input.text().strip(),
                monthly_fee=monthly_fee,
                joining_date=joining_date,
            )

        except ValueError as error:
            QMessageBox.warning(
                self,
                "Invalid Information",
                str(error)
            )
            return

        except Exception as error:
            QMessageBox.critical(
                self,
                "Registration Failed",
                f"Could not save the student.\n\n{error}"
            )
            return

        QMessageBox.information(
            self,
            "Student Registered",
            f"Student registered successfully!\nStudent ID: {student_id}"
        )

        self.accept()
