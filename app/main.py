from app.modules.tuition.student_directory import StudentDirectory
from app.modules.tuition.attendance_screen import AttendanceScreen
from app.modules.tuition.attendance_reports_screen import AttendanceReportsScreen
import sys
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame,
    QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QStackedWidget, QScrollArea, QMessageBox
)

from PySide6.QtGui import QIcon, QPixmap, QPainter
from PySide6.QtCore import QByteArray
from PySide6.QtSvg import QSvgRenderer

from PySide6.QtCore import Qt, QPropertyAnimation, QEasingCurve, QSize
from PySide6.QtGui import QIcon
from app.modules.tuition.student_form import StudentForm
from app.modules.tuition.bulk_fee_waiver import BulkFeeWaiver
from app.database.backup_service import create_startup_backup
from app.database.db import initialize_database
from app.modules.tuition.batch_management import BatchManagement
from app.modules.tuition.student_batch_assignment import StudentBatchAssignment
from app.modules.tuition.batch_schedule_management import BatchScheduleManagement
from app.modules.tuition.calendar_management import CalendarManagement
from app.modules.tuition.payment_dashboard import PaymentDashboard
from app.modules.tuition.backup_screen import BackupScreen
from pathlib import Path
from app.modules.finance.finance_dashboard import FinanceDashboard
from app.modules.settings.settings_page import SettingsPage
from app.modules.settings.settings_service import (
    get_setting,
    save_setting,
)
from app.modules.tuition.payment_service import (
    generate_monthly_dues,
    generate_past_monthly_dues,
    preview_missing_past_dues,
    repair_payment_allocations,
)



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
                padding: 13px 0px 13px 9px;
                text-align: left;
                font-size: 14px;
            }
            QPushButton#navButton:hover {
                background-color: #202A38;
                color: white;
            }
            QPushButton#navButton[active="true"] {
                background-color: #29466F;
                color: white;
                font-weight: bold;
            }

            QPushButton#navButton[collapsed="true"] {
                text-align: left;
                padding: 12px 0px 12px 9px;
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

        self.sidebar_expanded = True
        self.sidebar_expanded_width = 208
        self.sidebar_collapsed_width = 56
        self.sidebar_animation = None

        self.build_interface()

    def build_interface(self):
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setMinimumWidth(self.sidebar_collapsed_width)
        self.sidebar.setMaximumWidth(self.sidebar_expanded_width)

        side_layout = QVBoxLayout(self.sidebar)

        self.sidebar_layout = side_layout

        side_layout.setContentsMargins(8, 30, 8, 20)
        side_layout.setSpacing(12)

        self.sidebar_toggle_button = QPushButton("☰")
        self.sidebar_toggle_button.setFixedSize(40, 40)
        self.sidebar_toggle_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.sidebar_toggle_button.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: white;
                border: none;
                font-size: 24px;
                border-radius: 8px;
            }
            QPushButton:hover {
                background-color: #26364D;
            }
        """)
        self.sidebar_toggle_button.clicked.connect(self.toggle_sidebar)

        self.brand_label = QLabel("MY DESK")
        self.brand_label.setObjectName("brand")

        header_widget = QWidget()
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(8)

        header_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)

        header_layout.addWidget(self.sidebar_toggle_button)
        header_layout.addWidget(self.brand_label)
        header_layout.addStretch()

        side_layout.addWidget(header_widget)

        side_layout.addSpacing(35)

        self.nav_buttons = {}

        navigation = [
            ("dashboard", "Dashboard", 0),
            ("tuition", "Tuition Manager", 1),
            ("finance", "Finance Manager", 2),
        ]

        svg_icons = {
            "dashboard": """
                <svg xmlns="http://www.w3.org/2000/svg"
                    width="24" height="24" viewBox="0 0 24 24"
                    fill="none" stroke="#AAB7C9"
                    stroke-width="1.8" stroke-linecap="round"
                    stroke-linejoin="round">
                    <rect x="3" y="3" width="8" height="8" rx="1.5"/>
                    <rect x="13" y="3" width="8" height="8" rx="1.5"/>
                    <rect x="3" y="13" width="8" height="8" rx="1.5"/>
                    <rect x="13" y="13" width="8" height="8" rx="1.5"/>
                </svg>
            """,

            "tuition": """
                <svg xmlns="http://www.w3.org/2000/svg"
                    width="24" height="24" viewBox="0 0 24 24"
                    fill="none" stroke="#AAB7C9"
                    stroke-width="1.8" stroke-linecap="round"
                    stroke-linejoin="round">
                    <path d="M2 9l10-5 10 5-10 5L2 9z"/>
                    <path d="M6 11v5c3 3 9 3 12 0v-5"/>
                    <path d="M22 9v6"/>
                </svg>
            """,

            "finance": """
                <svg xmlns="http://www.w3.org/2000/svg"
                    width="24" height="24" viewBox="0 0 24 24"
                    fill="none" stroke="#AAB7C9"
                    stroke-width="1.8" stroke-linecap="round"
                    stroke-linejoin="round">
                    <rect x="3" y="6" width="18" height="15" rx="2"/>
                    <path d="M3 10h18"/>
                    <path d="M16 15h2"/>
                    <path d="M7 6V4h11"/>
                </svg>
            """,

            "settings": """
                <svg xmlns="http://www.w3.org/2000/svg"
                    width="24" height="24" viewBox="0 0 24 24"
                    fill="none" stroke="#AAB7C9"
                    stroke-width="1.8" stroke-linecap="round"
                    stroke-linejoin="round">

                    <path d="
                        M10 2.8
                        H14
                        L14.8 5.1
                        L16.7 6.2
                        L19 5.5
                        L21 9
                        L19.2 10.8
                        L19.2 13
                        L21 15
                        L19 18.5
                        L16.7 17.8
                        L14.8 18.9
                        L14 21.2
                        H10
                        L9.2 18.9
                        L7.3 17.8
                        L5 18.5
                        L3 15
                        L4.8 13
                        L4.8 10.8
                        L3 9
                        L5 5.5
                        L7.3 6.2
                        L9.2 5.1
                        Z
                    "/>

                    <circle cx="12" cy="12" r="3.2"/>
                </svg>
            """,

        }

        self.nav_svg_data = svg_icons

        self.nav_svg_icons = {
            key: self.create_svg_icon(svg)
            for key, svg in svg_icons.items()
        }

        self.nav_button_data = {}

        for icon_key, name, index in navigation:
            button = QPushButton(name)
            button.setObjectName("navButton")
            button.setProperty("collapsed", False)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setMinimumHeight(48)
            button.setIcon(self.nav_svg_icons[icon_key])
            button.setIconSize(QSize(22, 22))
            button.setToolTip(name)

            button.clicked.connect(
                lambda checked=False, i=index: self.navigate(i)
            )

            self.nav_buttons[index] = button
            self.nav_button_data[index] = (icon_key, name)

            side_layout.addWidget(button)

        self.settings_button = QPushButton("Settings")
        self.settings_button.setObjectName("navButton")
        self.settings_button.setProperty("collapsed", False)
        self.settings_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.settings_button.setMinimumHeight(48)
        self.settings_button.setIcon(
            self.nav_svg_icons["settings"]
        )
        self.settings_button.setIconSize(QSize(22, 22))
        self.settings_button.setToolTip("Settings")

        side_layout.addWidget(self.settings_button)
        side_layout.addStretch()

        self.version_label = QLabel("MY DESK  |  VERSION 0.1")
        self.version_label.setObjectName("muted")
        self.version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side_layout.addWidget(self.version_label)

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

        # Page 3: Settings
        self.settings_page = SettingsPage()
        self.pages.addWidget(self.settings_page)

        self.settings_button.clicked.connect(
            lambda: self.navigate(3)
        )

        main_layout.addWidget(self.sidebar)
        main_layout.addWidget(self.pages, 1)

        from app.modules.settings.settings_service import get_setting

        startup_page = int(
            get_setting("startup_page", "0")
        )

        if startup_page not in (0, 1, 2):
            startup_page = 0

        self.navigate(startup_page)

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

    def create_svg_icon(self, svg_data):
        renderer = QSvgRenderer(QByteArray(svg_data.encode("utf-8")))

        pixmap = QPixmap(22, 22)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        renderer.render(painter)
        painter.end()

        return QIcon(pixmap)

    def update_sidebar_contents(self):
        if self.sidebar_expanded:
            self.brand_label.show()
            self.version_label.show()

            self.sidebar_layout.setContentsMargins(
                8, 30, 14, 20
            )

            self.sidebar_toggle_button.setText("☰")

            for index, button in self.nav_buttons.items():
                icon_key, name = self.nav_button_data[index]
                button.setText(name)

                button.setProperty("collapsed", False)
                button.style().unpolish(button)
                button.style().polish(button)
                button.setMaximumWidth(16777215)

            self.settings_button.setText("Settings")
            self.settings_button.setProperty("collapsed", False)
            self.settings_button.style().unpolish(self.settings_button)
            self.settings_button.style().polish(self.settings_button)
            self.settings_button.setMaximumWidth(16777215)

        else:
            self.brand_label.hide()
            self.version_label.hide()

            self.sidebar_layout.setContentsMargins(
                8, 30, 8, 20
            )

            self.sidebar_toggle_button.setText("☰")

            self.settings_button.setText("")
            self.settings_button.setProperty("collapsed", True)
            self.settings_button.style().unpolish(self.settings_button)
            self.settings_button.style().polish(self.settings_button)
            self.settings_button.setFixedWidth(40)

            for index, button in self.nav_buttons.items():
                icon_key, name = self.nav_button_data[index]
                button.setText("")

                button.setProperty("collapsed", True)
                button.style().unpolish(button)
                button.style().polish(button)
                button.setFixedWidth(40)

    def toggle_sidebar(self):
        self.sidebar_expanded = not self.sidebar_expanded

        start_width = self.sidebar.width()

        if self.sidebar_expanded:
            end_width = self.sidebar_expanded_width
        else:
            end_width = self.sidebar_collapsed_width

        self.sidebar_animation = QPropertyAnimation(
            self.sidebar, b"maximumWidth"
        )
        self.sidebar_animation.setDuration(300)
        self.sidebar_animation.setStartValue(start_width)
        self.sidebar_animation.setEndValue(end_width)
        self.sidebar_animation.setEasingCurve(
            QEasingCurve.Type.InOutCubic
        )

        if self.sidebar_expanded:
            self.update_sidebar_contents()
        else:
            self.sidebar_animation.finished.connect(
                self.update_sidebar_contents
            )

        self.sidebar_animation.start()

    def navigate(self, index):
        self.pages.setCurrentIndex(index)

        for button_index, button in self.nav_buttons.items():
            is_active = button_index == index

            button.setProperty("active", is_active)

            icon_key, name = self.nav_button_data[button_index]

            icon_color = "#FFFFFF" if is_active else "#AAB7C9"

            svg = self.nav_svg_data[icon_key]
            svg = svg.replace("#AAB7C9", icon_color)

            button.setIcon(self.create_svg_icon(svg))

            button.style().unpolish(button)
            button.style().polish(button)

        # Settings button active state
        is_settings_active = index == 3

        self.settings_button.setProperty(
            "active", is_settings_active
        )

        settings_icon_color = (
            "#FFFFFF" if is_settings_active else "#AAB7C9"
        )

        settings_svg = self.nav_svg_data["settings"]
        settings_svg = settings_svg.replace(
            "#AAB7C9", settings_icon_color
        )

        self.settings_button.setIcon(
            self.create_svg_icon(settings_svg)
        )

        self.settings_button.style().unpolish(
            self.settings_button
        )
        self.settings_button.style().polish(
            self.settings_button
        )

def run_startup_repairs():
    """Run one-time data repairs at startup if not yet applied."""

    if get_setting("payment_allocations_repaired", "false") != "true":
        repair_payment_allocations()
        save_setting("payment_allocations_repaired", "true")


def generate_startup_monthly_dues(current_month=None):
    """Create missing monthly dues on startup after confirming past months."""

    preview = preview_missing_past_dues(current_month)

    if preview["dues_count"] > 0:
        due_word = "due" if preview["dues_count"] == 1 else "dues"
        confirmation = QMessageBox.question(
            None,
            "Missing Past Monthly Dues",
            (
                f"There are {preview['dues_count']} missing monthly fee "
                f"{due_word} from past months totaling "
                f"₹{preview['total_amount']:,}.\n\n"
                "Do you want to create these past dues now?\n"
                "Existing dues will not be changed."
            ),
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if confirmation == QMessageBox.StandardButton.Yes:
            generate_past_monthly_dues(current_month)

    generate_monthly_dues(current_month)


if __name__ == "__main__":
    create_startup_backup()
    initialize_database()
    run_startup_repairs()

    app = QApplication(sys.argv)
    generate_startup_monthly_dues()

    window = MyDesk()
    window.show()

    sys.exit(app.exec())