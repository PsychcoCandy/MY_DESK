from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QDateEdit,
    QTabWidget,
    QWidget,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QMessageBox,
)
from PySide6.QtCore import Qt, QDate

from app.modules.tuition.student_service import list_students
from app.modules.tuition.batch_service import list_batches

from app.modules.tuition.attendance_service import (
    get_student_attendance_report,
    get_batch_attendance_report,
    get_batch_attendance_rankings,
    get_attendance_dashboard,
)


class AttendanceReportsScreen(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Attendance Reports & Dashboard")
        self.setMinimumSize(1100, 700)
        self.resize(1200, 750)

        self.setup_ui()
        self.load_data()

    def setup_ui(self):

        main_layout = QVBoxLayout(self)

        # Heading
        heading = QLabel("Attendance Reports & Dashboard")
        heading.setStyleSheet("""
            font-size: 24px;
            font-weight: bold;
            color: #F1F5F9;
            padding: 10px;
        """)

        main_layout.addWidget(heading)

        # Date filters
        filter_layout = QHBoxLayout()

        filter_layout.addWidget(QLabel("From Date:"))

        self.start_date = QDateEdit()
        self.start_date.setCalendarPopup(True)
        self.start_date.setDisplayFormat("dd-MM-yyyy")
        self.start_date.setDate(
            QDate.currentDate().addDays(
                -(QDate.currentDate().day() - 1)
            )
        )

        filter_layout.addWidget(self.start_date)

        filter_layout.addWidget(QLabel("To Date:"))

        self.end_date = QDateEdit()
        self.end_date.setCalendarPopup(True)
        self.end_date.setDisplayFormat("dd-MM-yyyy")
        self.end_date.setDate(QDate.currentDate())

        filter_layout.addWidget(self.end_date)

        self.refresh_button = QPushButton("Refresh Reports")
        filter_layout.addWidget(self.refresh_button)

        filter_layout.addStretch()

        main_layout.addLayout(filter_layout)

        # Report tabs
        self.tabs = QTabWidget()

        self.student_tab = QWidget()
        self.batch_tab = QWidget()
        self.dashboard_tab = QWidget()

        self.tabs.addTab(self.student_tab, "Student Report")
        self.tabs.addTab(self.batch_tab, "Batch Report")
        self.tabs.addTab(self.dashboard_tab, "Dashboard")

        main_layout.addWidget(self.tabs)

        self.setup_student_tab()
        self.setup_batch_tab()
        self.setup_dashboard_tab()

        # Connect report controls
        self.refresh_button.clicked.connect(
            self.refresh_reports
        )

        self.student_combo.currentIndexChanged.connect(
            self.load_student_report
        )

        self.batch_combo.currentIndexChanged.connect(
            self.load_batch_report
        )

        self.ranking_batch_combo.currentIndexChanged.connect(
            self.load_student_rankings
        )

        # Dark theme
        self.setStyleSheet("""
            QDialog {
                background-color: #0F172A;
                color: #F1F5F9;
            }

            QLabel {
                color: #F1F5F9;
                font-size: 13px;
            }

            QDateEdit, QComboBox {
                background-color: #1E293B;
                color: white;
                padding: 7px;
                border: 1px solid #475569;
                border-radius: 5px;
            }

            QCalendarWidget QWidget {
                background-color: #1E293B;
                color: #F1F5F9;
            }

            QCalendarWidget QToolButton {
                background-color: #334155;
                color: white;
                border: none;
                padding: 6px;
            }

            QCalendarWidget QToolButton:hover {
                background-color: #475569;
            }

            QCalendarWidget QMenu {
                background-color: #1E293B;
                color: #F1F5F9;
            }

            QCalendarWidget QSpinBox {
                background-color: #1E293B;
                color: white;
                selection-background-color: #2563EB;
            }

            QCalendarWidget QAbstractItemView {
                background-color: #1E293B;
                color: #F1F5F9;
                selection-background-color: #2563EB;
                selection-color: white;
                alternate-background-color: #263449;
            }

            QCalendarWidget QAbstractItemView:disabled {
                color: #64748B;
            }            

            QPushButton {
                background-color: #2563EB;
                color: white;
                padding: 8px 16px;
                border: none;
                border-radius: 5px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #1D4ED8;
            }

            QTabWidget::pane {
                border: 1px solid #334155;
                background-color: #1E293B;
            }

            QTabBar::tab {
                background-color: #334155;
                color: white;
                padding: 10px 20px;
            }

            QTabBar::tab:selected {
                background-color: #2563EB;
            }

            QTableWidget {
                background-color: #1E293B;
                alternate-background-color: #263449;
                color: #F1F5F9;
                gridline-color: #475569;
                border: 1px solid #475569;
                selection-background-color: #2563EB;
                selection-color: white;
            }

            QTableWidget::item {
                color: #F1F5F9;
                padding: 6px;
            }

            QHeaderView::section {
                background-color: #334155;
                color: white;
                padding: 8px;
                border: 1px solid #475569;
                font-weight: bold;
            }            

        """)   

    def setup_student_tab(self):

        layout = QVBoxLayout(self.student_tab)

        # Student selector
        selector_layout = QHBoxLayout()

        selector_layout.addWidget(QLabel("Select Student:"))

        self.student_combo = QComboBox()
        self.student_combo.setMinimumWidth(250)

        selector_layout.addWidget(self.student_combo)
        selector_layout.addStretch()

        layout.addLayout(selector_layout)

        # Summary statistics
        self.student_summary = QLabel(
            "Select a student to view attendance."
        )
        self.student_summary.setStyleSheet("""
            font-size: 15px;
            font-weight: bold;
            padding: 15px;
            background-color: #334155;
            border-radius: 6px;
        """)

        layout.addWidget(self.student_summary)

        # Daily attendance details
        self.student_table = QTableWidget()
        self.student_table.setColumnCount(3)
        self.student_table.setHorizontalHeaderLabels([
            "Date",
            "Status",
            "Notes",
        ])

        self.student_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.Stretch
        )

        self.student_table.setEditTriggers(
            QTableWidget.NoEditTriggers
        )

        self.student_table.setSelectionBehavior(
            QTableWidget.SelectRows
        )

        layout.addWidget(self.student_table)

    def setup_batch_tab(self):

        layout = QVBoxLayout(self.batch_tab)

        # Batch selector
        selector_layout = QHBoxLayout()

        selector_layout.addWidget(QLabel("Select Batch:"))

        self.batch_combo = QComboBox()
        self.batch_combo.setMinimumWidth(250)

        selector_layout.addWidget(self.batch_combo)
        selector_layout.addStretch()

        layout.addLayout(selector_layout)

        # Batch summary
        self.batch_summary = QLabel(
            "Select a batch to view attendance."
        )

        self.batch_summary.setStyleSheet("""
            font-size: 15px;
            font-weight: bold;
            padding: 15px;
            background-color: #334155;
            border-radius: 6px;
        """)

        layout.addWidget(self.batch_summary)

        # Student-wise batch report
        self.batch_table = QTableWidget()
        self.batch_table.setColumnCount(7)

        self.batch_table.setHorizontalHeaderLabels([
            "Student",
            "Scheduled",
            "Present",
            "Absent",
            "Leave",
            "Unmarked",
            "Attendance %",
        ])

        self.batch_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.Stretch
        )

        self.batch_table.setEditTriggers(
            QTableWidget.NoEditTriggers
        )

        self.batch_table.setSelectionBehavior(
            QTableWidget.SelectRows
        )

        layout.addWidget(self.batch_table)

    
    def setup_dashboard_tab(self):

        layout = QVBoxLayout(self.dashboard_tab)

        # Overall attendance summary
        self.dashboard_summary = QLabel(
            "Overall attendance statistics will appear here."
        )

        self.dashboard_summary.setStyleSheet("""
            font-size: 16px;
            font-weight: bold;
            padding: 18px;
            background-color: #334155;
            border-radius: 6px;
        """)

        layout.addWidget(self.dashboard_summary)

        # Batch performance
        batch_heading = QLabel("Batch Performance")
        batch_heading.setStyleSheet("""
            font-size: 18px;
            font-weight: bold;
            padding: 10px 0;
        """)

        layout.addWidget(batch_heading)

        self.rankings_table = QTableWidget()
        self.rankings_table.setColumnCount(5)

        self.rankings_table.setHorizontalHeaderLabels([
            "Batch",
            "Students",
            "Attendance %",
            "Absences",
            "Leaves",
        ])

        self.rankings_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.Stretch
        )

        self.rankings_table.setEditTriggers(
            QTableWidget.NoEditTriggers
        )

        self.rankings_table.setSelectionBehavior(
            QTableWidget.SelectRows
        )

        layout.addWidget(self.rankings_table)

        # Individual student rankings
        student_heading = QLabel("Student Attendance Rankings")
        student_heading.setStyleSheet("""
            font-size: 18px;
            font-weight: bold;
            padding: 10px 0;
        """)

        layout.addWidget(student_heading)

        # Batch selector
        ranking_filter_layout = QHBoxLayout()

        ranking_label = QLabel("Select Batch:")

        self.ranking_batch_combo = QComboBox()
        self.ranking_batch_combo.setMinimumWidth(250)

        ranking_filter_layout.addWidget(ranking_label)
        ranking_filter_layout.addWidget(self.ranking_batch_combo)
        ranking_filter_layout.addStretch()

        layout.addLayout(ranking_filter_layout)

        # Ranking tabs
        self.ranking_tabs = QTabWidget()

        self.best_attendance_table = QTableWidget()
        self.most_absences_table = QTableWidget()
        self.most_leaves_table = QTableWidget()

        ranking_tables = [
            self.best_attendance_table,
            self.most_absences_table,
            self.most_leaves_table,
        ]

        for table in ranking_tables:

            table.setColumnCount(5)

            table.setHorizontalHeaderLabels([
                "Rank",
                "Student",
                "Attendance %",
                "Absences",
                "Leaves",
            ])

            table.horizontalHeader().setSectionResizeMode(
                QHeaderView.Stretch
            )

            table.setEditTriggers(
                QTableWidget.NoEditTriggers
            )

            table.setSelectionBehavior(
                QTableWidget.SelectRows
            )

        self.ranking_tabs.addTab(
            self.best_attendance_table,
            "Best Attendance",
        )

        self.ranking_tabs.addTab(
            self.most_absences_table,
            "Most Absences",
        )

        self.ranking_tabs.addTab(
            self.most_leaves_table,
            "Most Leaves",
        )

        layout.addWidget(self.ranking_tabs)
  


    def load_data(self):

        try:
            # Load active students
            self.students = [
                student
                for student in list_students()
                if student["is_active"]
            ]

            self.student_combo.clear()

            for student in self.students:
                self.student_combo.addItem(
                    f'{student["name"]} ({student["class_name"]})',
                    student["id"],
                )

            # Load active batches FIRST
            self.batches = list_batches(active_only=True)

            # Populate batch report selector
            self.batch_combo.clear()

            for batch in self.batches:
                self.batch_combo.addItem(
                    batch["name"],
                    batch["id"],
                )

            # Populate ranking batch selector
            self.ranking_batch_combo.clear()

            for batch in self.batches:
                self.ranking_batch_combo.addItem(
                    batch["name"],
                    batch["id"],
                )

        except Exception as error:
            QMessageBox.critical(
                self,
                "Loading Error",
                f"Could not load report data:\n{error}",
            )

        self.refresh_reports()


    def load_student_report(self):

        student_id = self.student_combo.currentData()

        if student_id is None:
            self.student_summary.setText(
                "No active students available."
            )
            self.student_table.setRowCount(0)
            return

        start_date = self.start_date.date().toString("yyyy-MM-dd")
        end_date = self.end_date.date().toString("yyyy-MM-dd")

        if start_date > end_date:
            QMessageBox.warning(
                self,
                "Invalid Date Range",
                "Start date cannot be after end date.",
            )
            return

        try:
            report = get_student_attendance_report(
                student_id,
                start_date,
                end_date,
            )

            self.student_summary.setText(
                f"Student: {report['student_name']}\n"
                f"Scheduled: {report['scheduled_days']}   |   "
                f"Present: {report['present_days']}   |   "
                f"Absent: {report['absent_days']}   |   "
                f"Leave: {report['leave_days']}   |   "
                f"Unmarked: {report['unmarked_days']}   |   "
                f"Cancelled: {report['cancelled_days']}\n"
                f"Attendance: {report['attendance_percentage']}%"
            )

            daily_details = report["daily_details"]

            self.student_table.setRowCount(len(daily_details))

            for row, record in enumerate(daily_details):

                display_date = QDate.fromString(
                    record["date"],
                    "yyyy-MM-dd",
                ).toString("dd-MM-yyyy")

                self.student_table.setItem(
                    row, 0, QTableWidgetItem(display_date)
                )

                self.student_table.setItem(
                    row, 1, QTableWidgetItem(
                        record["status"].title()
                    )
                )

                self.student_table.setItem(
                    row, 2, QTableWidgetItem(
                        record["notes"] or ""
                    )
                )

        except Exception as error:
            QMessageBox.critical(
                self,
                "Report Error",
                f"Could not load student report:\n{error}",
            )

    def load_batch_report(self):

        batch_id = self.batch_combo.currentData()

        if batch_id is None:
            self.batch_summary.setText(
                "No active batches available."
            )
            self.batch_table.setRowCount(0)
            return

        start_date = self.start_date.date().toString("yyyy-MM-dd")
        end_date = self.end_date.date().toString("yyyy-MM-dd")

        if start_date > end_date:
            QMessageBox.warning(
                self,
                "Invalid Date Range",
                "Start date cannot be after end date.",
            )
            return

        try:
            report = get_batch_attendance_report(
                batch_id,
                start_date,
                end_date,
            )

            self.batch_summary.setText(
                f"Batch: {report['batch_name']}   |   "
                f"Students: {report['total_students']}\n"
                f"Scheduled: {report['scheduled_days']}   |   "
                f"Present: {report['present_days']}   |   "
                f"Absent: {report['absent_days']}   |   "
                f"Leave: {report['leave_days']}   |   "
                f"Unmarked: {report['unmarked_days']}   |   "
                f"Cancelled: {report['cancelled_days']}\n"
                f"Overall Attendance: "
                f"{report['attendance_percentage']}%"
            )

            students = report["students"]

            self.batch_table.setRowCount(len(students))

            for row, student in enumerate(students):

                values = [
                    student["student_name"],
                    student["scheduled_days"],
                    student["present_days"],
                    student["absent_days"],
                    student["leave_days"],
                    student["unmarked_days"],
                    f"{student['attendance_percentage']}%",
                ]

                for column, value in enumerate(values):
                    item = QTableWidgetItem(str(value))

                    if column > 0:
                        item.setTextAlignment(Qt.AlignCenter)

                    self.batch_table.setItem(row, column, item)

        except Exception as error:
            QMessageBox.critical(
                self,
                "Report Error",
                f"Could not load batch report:\n{error}",
            )

    def load_dashboard(self):

        start_date = self.start_date.date().toString("yyyy-MM-dd")
        end_date = self.end_date.date().toString("yyyy-MM-dd")

        if start_date > end_date:
            QMessageBox.warning(
                self,
                "Invalid Date Range",
                "Start date cannot be after end date.",
            )
            return

        try:
            report = get_attendance_dashboard(
                start_date,
                end_date,
            )

            self.dashboard_summary.setText(
                f"Overall Attendance Dashboard\n\n"
                f"Total Batches: {report['total_batches']}   |   "
                f"Total Students: {report['total_students']}\n"
                f"Scheduled: {report['scheduled_days']}   |   "
                f"Present: {report['present_days']}   |   "
                f"Absent: {report['absent_days']}\n"
                f"Leave: {report['leave_days']}   |   "
                f"Unmarked: {report['unmarked_days']}   |   "
                f"Cancelled: {report['cancelled_days']}\n"
                f"Overall Attendance: "
                f"{report['attendance_percentage']}%"
            )

            batches = report["batches"]

            self.rankings_table.setRowCount(len(batches))

            for row, batch in enumerate(batches):

                values = [
                    batch["batch_name"],
                    str(batch["total_students"]),
                    f"{batch['attendance_percentage']}%",
                    str(batch["absent_days"]),
                    str(batch["leave_days"]),
                ]

                for column, value in enumerate(values):
                    item = QTableWidgetItem(value)

                    if column > 0:
                        item.setTextAlignment(Qt.AlignCenter)

                    self.rankings_table.setItem(row, column, item)

        except Exception as error:
            QMessageBox.critical(
                self,
                "Dashboard Error",
                f"Could not load dashboard:\n{error}",
            )


    def load_student_rankings(self):

        batch_id = self.ranking_batch_combo.currentData()

        if batch_id is None:
            self.best_attendance_table.setRowCount(0)
            self.most_absences_table.setRowCount(0)
            self.most_leaves_table.setRowCount(0)
            return

        start_date = self.start_date.date().toString("yyyy-MM-dd")
        end_date = self.end_date.date().toString("yyyy-MM-dd")

        if start_date > end_date:
            return

        try:
            report = get_batch_attendance_rankings(
                batch_id,
                start_date,
                end_date,
            )

            ranking_data = [
                (self.best_attendance_table, report["best_attendance"]),
                (self.most_absences_table, report["most_absences"]),
                (self.most_leaves_table, report["most_leaves"]),
            ]

            for table, students in ranking_data:

                table.setRowCount(len(students))

                for row, student in enumerate(students):

                    values = [
                        str(row + 1),
                        student["student_name"],
                        f'{student["attendance_percentage"]}%',
                        str(student["absent_days"]),
                        str(student["leave_days"]),
                    ]

                    for column, value in enumerate(values):

                        item = QTableWidgetItem(value)
                        item.setTextAlignment(Qt.AlignCenter)

                        table.setItem(row, column, item)

        except Exception as error:
            QMessageBox.critical(
                self,
                "Ranking Error",
                f"Could not load student rankings:\n{error}",
            )


    def refresh_reports(self):

        self.load_student_report()
        self.load_batch_report()
        self.load_dashboard()
        self.load_student_rankings()
