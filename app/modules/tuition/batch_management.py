from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QMessageBox,
    QDialog,
    QFormLayout,
    QLineEdit,
    QCheckBox,
    QDateEdit,
    QDialogButtonBox,
)

from PySide6.QtCore import Qt, QDate

from app.modules.tuition.batch_service import (
    create_batch,
    list_batches,
    get_batch,
    update_batch,
    set_batch_active_status,
)


class BatchManagement(QDialog):

    def __init__(self, parent=None, batch_id=None):
        super().__init__(parent)

        self.batch_id = batch_id

        self.setStyleSheet("""
            QDialog {
                background-color: #0F172A;
                color: #F1F5F9;
            }

            QLabel {
                color: #F1F5F9;
            }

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
        """)

        self.batches = []

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Header
        header = QHBoxLayout()

        title = QLabel("Batch Management")
        title.setObjectName("cardTitle")

        self.count_label = QLabel("0 batches")
        self.count_label.setObjectName("muted")

        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.count_label)

        layout.addLayout(header)

        # Batch table
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels([
            "Batch Name",
            "Working Days",
            "Description",
            "Status",
            "Actions",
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

        layout.addWidget(self.table)

        # Action buttons
        button_layout = QHBoxLayout()

        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.clicked.connect(self.load_batches)

        self.add_button = QPushButton("+ Create New Batch")
        self.add_button.clicked.connect(self.open_create_batch)

        for button in (self.refresh_button, self.add_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setStyleSheet("""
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
            """)

        button_layout.addWidget(self.refresh_button)
        button_layout.addStretch()
        button_layout.addWidget(self.add_button)

        layout.addLayout(button_layout)
        self.load_batches()


    def load_batches(self):
        """Load all batches into the table."""

        try:
            self.batches = list_batches(active_only=False)

            self.table.setRowCount(len(self.batches))

            weekdays = [
                "Mon", "Tue", "Wed", "Thu",
                "Fri", "Sat", "Sun",
            ]

            for row, batch in enumerate(self.batches):

                working_days = ", ".join(
                    weekdays[day]
                    for day in batch["working_days"]
                )

                values = [
                    batch["name"],
                    working_days,
                    batch["description"] or "-",
                    "Active" if batch["is_active"] else "Inactive",
                    "",
                ]

                for column, value in enumerate(values[:4]):
                    item = QTableWidgetItem(str(value))
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter
                    )
                    self.table.setItem(row, column, item)

                # Edit button
                edit_button = QPushButton("Edit")
                edit_button.setCursor(Qt.CursorShape.PointingHandCursor)
                edit_button.clicked.connect(
                    lambda checked=False, batch_id=batch["id"]:
                        self.open_edit_batch(batch_id)
                )

                self.table.setCellWidget(row, 4, edit_button)

            count = len(self.batches)
            self.count_label.setText(
                f"{count} batch{'es' if count != 1 else ''}"
            )

        except Exception as error:
            QMessageBox.critical(
                self,
                "Batch Loading Error",
                f"Could not load batches:\n{error}",
            )

    def open_create_batch(self):
        """Open the new batch form."""

        dialog = BatchForm(self)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_batches()

    def open_edit_batch(self, batch_id):
        """Open the form to edit an existing batch."""

        dialog = BatchForm(self, batch_id=batch_id)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_batches()

class BatchForm(QDialog):

    def __init__(self, parent=None, batch_id=None):
        super().__init__(parent)

        self.batch_id = batch_id

        self.setStyleSheet("""
            QDialog {
                background-color: #0F172A;
                color: #F1F5F9;
            }

            QLabel {
                color: #F1F5F9;
            }

            QLineEdit, QDateEdit {
                background-color: #1E293B;
                color: #FFFFFF;
                border: 1px solid #475569;
                border-radius: 5px;
                padding: 7px;
            }

            QCheckBox {
                color: #F1F5F9;
                spacing: 8px;
            }

            QCheckBox::indicator {
                width: 18px;
                height: 18px;
            }

            QCheckBox::indicator:unchecked {
                background-color: #334155;
                border: 1px solid #64748B;
                border-radius: 3px;
            }

            QCheckBox::indicator:checked {
                background-color: #356CCB;
                border: 1px solid #60A5FA;
                border-radius: 3px;
            }

            QPushButton {
                background-color: #356CCB;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #477FDF;
            }
        """)

        self.setWindowTitle(
            "Edit Batch" if self.batch_id is not None
            else "Create New Batch"
        )
        self.setMinimumWidth(450)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        # Batch name
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. Morning Batch")

        form.addRow("Batch Name:", self.name_input)

        # Description
        self.description_input = QLineEdit()
        self.description_input.setPlaceholderText(
            "Optional description"
        )

        form.addRow("Description:", self.description_input)

        # Starting date
        self.start_date = QDateEdit()
        self.start_date.setCalendarPopup(True)

        self.start_date.calendarWidget().setStyleSheet("""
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

        self.start_date.setDisplayFormat("dd-MM-yyyy")
        self.start_date.setDate(QDate.currentDate())

        self.date_label = QLabel("Starting Date:")
        form.addRow(self.date_label, self.start_date)

        layout.addLayout(form)

        # Working days
        days_label = QLabel("Weekly Working Days")
        layout.addWidget(days_label)

        self.day_checkboxes = []

        weekdays = [
            "Monday", "Tuesday", "Wednesday",
            "Thursday", "Friday", "Saturday", "Sunday",
        ]

        for day in weekdays:
            checkbox = QCheckBox(day)
            self.day_checkboxes.append(checkbox)
            layout.addWidget(checkbox)

        if self.batch_id is not None:
            self.load_batch()

        # Form buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )

        buttons.accepted.connect(self.save_batch)
        buttons.rejected.connect(self.reject)

        layout.addWidget(buttons)

    def load_batch(self):
        """Load existing batch details into the form."""

        batch = get_batch(self.batch_id)

        self.name_input.setText(batch["name"])
        self.description_input.setText(
            batch["description"] or ""
        )

        for weekday, checkbox in enumerate(self.day_checkboxes):
            checkbox.setChecked(
                weekday in batch["working_days"]
            )
        self.date_label.setText("Schedule Effective Date:")

        if batch["schedule_start_date"]:
            schedule_start = QDate.fromString(
                batch["schedule_start_date"],
                "yyyy-MM-dd"
            )

            minimum_date = schedule_start.addDays(1)
            self.start_date.setMinimumDate(minimum_date)

            if self.start_date.date() < minimum_date:
                self.start_date.setDate(minimum_date)

    def save_batch(self):
        name = self.name_input.text().strip()
        description = self.description_input.text().strip()

        working_days = [
            index
            for index, checkbox in enumerate(self.day_checkboxes)
            if checkbox.isChecked()
        ]

        start_date = self.start_date.date().toString(
            "yyyy-MM-dd"
        )

        try:
            if self.batch_id is None:
                create_batch(
                    name=name,
                    working_days=working_days,
                    description=description,
                    start_date=start_date,
                )
                message = "Batch created successfully."

            else:
                update_batch(
                    batch_id=self.batch_id,
                    name=name,
                    working_days=working_days,
                    description=description,
                    effective_date=start_date,
                )
                message = "Batch updated successfully."

            QMessageBox.information(
                self,
                "Success",
                message
            )

            self.accept()

        except Exception as error:
            QMessageBox.warning(
                self,
                "Error",
                str(error)
            )