from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QDateEdit,
    QCheckBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QMessageBox,
    QFormLayout,
)

from PySide6.QtCore import Qt, QDate

from app.modules.tuition.batch_service import (
    list_batches,
    get_batch,
    update_batch,
    get_batch_schedule_history,
)


class BatchScheduleManagement(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Batch Schedule Management")
        self.setMinimumSize(950, 650)
        self.resize(1050, 700)

        self.setStyleSheet("""
            QDialog {
                background-color: #0F172A;
                color: #F1F5F9;
            }

            QLabel {
                color: #F1F5F9;
            }

            QLineEdit, QComboBox, QDateEdit {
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

            QCheckBox {
                color: #F1F5F9;
                spacing: 8px;
            }

            QCheckBox::indicator {
                width: 18px;
                height: 18px;
                border: 1px solid #64748B;
                border-radius: 4px;
                background-color: #1E293B;
            }

            QCheckBox::indicator:checked {
                background-color: #356CCB;
                border: 1px solid #477FDF;
            }

            QCheckBox::indicator:hover {
                border: 1px solid #60A5FA;
            }

        """)

        self.batches = []
        self.day_checkboxes = []

        self.setup_ui()
        self.load_batches()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(16)

        heading = QLabel("Batch Schedule Management")
        heading.setStyleSheet("""
            font-size: 22px;
            font-weight: bold;
        """)

        description = QLabel(
            "Manage weekly working days and preserve previous schedules."
        )
        description.setStyleSheet("color: #94A3B8;")

        layout.addWidget(heading)
        layout.addWidget(description)

        # Batch selection
        batch_layout = QHBoxLayout()

        batch_label = QLabel("Select Batch:")

        self.batch_combo = QComboBox()
        self.batch_combo.setMinimumWidth(250)
        self.batch_combo.currentIndexChanged.connect(
            self.load_schedule_details
        )

        batch_layout.addWidget(batch_label)
        batch_layout.addWidget(self.batch_combo)
        batch_layout.addStretch()

        layout.addLayout(batch_layout)

        # Weekly working days
        days_label = QLabel("Weekly Working Days")
        days_label.setStyleSheet("""
            font-size: 16px;
            font-weight: bold;
        """)

        layout.addWidget(days_label)

        days_layout = QHBoxLayout()

        weekdays = [
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
            "Sunday",
        ]

        self.day_checkboxes = []

        for day in weekdays:
            checkbox = QCheckBox(day)
            checkbox.setStyleSheet("color: white;")
            self.day_checkboxes.append(checkbox)
            days_layout.addWidget(checkbox)

        layout.addLayout(days_layout)

        # Schedule effective date
        date_layout = QHBoxLayout()

        date_label = QLabel("Schedule Effective Date:")

        self.effective_date = QDateEdit()
        self.effective_date.setCalendarPopup(True)
        self.effective_date.setDisplayFormat("dd-MM-yyyy")
        self.effective_date.setDate(QDate.currentDate())

        self.effective_date.calendarWidget().setStyleSheet("""
            QWidget {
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

        date_layout.addWidget(date_label)
        date_layout.addWidget(self.effective_date)
        date_layout.addStretch()

        layout.addLayout(date_layout)

        self.update_button = QPushButton("Update Batch Schedule")
        self.update_button.clicked.connect(
            self.save_schedule
        )

        layout.addWidget(self.update_button)

        # Schedule history
        history_title = QLabel("Schedule History")
        history_title.setStyleSheet("""
            font-size: 17px;
            font-weight: bold;
        """)

        layout.addWidget(history_title)

        self.history_table = QTableWidget()
        self.history_table.setColumnCount(3)
        self.history_table.setHorizontalHeaderLabels([
            "Working Days",
            "Start Date",
            "End Date",
        ])

        self.history_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )

        self.history_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )

        self.history_table.setAlternatingRowColors(True)

        self.history_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.history_table.setStyleSheet("""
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

        layout.addWidget(self.history_table)

    def load_batches(self):
        """Load available batches into the dropdown."""

        try:
            self.batches = list_batches(active_only=True)

            self.batch_combo.clear()

            for batch in self.batches:
                self.batch_combo.addItem(
                    batch["name"],
                    batch["id"]
                )

            if not self.batches:
                self.update_button.setEnabled(False)

        except Exception as error:
            QMessageBox.warning(
                self,
                "Error",
                str(error)
            )

    def load_schedule_details(self):
        """Load the selected batch's current schedule and history."""

        batch_id = self.batch_combo.currentData()

        if batch_id is None:
            return

        try:
            batch = get_batch(batch_id)

            # Load current working days
            working_days = set(batch["working_days"])

            for day_index, checkbox in enumerate(
                self.day_checkboxes
            ):
                checkbox.setChecked(
                    day_index in working_days
                )

            # Set the minimum effective date
            schedule_start = QDate.fromString(
                batch["schedule_start_date"],
                "yyyy-MM-dd"
            )

            minimum_date = schedule_start.addDays(1)

            self.effective_date.setMinimumDate(minimum_date)

            if self.effective_date.date() < minimum_date:
                self.effective_date.setDate(minimum_date)

            # Load schedule history
            history = get_batch_schedule_history(batch_id)

            self.history_table.setRowCount(len(history))

            weekday_names = [
                "Monday",
                "Tuesday",
                "Wednesday",
                "Thursday",
                "Friday",
                "Saturday",
                "Sunday",
            ]

            for row, period in enumerate(history):

                days = ", ".join(
                    weekday_names[day]
                    for day in period["working_days"]
                )

                start_date = QDate.fromString(
                    period["start_date"],
                    "yyyy-MM-dd"
                ).toString("dd-MM-yyyy")

                end_date = (
                    QDate.fromString(
                        period["end_date"],
                        "yyyy-MM-dd"
                    ).toString("dd-MM-yyyy")
                    if period["end_date"]
                    else "Current"
                )

                self.history_table.setItem(
                    row, 0, QTableWidgetItem(days)
                )

                self.history_table.setItem(
                    row, 1, QTableWidgetItem(start_date)
                )

                self.history_table.setItem(
                    row, 2, QTableWidgetItem(end_date)
                )

        except Exception as error:
            QMessageBox.warning(
                self,
                "Error",
                str(error)
            )

    def save_schedule(self):
        """Save a new working-day schedule while preserving history."""

        batch_id = self.batch_combo.currentData()

        if batch_id is None:
            QMessageBox.warning(
                self,
                "No Batch Selected",
                "Please select a batch first."
            )
            return

        working_days = [
            index
            for index, checkbox in enumerate(
                self.day_checkboxes
            )
            if checkbox.isChecked()
        ]

        if not working_days:
            QMessageBox.warning(
                self,
                "Invalid Schedule",
                "Select at least one working day."
            )
            return

        effective_date = self.effective_date.date().toString(
            "yyyy-MM-dd"
        )

        try:
            batch = get_batch(batch_id)

            if set(working_days) == set(batch["working_days"]):
                QMessageBox.information(
                    self,
                    "No Changes",
                    "The working days are already the same."
                )
                return

            confirmation = QMessageBox.question(
                self,
                "Confirm Schedule Update",
                "Update the working days from the selected effective date?"
            )

            if confirmation != QMessageBox.StandardButton.Yes:
                return

            update_batch(
                batch_id=batch_id,
                name=batch["name"],
                working_days=working_days,
                description=batch["description"],
                effective_date=effective_date,
            )

            QMessageBox.information(
                self,
                "Success",
                "Batch schedule updated successfully."
            )

            self.load_schedule_details()

        except Exception as error:
            QMessageBox.warning(
                self,
                "Error",
                str(error)
            )
