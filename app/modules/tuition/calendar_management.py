from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QDateEdit,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QMessageBox,
    QFormLayout,
)

from PySide6.QtCore import Qt, QDate

from app.modules.tuition.batch_service import list_batches

from app.modules.tuition.calendar_service import (
    create_class_cancellation,
    list_class_cancellations,
)


class CalendarManagement(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Holiday & Teacher Leave Calendar")
        self.setMinimumSize(1000, 700)
        self.resize(1100, 750)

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

        self.batches = []

        self.setup_ui()
        self.load_batches()
        self.load_cancellations()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(16)

        heading = QLabel("Holiday & Teacher Leave Calendar")
        heading.setStyleSheet("""
            font-size: 22px;
            font-weight: bold;
        """)

        description = QLabel(
            "Manage holidays, teacher leave and batch-specific cancellations."
        )
        description.setStyleSheet("color: #94A3B8;")

        layout.addWidget(heading)
        layout.addWidget(description)

        # Cancellation form
        form_layout = QFormLayout()
        form_layout.setSpacing(12)

        self.type_combo = QComboBox()
        self.type_combo.addItem("Public Holiday", "holiday")
        self.type_combo.addItem("Teacher Leave", "teacher_leave")
        self.type_combo.addItem("Batch Cancellation", "batch_cancelled")

        self.batch_combo = QComboBox()

        self.start_date = QDateEdit()
        self.start_date.setCalendarPopup(True)
        self.start_date.setDisplayFormat("dd-MM-yyyy")
        self.start_date.setDate(QDate.currentDate())

        self.start_date.calendarWidget().setStyleSheet("""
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

        self.end_date = QDateEdit()
        self.end_date.setCalendarPopup(True)
        self.end_date.setDisplayFormat("dd-MM-yyyy")
        self.end_date.setDate(QDate.currentDate())

        self.end_date.calendarWidget().setStyleSheet("""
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

        self.reason_input = QLineEdit()
        self.reason_input.setPlaceholderText(
            "Enter reason (optional)"
        )

        form_layout.addRow("Cancellation Type:", self.type_combo)
        self.batch_label = QLabel("Batch:")
        form_layout.addRow(self.batch_label, self.batch_combo)
        form_layout.addRow("Start Date:", self.start_date)
        form_layout.addRow("End Date:", self.end_date)
        form_layout.addRow("Reason:", self.reason_input)

        layout.addLayout(form_layout)

        self.type_combo.currentIndexChanged.connect(
            self.update_batch_visibility
        )

        # Save button
        self.save_button = QPushButton("Save Cancellation")
        self.save_button.clicked.connect(
            self.save_cancellation
        )

        layout.addWidget(self.save_button)

        # Cancellation history
        history_title = QLabel("Cancellation History")
        history_title.setStyleSheet("""
            font-size: 17px;
            font-weight: bold;
        """)

        layout.addWidget(history_title)

        self.history_table = QTableWidget()
        self.history_table.setColumnCount(5)
        self.history_table.setHorizontalHeaderLabels([
            "Type",
            "Batch",
            "Start Date",
            "End Date",
            "Reason",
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

        layout.addWidget(self.history_table)

        # Close button
        close_button = QPushButton("Close")
        close_button.clicked.connect(self.accept)

        layout.addWidget(close_button)

    def load_batches(self):
        """Load active batches into the dropdown."""

        try:
            self.batches = list_batches(active_only=True)

            self.batch_combo.clear()

            for batch in self.batches:
                self.batch_combo.addItem(
                    batch["name"],
                    batch["id"]
                )

            self.update_batch_visibility()

        except Exception as error:
            QMessageBox.warning(
                self,
                "Error",
                str(error)
            )        

    def update_batch_visibility(self):
        """Show batch selection only for batch cancellations."""

        is_batch_cancellation = (
            self.type_combo.currentData() == "batch_cancelled"
        )

        self.batch_combo.setVisible(is_batch_cancellation)
        self.batch_label.setVisible(is_batch_cancellation)

    def load_cancellations(self):
        """Load and display cancellation history."""

        try:
            records = list_class_cancellations()

            self.history_table.setRowCount(len(records))

            type_names = {
                "holiday": "Public Holiday",
                "teacher_leave": "Teacher Leave",
                "batch_cancelled": "Batch Cancellation",
            }

            for row, record in enumerate(records):

                cancellation_type = type_names.get(
                    record["cancellation_type"],
                    record["cancellation_type"]
                )

                batch_name = record.get("batch_name") or "All Batches"

                start_date = QDate.fromString(
                    record["start_date"],
                    "yyyy-MM-dd"
                ).toString("dd-MM-yyyy")

                end_date = QDate.fromString(
                    record["end_date"],
                    "yyyy-MM-dd"
                ).toString("dd-MM-yyyy")

                reason = record.get("reason") or ""

                values = [
                    cancellation_type,
                    batch_name,
                    start_date,
                    end_date,
                    reason,
                ]

                for column, value in enumerate(values):
                    self.history_table.setItem(
                        row,
                        column,
                        QTableWidgetItem(str(value))
                    )

        except Exception as error:
            QMessageBox.warning(
                self,
                "Error",
                str(error)
            )

    def save_cancellation(self):
        """Save a holiday, teacher leave or batch cancellation."""

        cancellation_type = self.type_combo.currentData()

        start_date = self.start_date.date().toString(
            "yyyy-MM-dd"
        )

        end_date = self.end_date.date().toString(
            "yyyy-MM-dd"
        )

        batch_id = None

        if cancellation_type == "batch_cancelled":
            batch_id = self.batch_combo.currentData()

            if batch_id is None:
                QMessageBox.warning(
                    self,
                    "No Batch Selected",
                    "Please select a batch."
                )
                return

        if self.start_date.date() > self.end_date.date():
            QMessageBox.warning(
                self,
                "Invalid Date Range",
                "End date cannot be earlier than start date."
            )
            return

        confirmation = QMessageBox.question(
            self,
            "Confirm Cancellation",
            "Are you sure you want to save this cancellation?"
        )

        if confirmation != QMessageBox.StandardButton.Yes:
            return

        try:
            create_class_cancellation(
                cancellation_type=cancellation_type,
                start_date=start_date,
                end_date=end_date,
                batch_id=batch_id,
                reason=self.reason_input.text().strip() or None,
            )

            QMessageBox.information(
                self,
                "Success",
                "Cancellation saved successfully."
            )

            self.reason_input.clear()
            self.load_cancellations()

        except Exception as error:
            QMessageBox.warning(
                self,
                "Error",
                str(error)
            )


