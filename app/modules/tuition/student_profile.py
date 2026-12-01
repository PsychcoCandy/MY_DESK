
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QFormLayout,
    QLabel,
    QPushButton,
)

from app.modules.tuition.student_service import get_student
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

        edit_button = QPushButton("Edit Profile")
        edit_button.clicked.connect(self.edit_profile)

        close_button = QPushButton("Close")
        close_button.clicked.connect(self.accept)

        layout.addWidget(edit_button)
        layout.addWidget(close_button)

    def edit_profile(self):

        dialog = StudentEditForm(self.student_id, self)

        if dialog.exec():
            self.accept()
