
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
)

from app.modules.tuition.student_service import list_students
from app.modules.tuition.student_profile import StudentProfile
from PySide6.QtCore import Qt

class StudentDirectory(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.students = []

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Header
        header = QHBoxLayout()

        title = QLabel("Registered Students")
        title.setObjectName("cardTitle")

        self.count_label = QLabel("0 students")
        self.count_label.setObjectName("muted")

        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.count_label)

        # Search
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search students by name...")
        self.search_input.textChanged.connect(self.filter_students)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels([
            "Name",
            "Class",
            "Subjects",
            "Phone",
            "Monthly Fee",
        ])

        self.table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )

        self.table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )

        self.table.setStyleSheet("""
            QTableWidget {
                background-color: #172033;
                alternate-background-color: #1E293B;
                color: #F1F5F9;
                gridline-color: #334155;
                border: 1px solid #334155;
                selection-background-color: #334155;
                selection-color: #FFFFFF;
            }

            QHeaderView::section {
                background-color: #263449;
                color: #FFFFFF;
                padding: 8px;
                border: none;
                font-weight: bold;
            }
        """)

        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.table.cellDoubleClicked.connect(self.open_student_profile)

        layout.addLayout(header)
        layout.addWidget(self.search_input)
        layout.addWidget(self.table)

        self.refresh()

    def refresh(self):
        """Reload students from the database."""

        self.students = list_students()
        self.filter_students()

    def filter_students(self):
        """Display students matching the search text."""

        search_text = self.search_input.text().strip().casefold()

        filtered = [
            student for student in self.students
            if search_text in student["name"].casefold()
        ]

        self.count_label.setText(
            f"{len(filtered)} of {len(self.students)} students"
        )

        self.table.setRowCount(len(filtered))

        for row, student in enumerate(filtered):

            values = [
                student["name"],
                student["class_name"] or "",
                student["subjects"] or "",
                student["phone"] or "",
                f"₹{student['monthly_fee']:,}",
            ]

            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))

                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, student["id"])

                self.table.setItem(row, column, item)

    def open_student_profile(self, row, column):
        item = self.table.item(row, 0)

        if item is None:
            return

        student_id = item.data(Qt.ItemDataRole.UserRole)

        if student_id is None:
            return

        dialog = StudentProfile(student_id, self)

        if dialog.exec():
            self.refresh()
            