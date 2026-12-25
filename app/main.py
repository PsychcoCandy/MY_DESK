from app.modules.tuition.student_directory import StudentDirectory
from app.modules.tuition.attendance_screen import AttendanceScreen
from app.modules.tuition.attendance_reports_screen import AttendanceReportsScreen
import sys
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame,
    QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QStackedWidget, QScrollArea
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from app.modules.tuition.student_form import StudentForm
from app.modules.tuition.bulk_fee_waiver import BulkFeeWaiver
from app.database.db import initialize_database
from app.modules.tuition.batch_management import BatchManagement
from app.modules.tuition.student_batch_assignment import StudentBatchAssignment
from app.modules.tuition.batch_schedule_management import BatchScheduleManagement
from app.modules.tuition.calendar_management import CalendarManagement
from app.modules.tuition.payment_dashboard import PaymentDashboard
from app.modules.tuition.backup_screen import BackupScreen
from pathlib import Path
from app.modules.finance.finance_dashboard import FinanceDashboard



class MyDesk(QMainWindow):
    def __init__(self):
        super().__init__()

        if getattr(sys, "frozen", False):
            base_path = Path(sys._MEIPASS)
        else:
            base_path = Path(__file__).resolve().parents[1]

        icon_path = base_path / "my_desk_icon.ico"
        self.setWindowIcon(QIcon(str(icon_path)))

        self.setWindowTitle("MY DESK | Personal Management System")
        self.setMinimumSize(1050, 680)
        self.resize(1200, 760)

        self.setStyleSheet("""
            QMainWindow {
                background-color: #101827;
            }
            QWidget {
                color: #E5E7EB;
                font-family: 'Segoe UI';
            }
            QFrame#sidebar {
                background-color: #172235;
                border: none;
            }
            QLabel#brand {
                font-size: 25px;
                font-weight: bold;
                color: #FFFFFF;
            }
            QLabel#tagline {
                color: #8492A6;
                font-size: 10px;
                letter-spacing: 2px;
            }
            QPushButton#navButton {
                background-color: transparent;
                color: #AAB7C9;
                border: none;
                border-radius: 8px;
                padding: 13px;
                text-align: left;
                font-size: 14px;
            }
            QPushButton#navButton:hover {
                background-color: #26364D;
                color: white;
            }
            QPushButton#navButton[active="true"] {
                background-color: #29466F;
                color: white;
                font-weight: bold;
            }
            QLabel#pageTitle {
                font-size: 28px;
                font-weight: bold;
                color: white;
            }
            QLabel#muted {
                color: #94A3B8;
                font-size: 13px;
            }
            QFrame#moduleCard {
                background-color: #1B293D;
                border: 1px solid #30415A;
                border-radius: 14px;
            }
            QLabel#cardTitle {
                font-size: 19px;
                font-weight: bold;
                color: white;
            }
            QLabel#cardDescription {
                color: #9AAAC0;
                font-size: 13px;
            }
            QPushButton#openButton {
                background-color: #356CCB;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 10px 18px;
                font-weight: bold;
            }
            QPushButton#openButton:hover {
                background-color: #477FDF;
            }
        """)

        self.build_interface()

    def build_interface(self):
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(235)

        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(20, 30, 20, 20)
        side_layout.setSpacing(12)

        brand = QLabel("MY DESK")
        brand.setObjectName("brand")

        tagline = QLabel("PERSONAL MANAGEMENT")
        tagline.setObjectName("tagline")

        side_layout.addWidget(brand)
        side_layout.addWidget(tagline)
        side_layout.addSpacing(35)

        self.nav_buttons = {}

        navigation = [
            ("Dashboard", 0),
            ("Tuition Manager", 1),
            ("Finance Manager", 2),
        ]

        for name, index in navigation:
            button = QPushButton("  " + name)
            button.setObjectName("navButton")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(
                lambda checked=False, i=index: self.navigate(i)
            )

            self.nav_buttons[index] = button
            side_layout.addWidget(button)

        side_layout.addStretch()

        version = QLabel("MY DESK  |  VERSION 0.1")
        version.setObjectName("muted")
        side_layout.addWidget(version)

        # Main content area
        self.pages = QStackedWidget()

        # Page 0: Dashboard
        self.pages.addWidget(self.create_dashboard())

        # Page 1: Tuition Manager
        self.pages.addWidget(self.create_tuition_page())

        # Page 2: Finance Manager
        self.finance_dashboard = FinanceDashboard()

        finance_scroll = QScrollArea()
        finance_scroll.setWidgetResizable(True)
        finance_scroll.setStyleSheet("""
            QScrollArea {
                background-color: #0F172A;
                border: none;
            }
        """)

        finance_scroll.viewport().setStyleSheet("""
            background-color: #0F172A;
        """)

        finance_scroll.setWidget(self.finance_dashboard)

        self.pages.addWidget(finance_scroll)

        main_layout.addWidget(sidebar)
        main_layout.addWidget(self.pages, 1)

        self.navigate(0)

    def create_dashboard(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 35, 40, 35)
        layout.setSpacing(18)

        greeting = QLabel("Welcome to MY DESK")
        greeting.setObjectName("pageTitle")

        subtitle = QLabel(
            "Your personal space to manage work and finances."
        )
        subtitle.setObjectName("muted")

        layout.addWidget(greeting)
        layout.addWidget(subtitle)
        layout.addSpacing(25)

        section = QLabel("YOUR WORKSPACE")
        section.setObjectName("muted")
        layout.addWidget(section)

        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(20)

        tuition_card = self.create_module_card(
            "01",
            "Tuition Manager",
            "Manage students, calculate fees,\nrecord payments and track attendance.",
            "Open Tuition Manager",
            1
        )

        finance_card = self.create_module_card(
            "02",
            "Finance Manager",
            "Track income, expenses, savings\nand understand your finances.",
            "Open Finance Manager",
            2
        )

        cards_layout.addWidget(tuition_card)
        cards_layout.addWidget(finance_card)

        layout.addLayout(cards_layout)
        layout.addStretch()

        footer = QLabel(
            "MY DESK  •  Built for personal use  •  Offline first"
        )
        footer.setObjectName("muted")
        layout.addWidget(footer)

        return page

    def create_module_card(
        self, number, title, description, button_text, page_index
    ):
        card = QFrame()
        card.setObjectName("moduleCard")
        card.setMinimumHeight(250)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(14)

        number_label = QLabel(number)
        number_label.setStyleSheet(
            "color: #69A2FF; font-size: 13px; font-weight: bold;"
        )

        title_label = QLabel(title)
        title_label.setObjectName("cardTitle")

        description_label = QLabel(description)
        description_label.setObjectName("cardDescription")

        open_button = QPushButton(button_text)
        open_button.setObjectName("openButton")
        open_button.setCursor(Qt.CursorShape.PointingHandCursor)
        open_button.clicked.connect(
            lambda checked=False, i=page_index: self.navigate(i)
        )

        layout.addWidget(number_label)
        layout.addWidget(title_label)
        layout.addWidget(description_label)
        layout.addStretch()
        layout.addWidget(open_button)

        return card

    def create_module_page(self, title, subtitle, message):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 35, 40, 35)
        layout.setSpacing(18)

        heading = QLabel(title)
        heading.setObjectName("pageTitle")

        description = QLabel(subtitle)
        description.setObjectName("muted")

        content = QFrame()
        content.setObjectName("moduleCard")

        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(25, 25, 25, 25)

        placeholder = QLabel(message)
        placeholder.setObjectName("cardDescription")
        placeholder.setWordWrap(True)

        content_layout.addWidget(placeholder)

        layout.addWidget(heading)
        layout.addWidget(description)
        layout.addSpacing(20)
        layout.addWidget(content)
        layout.addStretch()

        return page

    
    
    def create_tuition_page(self):
        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setStyleSheet("""
            QScrollArea {
                background-color: #0F172A;
                border: none;
            }

            QScrollArea > QWidget > QWidget {
                background-color: #0F172A;
            }
        """)

        content_widget = QWidget()
        content_widget.setStyleSheet("""
            background-color: #0F172A;
        """)
        layout = QVBoxLayout(content_widget)
        layout.setContentsMargins(40, 35, 40, 35)
        layout.setSpacing(18)

        heading = QLabel("Tuition Manager")
        heading.setObjectName("pageTitle")

        description = QLabel(
            "Manage your students, fees, payments and attendance."
        )
        description.setObjectName("muted")

        content = QFrame()
        content.setObjectName("moduleCard")

        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(25, 25, 25, 25)
        content_layout.setSpacing(15)

        title = QLabel("Student Management")
        title.setObjectName("cardTitle")

        subtitle = QLabel(
            "Start by registering your tuition students."
        )
        subtitle.setObjectName("cardDescription")

        add_button = QPushButton("+  Add New Student")
        add_button.setObjectName("openButton")
        add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        add_button.clicked.connect(self.open_student_form)
        add_button.setStyleSheet("""
            QPushButton {
                background-color: #356CCB;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 11px 18px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #477FDF;
            }
        """)
        
        content_layout.addWidget(title)
        content_layout.addWidget(subtitle)
        content_layout.addWidget(add_button)
        content_layout.addStretch()

        # Student directory
        self.student_directory = StudentDirectory()

        directory_card = QFrame()
        directory_card.setObjectName("moduleCard")

        directory_layout = QVBoxLayout(directory_card)
        directory_layout.setContentsMargins(25, 25, 25, 25)
        directory_layout.addWidget(self.student_directory)


        # Attendance manager
        attendance_card = QFrame()
        attendance_card.setObjectName("moduleCard")

        attendance_layout = QVBoxLayout(attendance_card)
        attendance_layout.setContentsMargins(25, 25, 25, 25)
        attendance_layout.setSpacing(12)

        attendance_title = QLabel("Attendance Management")
        attendance_title.setObjectName("cardTitle")

        attendance_subtitle = QLabel(
            "Record daily attendance and manage student presence by batch."
        )
        attendance_subtitle.setObjectName("cardDescription")

        attendance_button = QPushButton("Open Attendance Manager")
        attendance_button.setObjectName("openButton")
        attendance_button.setCursor(Qt.CursorShape.PointingHandCursor)
        attendance_button.setStyleSheet("""
            QPushButton {
                background-color: #356CCB;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 11px 18px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #477FDF;
            }
        """)
        attendance_button.clicked.connect(
            self.open_attendance_screen
        )

        attendance_layout.addWidget(attendance_title)
        attendance_layout.addWidget(attendance_subtitle)
        attendance_layout.addWidget(attendance_button)

        # Attendance reports
        reports_card = QFrame()
        reports_card.setObjectName("moduleCard")

        reports_layout = QVBoxLayout(reports_card)
        reports_layout.setContentsMargins(25, 25, 25, 25)
        reports_layout.setSpacing(12)

        reports_title = QLabel("Attendance Reports & Dashboard")
        reports_title.setObjectName("cardTitle")

        reports_subtitle = QLabel(
            "View individual student reports, batch performance, "
            "and overall attendance statistics."
        )
        reports_subtitle.setObjectName("cardDescription")

        reports_button = QPushButton("Open Attendance Reports")
        reports_button.setObjectName("openButton")
        reports_button.setCursor(Qt.CursorShape.PointingHandCursor)
        reports_button.setStyleSheet("""
            QPushButton {
                background-color: #16865B;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 11px 18px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #1A9D6B;
            }
        """)

        reports_button.clicked.connect(
            self.open_attendance_reports
        )

        reports_layout.addWidget(reports_title)
        reports_layout.addWidget(reports_subtitle)
        reports_layout.addWidget(reports_button)

        # Bulk fee waiver
        self.bulk_fee_waiver = BulkFeeWaiver()

        waiver_card = QFrame()
        waiver_card.setObjectName("moduleCard")

        waiver_layout = QVBoxLayout(waiver_card)
        waiver_layout.setContentsMargins(25, 25, 25, 25)
        waiver_layout.addWidget(self.bulk_fee_waiver)

        layout.addWidget(heading)
        layout.addWidget(description)
        layout.addSpacing(20)
        layout.addWidget(content)
        layout.addWidget(directory_card)

        # Batch Management
        batch_card = QFrame()
        batch_card.setObjectName("moduleCard")

        batch_layout = QVBoxLayout(batch_card)
        batch_layout.setContentsMargins(25, 25, 25, 25)
        batch_layout.setSpacing(12)

        batch_title = QLabel("Batch Management")
        batch_title.setObjectName("cardTitle")

        batch_subtitle = QLabel(
            "Create batches, manage weekly schedules and organize students."
        )
        batch_subtitle.setObjectName("cardDescription")

        batch_button = QPushButton("Open Batch Management")
        batch_button.setObjectName("openButton")
        batch_button.setCursor(Qt.CursorShape.PointingHandCursor)
        batch_button.setStyleSheet("""
            QPushButton {
                background-color: #356CCB;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 11px 18px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #477FDF;
            }
        """)

        batch_button.clicked.connect(self.open_batch_management)

        batch_layout.addWidget(batch_title)
        batch_layout.addWidget(batch_subtitle)
        batch_layout.addWidget(batch_button)

        layout.addWidget(batch_card)

        # Student Batch Assignment
        assignment_card = QFrame()
        assignment_card.setObjectName("moduleCard")

        assignment_layout = QVBoxLayout(assignment_card)
        assignment_layout.setContentsMargins(25, 25, 25, 25)
        assignment_layout.setSpacing(12)

        assignment_title = QLabel("Student Batch Assignment")
        assignment_title.setObjectName("cardTitle")

        assignment_subtitle = QLabel(
            "Assign students to batches or transfer them "
            "while preserving assignment history."
        )
        assignment_subtitle.setObjectName("cardDescription")

        assignment_button = QPushButton("Open Student Batch Assignment")
        assignment_button.setObjectName("openButton")
        assignment_button.setCursor(Qt.CursorShape.PointingHandCursor)
        assignment_button.setStyleSheet("""
            QPushButton {
                background-color: #356CCB;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 11px 18px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #477FDF;
            }
        """)

        assignment_button.clicked.connect(
            self.open_student_batch_assignment
        )

        assignment_layout.addWidget(assignment_title)
        assignment_layout.addWidget(assignment_subtitle)
        assignment_layout.addWidget(assignment_button)

        layout.addWidget(assignment_card)

        # Batch Schedule Management
        schedule_card = QFrame()
        schedule_card.setObjectName("moduleCard")

        schedule_layout = QVBoxLayout(schedule_card)
        schedule_layout.setContentsMargins(25, 25, 25, 25)
        schedule_layout.setSpacing(12)

        schedule_title = QLabel("Batch Schedule Management")
        schedule_title.setObjectName("cardTitle")

        schedule_subtitle = QLabel(
            "Update weekly working days and view previous schedule history."
        )
        schedule_subtitle.setObjectName("cardDescription")

        schedule_button = QPushButton("Open Batch Schedule Management")
        schedule_button.setObjectName("openButton")
        schedule_button.setCursor(Qt.CursorShape.PointingHandCursor)
        schedule_button.setStyleSheet("""
            QPushButton {
                background-color: #356CCB;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 11px 18px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #477FDF;
            }
        """)

        schedule_button.clicked.connect(
            self.open_batch_schedule_management
        )

        schedule_layout.addWidget(schedule_title)
        schedule_layout.addWidget(schedule_subtitle)
        schedule_layout.addWidget(schedule_button)

        layout.addWidget(schedule_card)

        # Holiday & Teacher Leave Calendar
        calendar_card = QFrame()
        calendar_card.setObjectName("moduleCard")

        calendar_layout = QVBoxLayout(calendar_card)
        calendar_layout.setContentsMargins(25, 25, 25, 25)
        calendar_layout.setSpacing(12)

        calendar_title = QLabel("Holiday & Teacher Leave Calendar")
        calendar_title.setObjectName("cardTitle")

        calendar_subtitle = QLabel(
            "Manage public holidays, teacher leave and batch-specific cancellations."
        )
        calendar_subtitle.setObjectName("cardDescription")

        calendar_button = QPushButton("Open Holiday Calendar")
        calendar_button.setObjectName("openButton")
        calendar_button.setCursor(Qt.CursorShape.PointingHandCursor)
        calendar_button.setStyleSheet("""
            QPushButton {
                background-color: #356CCB;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 11px 18px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #477FDF;
            }
        """)

        calendar_button.clicked.connect(
            self.open_calendar_management
        )

        calendar_layout.addWidget(calendar_title)
        calendar_layout.addWidget(calendar_subtitle)
        calendar_layout.addWidget(calendar_button)

        layout.addWidget(calendar_card)

        # Payment Dashboard
        payment_dashboard_card = QFrame()
        payment_dashboard_card.setObjectName("moduleCard")

        payment_dashboard_layout = QVBoxLayout(
            payment_dashboard_card
        )
        payment_dashboard_layout.setContentsMargins(
            25, 25, 25, 25
        )
        payment_dashboard_layout.setSpacing(12)

        payment_dashboard_title = QLabel("Payment Dashboard")
        payment_dashboard_title.setObjectName("cardTitle")

        payment_dashboard_subtitle = QLabel(
            "View student fee collections, outstanding balances, "
            "and advance payments in one place."
        )
        payment_dashboard_subtitle.setObjectName("cardDescription")

        payment_dashboard_button = QPushButton(
            "Open Payment Dashboard"
        )
        payment_dashboard_button.setObjectName("openButton")
        payment_dashboard_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        payment_dashboard_button.setStyleSheet("""
            QPushButton {
                background-color: #356CCB;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 11px 18px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #477FDF;
            }
        """)

        payment_dashboard_button.clicked.connect(
            self.open_payment_dashboard
        )

        payment_dashboard_layout.addWidget(
            payment_dashboard_title
        )
        payment_dashboard_layout.addWidget(
            payment_dashboard_subtitle
        )
        payment_dashboard_layout.addWidget(
            payment_dashboard_button
        )

        layout.addWidget(payment_dashboard_card)

        # Backup & Restore
        backup_card = QFrame()
        backup_card.setObjectName("moduleCard")

        backup_layout = QVBoxLayout(backup_card)
        backup_layout.setContentsMargins(25, 25, 25, 25)
        backup_layout.setSpacing(12)

        backup_title = QLabel("Backup & Restore")
        backup_title.setObjectName("cardTitle")

        backup_subtitle = QLabel(
            "Protect your student records and fee data "
            "with secure backups and easy restoration."
        )
        backup_subtitle.setObjectName("cardDescription")

        backup_button = QPushButton("Open Backup & Restore")
        backup_button.setObjectName("openButton")
        backup_button.setCursor(Qt.CursorShape.PointingHandCursor)

        backup_button.setStyleSheet("""
            QPushButton {
                background-color: #356CCB;
                color: #FFFFFF;
                border: none;
                border-radius: 7px;
                padding: 11px 18px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #477FDF;
            }
        """)

        backup_button.clicked.connect(self.open_backup_screen)

        backup_button.clicked.connect(self.open_backup_screen)

        backup_layout.addWidget(backup_title)
        backup_layout.addWidget(backup_subtitle)
        backup_layout.addWidget(backup_button)

        layout.addWidget(backup_card)

        layout.addWidget(attendance_card)
        layout.addWidget(reports_card)
        layout.addWidget(waiver_card)
        layout.addStretch()

        scroll_area.setWidget(content_widget)
        page_layout.addWidget(scroll_area)

        return page


    def open_student_form(self):
        dialog = StudentForm(self)

        if dialog.exec():
            self.student_directory.refresh()

    def open_attendance_screen(self):
        """Open the attendance manager."""

        dialog = AttendanceScreen(self)
        dialog.exec()

    def open_attendance_reports(self):
        dialog = AttendanceReportsScreen(self)
        dialog.exec()

    def open_payment_dashboard(self):
        dialog = PaymentDashboard(self)
        dialog.exec()

    def open_backup_screen(self):
        dialog = BackupScreen(self)
        dialog.exec()

    def open_batch_management(self):
        """Open the batch management screen."""

        dialog = BatchManagement(self)
        dialog.exec()

    def open_student_batch_assignment(self):
        """Open the student batch assignment screen."""

        dialog = StudentBatchAssignment(self)
        dialog.exec()

    def open_batch_schedule_management(self):
        dialog = BatchScheduleManagement(self)
        dialog.exec()

    def open_calendar_management(self):
        dialog = CalendarManagement(self)
        dialog.exec()

    def navigate(self, index):
        self.pages.setCurrentIndex(index)

        for button_index, button in self.nav_buttons.items():
            button.setProperty("active", button_index == index)
            button.style().unpolish(button)
            button.style().polish(button)


if __name__ == "__main__":
    initialize_database()

    app = QApplication(sys.argv)

    window = MyDesk()
    window.show()

    sys.exit(app.exec())