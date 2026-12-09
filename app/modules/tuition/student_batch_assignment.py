from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QDateEdit,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QMessageBox,
)

from PySide6.QtCore import Qt, QDate

from app.modules.tuition.student_service import list_students

from app.modules.tuition.batch_service import (
    list_batches,
    get_student_current_batch,
    assign_student_to_batch,
)


class StudentBatchAssignment(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Student Batch Assignment")
        self.setMinimumSize(900, 600)
        self.resize(1000, 650)

        self.setStyleSheet("""
            QDialog {
                background-color: #0F172A;
                color: #F1F5F9;
            }

            QLabel {
                color: #F1F5F9;
            }

            QPushButton {
                background-color: #356CCB;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 10px 16px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #477FDF;
            }

            QComboBox {
                background-color: #1E293B;
                color: white;
                border: 1px solid #334155;
                border-radius: 5px;
                padding: 8px;
            }

            QComboBox QAbstractItemView {
                background-color: #1E293B;
                color: white;
                selection-background-color: #356CCB;
                selection-color: white;
                border: 1px solid #334155;
            }

        """)

        self.students = []
        self.batches = []

        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(18)

        heading = QLabel("Student Batch Assignment")
        heading.setStyleSheet("""
            font-size: 22px;
            font-weight: bold;
        """)

        description = QLabel(
            "Assign students to batches or transfer them "
            "while preserving their assignment history."
        )

        description.setStyleSheet("color: #94A3B8;")

        layout.addWidget(heading)
        layout.addWidget(description)

        layout.addStretch()

        # Assignment controls
        controls_layout = QHBoxLayout()

        self.student_combo = QComboBox()
        self.student_combo.setMinimumWidth(220)

        self.batch_combo = QComboBox()
        self.batch_combo.setMinimumWidth(180)

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)

        self.date_edit.calendarWidget().setStyleSheet("""
            QWidget {
                background-color: #1E293B;
                color: white;
            }

            QCalendarWidget QWidget {
                background-color: #1E293B;
                color: white;
            }

            QCalendarWidget QToolButton {
                background-color: #263449;
                color: white;
                border: none;
                padding: 5px;
            }

            QCalendarWidget QAbstractItemView {
                background-color: #1E293B;
                color: white;
                selection-background-color: #356CCB;
                selection-color: white;
            }
        """)

        self.date_edit.setDisplayFormat("dd-MM-yyyy")
        self.date_edit.setDate(QDate.currentDate())

        self.date_edit.setStyleSheet("""
            QDateEdit {
                background-color: #1E293B;
                color: white;
                padding: 8px;
                border: 1px solid #334155;
                border-radius: 5px;
            }
        """)

        controls_layout.addWidget(
            QLabel("Student:")
        )
        controls_layout.addWidget(self.student_combo)

        controls_layout.addWidget(
            QLabel("Batch:")
        )
        controls_layout.addWidget(self.batch_combo)

        controls_layout.addWidget(
            QLabel("Effective Date:")
        )
        controls_layout.addWidget(self.date_edit)

        layout.addLayout(controls_layout)

        # Student assignment table
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels([
            "Student Name",
            "Class",
            "Current Batch",
            "Assignment Status",
        ])

        self.table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )

        self.table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )

        self.table.setAlternatingRowColors(True)

        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.table.setStyleSheet("""
            QTableWidget {
                background-color: #172033;
                alternate-background-color: #1E293B;
                color: white;
                gridline-color: #334155;
                border: none;
            }

            QHeaderView::section {
                background-color: #263449;
                color: white;
                padding: 8px;
                border: none;
                font-weight: bold;
            }
        """)

        layout.addWidget(self.table)

        self.assign_button = QPushButton("Assign / Transfer Student")
        self.assign_button.clicked.connect(self.assign_student)

        layout.addWidget(self.assign_button)

        layout.addStretch()

    def load_data(self):
        """Load active students and available batches."""

        try:
            self.students = [
                student
                for student in list_students()
                if student["is_active"]
            ]

            self.batches = list_batches(active_only=True)

            self.student_combo.clear()
            self.batch_combo.clear()

            for student in self.students:
                self.student_combo.addItem(
                    student["name"],
                    student["id"]
                )

            for batch in self.batches:
                self.batch_combo.addItem(
                    batch["name"],
                    batch["id"]
                )

            self.table.setRowCount(len(self.students))

            for row, student in enumerate(self.students):
                current_batch = get_student_current_batch(
                    student["id"]
                )

                batch_name = (
                    current_batch["batch_name"]
                    if current_batch
                    else "Not Assigned"
                )

                values = [
                    student["name"],
                    student["class_name"],
                    batch_name,
                    "Assigned" if current_batch else "Not Assigned",
                ]

                for column, value in enumerate(values):
                    item = QTableWidgetItem(str(value))
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter
                    )
                    self.table.setItem(row, column, item)

        except Exception as error:
            QMessageBox.warning(
                self,
                "Error",
                str(error)
            )

    def assign_student(self):
        """Assign or transfer a student to a batch."""

        student_id = self.student_combo.currentData()
        batch_id = self.batch_combo.currentData()

        if student_id is None:
            QMessageBox.warning(
                self,
                "Missing Student",
                "Please select a student."
            )
            return

        if batch_id is None:
            QMessageBox.warning(
                self,
                "Missing Batch",
                "Please select a batch."
            )
            return

        start_date = self.date_edit.date().toString(
            "yyyy-MM-dd"
        )

        try:
            current_batch = get_student_current_batch(student_id)

            if current_batch:
                confirmation = QMessageBox.question(
                    self,
                    "Confirm Transfer",
                    f"This student is currently assigned to "
                    f"{current_batch['batch_name']}.\n\n"
                    f"Transfer to the selected batch?"
                )

                if confirmation != QMessageBox.StandardButton.Yes:
                    return

            assign_student_to_batch(
                student_id=student_id,
                batch_id=batch_id,
                start_date=start_date,
            )

            QMessageBox.information(
                self,
                "Success",
                "Student batch assignment saved successfully."
            )

            self.load_data()

        except Exception as error:
            QMessageBox.warning(
                self,
                "Assignment Error",
                str(error)
            )
