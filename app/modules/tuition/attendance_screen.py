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
    QLineEdit,
)
from PySide6.QtCore import QDate, Qt

from app.modules.tuition.batch_service import list_batches
from app.modules.tuition.attendance_service import (
    get_batch_attendance_roster,
    mark_attendance,
)


class AttendanceScreen(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Attendance Manager")
        self.setMinimumSize(1000, 650)
        self.resize(1100, 700)

        self.setStyleSheet("""
            QDialog {
                background-color: #172235;
                color: #FFFFFF;
            }

            QLabel {
                color: #FFFFFF;
                font-size: 13px;
            }

            QComboBox, QDateEdit, QLineEdit {
                background-color: #26364D;
                color: #FFFFFF;
                border: 1px solid #40536D;
                border-radius: 5px;
                padding: 7px;
                min-height: 22px;
            }

            QComboBox QAbstractItemView {
                background-color: #26364D;
                color: #FFFFFF;
                selection-background-color: #356CCB;
                selection-color: #FFFFFF;
            }

            QCalendarWidget QWidget {
                background-color: #26364D;
                color: #FFFFFF;
            }

            QCalendarWidget QToolButton {
                background-color: #34465F;
                color: #FFFFFF;
                padding: 5px;
            }

            QCalendarWidget QAbstractItemView {
                background-color: #1D2B40;
                color: #FFFFFF;
                selection-background-color: #356CCB;
                selection-color: #FFFFFF;
            }

            QTableWidget {
                background-color: #1D2B40;
                color: #FFFFFF;
                alternate-background-color: #24344B;
                gridline-color: #40536D;
                border: 1px solid #40536D;
            }

            QHeaderView::section {
                background-color: #26364D;
                color: #FFFFFF;
                padding: 8px;
                border: 1px solid #40536D;
                font-weight: bold;
            }

            QTableWidget QComboBox {
                background-color: #26364D;
                color: #FFFFFF;
            }

            QPushButton {
                background-color: #34465F;
                color: #FFFFFF;
                border: none;
                border-radius: 5px;
                padding: 9px 16px;
            }

            QPushButton:hover {
                background-color: #456080;
            }
        """)
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)

        heading = QLabel("Attendance Manager")
        heading.setStyleSheet("""
            font-size: 22px;
            font-weight: bold;
            color: #FFFFFF;
        """)

        description = QLabel(
            "Record and manage daily student attendance by batch."
        )

        description.setStyleSheet("""
            color: #AAB8CC;
            font-size: 12px;
        """)

        main_layout.addWidget(heading)
        main_layout.addWidget(description)

        filter_layout = QHBoxLayout()

        batch_label = QLabel("Select Batch:")

        self.batch_combo = QComboBox()
        self.batch_combo.setMinimumWidth(220)

        date_label = QLabel("Attendance Date:")

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd-MM-yyyy")
        self.date_edit.setDate(QDate.currentDate())

        filter_layout.addWidget(batch_label)
        filter_layout.addWidget(self.batch_combo)

        filter_layout.addSpacing(20)

        filter_layout.addWidget(date_label)
        filter_layout.addWidget(self.date_edit)

        filter_layout.addStretch()

        main_layout.addLayout(filter_layout)

        self.attendance_table = QTableWidget()

        self.attendance_table.setColumnCount(4)

        self.attendance_table.setHorizontalHeaderLabels([
            "Student Name",
            "Class",
            "Attendance Status",
            "Notes",
        ])

        self.attendance_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.Stretch
        )

        self.attendance_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeToContents
        )

        self.attendance_table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeToContents
        )

        self.attendance_table.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.Stretch
        )

        self.attendance_table.setAlternatingRowColors(True)
        self.attendance_table.setEditTriggers(
            QTableWidget.NoEditTriggers
        )

        self.attendance_table.verticalHeader().setVisible(False)

        main_layout.addWidget(self.attendance_table)

        button_layout = QHBoxLayout()

        self.refresh_button = QPushButton("Refresh")
        self.save_button = QPushButton("Save Attendance")
        self.close_button = QPushButton("Close")

        self.refresh_button.setStyleSheet("""
            QPushButton {
                background-color: #34465F;
                color: white;
                padding: 10px 20px;
                border-radius: 5px;
            }
        """)

        self.save_button.setStyleSheet("""
            QPushButton {
                background-color: #2878D0;
                color: white;
                padding: 10px 20px;
                border-radius: 5px;
                font-weight: bold;
            }
        """)

        self.close_button.setStyleSheet("""
            QPushButton {
                background-color: #A33A3A;
                color: white;
                padding: 10px 20px;
                border-radius: 5px;
            }
        """)

        button_layout.addWidget(self.refresh_button)
        button_layout.addStretch()
        button_layout.addWidget(self.save_button)
        button_layout.addWidget(self.close_button)

        main_layout.addLayout(button_layout)

        self.load_batches()

        self.refresh_button.clicked.connect(
            self.load_roster
        )

        self.save_button.clicked.connect(
            self.save_attendance
        )

        self.close_button.clicked.connect(
            self.close
        )

        self.batch_combo.currentIndexChanged.connect(
            lambda: self.load_roster()
        )

        self.date_edit.dateChanged.connect(
            lambda: self.load_roster()
        )

        self.load_roster()


    def load_batches(self):
        """Load active batches into the batch selector."""

        self.batch_combo.clear()

        try:
            batches = list_batches(active_only=True)

            for batch in batches:
                self.batch_combo.addItem(
                    batch["name"],
                    batch["id"],
                )

        except Exception as error:
            QMessageBox.critical(
                self,
                "Error",
                f"Could not load batches:\n{error}",
            )

    def load_roster(self):
        """Load scheduled students for the selected batch and date."""

        batch_id = self.batch_combo.currentData()

        self.attendance_table.setRowCount(0)

        if batch_id is None:
            return

        attendance_date = self.date_edit.date().toString(
            "yyyy-MM-dd"
        )

        try:
            roster = get_batch_attendance_roster(
                batch_id,
                attendance_date,
            )

        except Exception as error:
            QMessageBox.critical(
                self,
                "Error",
                f"Could not load attendance roster:\n{error}",
            )
            return

        self.attendance_table.setRowCount(len(roster))

        for row, student in enumerate(roster):

            name_item = QTableWidgetItem(student["name"])
            class_item = QTableWidgetItem(
                student["class_name"] or ""
            )

            self.attendance_table.setItem(
                row, 0, name_item
            )

            self.attendance_table.setItem(
                row, 1, class_item
            )

            name_item.setData(
                Qt.UserRole,
                student["student_id"],
            )

            status_combo = QComboBox()

            status_combo.addItem("Not Marked", None)
            status_combo.addItem("Present", "present")
            status_combo.addItem("Absent", "absent")
            status_combo.addItem("Leave", "leave")

            current_status = student["status"]

            if current_status:
                status_index = status_combo.findData(
                    current_status
                )

                if status_index >= 0:
                    status_combo.setCurrentIndex(
                        status_index
                    )

            self.attendance_table.setCellWidget(
                row, 2, status_combo
            )

            notes_input = QLineEdit()
            notes_input.setPlaceholderText("Optional notes")

            notes_input.setText(
                student["notes"] or ""
            )

            self.attendance_table.setCellWidget(
                row, 3, notes_input
            )

            self.attendance_table.setRowHeight(row, 45)


    def save_attendance(self):
        """Save attendance for all marked students."""

        batch_id = self.batch_combo.currentData()

        if batch_id is None:
            QMessageBox.warning(
                self,
                "No Batch Selected",
                "Please select a batch first.",
            )
            return

        attendance_date = self.date_edit.date().toString(
            "yyyy-MM-dd"
        )

        saved_count = 0

        try:
            for row in range(self.attendance_table.rowCount()):

                name_item = self.attendance_table.item(row, 0)

                student_id = name_item.data(Qt.UserRole)

                status_combo = self.attendance_table.cellWidget(
                    row, 2
                )

                notes_input = self.attendance_table.cellWidget(
                    row, 3
                )

                status = status_combo.currentData()

                # Do not automatically mark unmarked students absent.
                if status is None:
                    continue

                mark_attendance(
                    student_id,
                    attendance_date,
                    status,
                    notes_input.text(),
                )

                saved_count += 1

        except Exception as error:
            QMessageBox.critical(
                self,
                "Save Failed",
                f"Could not save attendance:\n{error}",
            )
            return

        QMessageBox.information(
            self,
            "Attendance Saved",
            f"Attendance saved for {saved_count} student(s).",
        )

        self.load_roster()


