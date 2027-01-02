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
from app.modules.tuition.student_edit_form import StudentEditForm
from app.modules.tuition.student_profile import StudentProfile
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
from app.modules.finance.transaction_dialog import TransactionDialog
from app.modules.home.home_page import HomePage
from app.modules.settings.settings_page import SettingsPage
from app.modules.settings.settings_service import get_setting
from app.ui.styles import build_app_stylesheet
from app.ui.theme import get_theme, get_theme_manager
from app.startup import (
    generate_startup_monthly_dues,
    run_startup_repairs,
)
from app.version import APP_VERSION



class MyDesk(QMainWindow):
    def __init__(self, load_theme: bool = True):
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

        self.theme_manager = get_theme_manager()
        if load_theme:
            self.theme_manager.load_from_settings()

        self.sidebar_expanded = True
        self.sidebar_expanded_width = 208
        self.sidebar_collapsed_width = 56
        self.sidebar_animation = None
        self.home_page_index = 0
        self.tuition_page_index = 1
        self.finance_page_index = 2
        self.settings_page_index = 3
        self.fees_page_index = 4
        self.students_page_index = 5
        self.add_student_page_index = 6
        self.edit_student_page_index = 7
        self.student_profile_page_index = 8
        self.attendance_page_index = 9
        self.attendance_reports_page_index = 10
        self.current_page_index = 0
        self.navigation_history: list[int] = []
        self._has_navigated = False

        self.build_interface()
        self.apply_theme(self.theme_manager.current_theme)
        self.theme_manager.theme_changed.connect(self.apply_theme)

    def build_interface(self):
        central = QWidget()
        central.setObjectName("pageCanvas")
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
        self.sidebar_toggle_button.setObjectName("sidebarToggle")
        self.sidebar_toggle_button.setFixedSize(40, 40)
        self.sidebar_toggle_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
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
            ("dashboard", "Home", self.home_page_index),
            ("tuition", "Tuition Manager", self.tuition_page_index),
            ("students", "Students", self.students_page_index),
            ("fees", "Fees", self.fees_page_index),
            ("attendance", "Attendance", self.attendance_page_index),
            ("finance", "Finance Manager", self.finance_page_index),
        ]

        svg_icons = {
            "dashboard": """
                <svg xmlns="http://www.w3.org/2000/svg"
                    width="24" height="24" viewBox="0 0 24 24"
                    fill="none" stroke="{stroke}"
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
                    fill="none" stroke="{stroke}"
                    stroke-width="1.8" stroke-linecap="round"
                    stroke-linejoin="round">
                    <path d="M2 9l10-5 10 5-10 5L2 9z"/>
                    <path d="M6 11v5c3 3 9 3 12 0v-5"/>
                    <path d="M22 9v6"/>
                </svg>
            """,

            "students": """
                <svg xmlns="http://www.w3.org/2000/svg"
                    width="24" height="24" viewBox="0 0 24 24"
                    fill="none" stroke="{stroke}"
                    stroke-width="1.8" stroke-linecap="round"
                    stroke-linejoin="round">
                    <circle cx="9" cy="8" r="3.5"/>
                    <path d="M2.5 20c0-3.5 2.9-6 6.5-6s6.5 2.5 6.5 6"/>
                    <circle cx="17" cy="9" r="2.5"/>
                    <path d="M17.5 14c2.4.4 4 2.3 4 5"/>
                </svg>
            """,

            "fees": """
                <svg xmlns="http://www.w3.org/2000/svg"
                    width="24" height="24" viewBox="0 0 24 24"
                    fill="none" stroke="{stroke}"
                    stroke-width="1.8" stroke-linecap="round"
                    stroke-linejoin="round">
                    <path d="M5 3h14v18l-3.5-2.5L12 21l-3.5-2.5L5 21V3z"/>
                    <path d="M8.5 8h7"/>
                    <path d="M8.5 12h7"/>
                    <path d="M8.5 15.5h4.5"/>
                </svg>
            """,

            "attendance": """
                <svg xmlns="http://www.w3.org/2000/svg"
                    width="24" height="24" viewBox="0 0 24 24"
                    fill="none" stroke="{stroke}"
                    stroke-width="1.8" stroke-linecap="round"
                    stroke-linejoin="round">
                    <rect x="3" y="4" width="18" height="17" rx="2"/>
                    <path d="M8 2v4"/>
                    <path d="M16 2v4"/>
                    <path d="M3 9h18"/>
                    <path d="M9 15l2 2 4-4"/>
                </svg>
            """,

            "finance": """
                <svg xmlns="http://www.w3.org/2000/svg"
                    width="24" height="24" viewBox="0 0 24 24"
                    fill="none" stroke="{stroke}"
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
                    fill="none" stroke="{stroke}"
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

        default_stroke = get_theme().sidebar_icon
        self.nav_svg_icons = {
            key: self.create_svg_icon(svg.replace("{stroke}", default_stroke))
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

        self.version_label = QLabel(f"MY DESK  |  VERSION {APP_VERSION}")
        self.version_label.setObjectName("muted")
        self.version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side_layout.addWidget(self.version_label)

        # Main content area
        self.pages = QStackedWidget()

        # Page 0: Home
        self.home_page = HomePage()
        self.home_page.add_student_requested.connect(
            self.open_student_form_from_home
        )
        self.home_page.open_tuition_requested.connect(
            lambda: self.navigate(1)
        )
        self.home_page.open_finance_requested.connect(
            lambda: self.navigate(2)
        )
        self.home_page.open_fees_requested.connect(
            self.open_payment_dashboard_from_home
        )
        self.home_page.open_attendance_requested.connect(
            lambda: self.open_attendance_from_home(None)
        )
        self.home_page.open_attendance_batch_requested.connect(
            self.open_attendance_from_home
        )
        self.home_page.open_backup_requested.connect(
            self.open_backup_from_home
        )
        self.home_page.add_transaction_requested.connect(
            self.open_transaction_from_home
        )
        self.pages.addWidget(self.home_page)

        # Page 1: Tuition Manager
        self.pages.addWidget(self.create_tuition_page())

        # Page 2: Finance Manager
        self.finance_dashboard = FinanceDashboard()

        finance_scroll = QScrollArea()
        finance_scroll.setWidgetResizable(True)
        finance_scroll.setFrameShape(QFrame.Shape.NoFrame)
        finance_scroll.viewport().setObjectName("pageCanvas")
        finance_scroll.viewport().setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )

        finance_scroll.setWidget(self.finance_dashboard)

        self.pages.addWidget(finance_scroll)

        # Page 3: Settings
        self.settings_page = SettingsPage()
        self.pages.addWidget(self.settings_page)

        self.settings_button.clicked.connect(
            lambda: self.navigate(self.settings_page_index)
        )

        # Page 4: Fees
        self.payment_dashboard = PaymentDashboard()
        self.payment_dashboard.back_requested.connect(self.go_back)
        self.payment_dashboard.open_student_requested.connect(
            self.open_student_profile_page
        )
        self.pages.addWidget(self.payment_dashboard)

        # Page 5: Students list
        self.student_directory = StudentDirectory()
        self.student_directory.back_requested.connect(self.go_back)
        self.student_directory.add_student_requested.connect(
            self.open_student_form
        )
        self.student_directory.open_student_requested.connect(
            self.open_student_profile_page
        )
        self.pages.addWidget(self.student_directory)

        # Page 6: Add Student
        self.student_form_page = StudentForm()
        self.student_form_page.back_requested.connect(self.go_back)
        self.student_form_page.cancelled.connect(self.go_back)
        self.student_form_page.saved.connect(self._on_student_added)
        self.pages.addWidget(self.student_form_page)

        # Page 7: Edit Student
        self.student_edit_page = StudentEditForm()
        self.student_edit_page.back_requested.connect(self.go_back)
        self.student_edit_page.cancelled.connect(self.go_back)
        self.student_edit_page.saved.connect(self._on_student_edited)
        self.pages.addWidget(self.student_edit_page)

        # Page 8: Student Profile
        self.student_profile_page = StudentProfile()
        self.student_profile_page.back_requested.connect(self.go_back)
        self.student_profile_page.edit_requested.connect(
            self.open_edit_student_page
        )
        self.pages.addWidget(self.student_profile_page)

        # Page 9: Attendance
        self.attendance_screen = AttendanceScreen()
        self.attendance_screen.back_requested.connect(self.go_back)
        self.attendance_screen.open_reports_requested.connect(
            self.open_attendance_reports
        )
        self.pages.addWidget(self.attendance_screen)

        # Page 10: Attendance Reports
        self.attendance_reports_screen = AttendanceReportsScreen()
        self.attendance_reports_screen.back_requested.connect(self.go_back)
        self.attendance_reports_screen.open_student_requested.connect(
            self.open_student_profile_page
        )
        self.pages.addWidget(self.attendance_reports_screen)

        main_layout.addWidget(self.sidebar)
        main_layout.addWidget(self.pages, 1)

        from app.modules.settings.settings_service import get_setting

        startup_page = int(
            get_setting("startup_page", "0")
        )

        if startup_page not in (0, 1, 2):
            startup_page = 0

        self.navigate(startup_page, record_history=False)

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
        scroll_area.viewport().setObjectName("pageCanvas")
        scroll_area.viewport().setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )

        content_widget = QWidget()
        content_widget.setObjectName("pageCanvas")
        content_widget.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )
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
        add_button.setObjectName("primaryButton")
        add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        add_button.clicked.connect(self.open_student_form)
        
        content_layout.addWidget(title)
        content_layout.addWidget(subtitle)
        content_layout.addWidget(add_button)
        content_layout.addStretch()

        # Student directory link card
        directory_card = QFrame()
        directory_card.setObjectName("moduleCard")

        directory_layout = QVBoxLayout(directory_card)
        directory_layout.setContentsMargins(25, 25, 25, 25)
        directory_layout.setSpacing(12)

        directory_title = QLabel("Student Directory")
        directory_title.setObjectName("cardTitle")

        directory_subtitle = QLabel(
            "Browse all students, filter by batch or status, "
            "and open individual profiles."
        )
        directory_subtitle.setObjectName("cardDescription")

        directory_button = QPushButton("Open Students List")
        directory_button.setObjectName("primaryButton")
        directory_button.setCursor(Qt.CursorShape.PointingHandCursor)
        directory_button.clicked.connect(self.open_students_list)

        directory_layout.addWidget(directory_title)
        directory_layout.addWidget(directory_subtitle)
        directory_layout.addWidget(directory_button)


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
        attendance_button.setObjectName("primaryButton")
        attendance_button.setCursor(Qt.CursorShape.PointingHandCursor)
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
        reports_button.setObjectName("successButton")
        reports_button.setCursor(Qt.CursorShape.PointingHandCursor)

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
        batch_button.setObjectName("primaryButton")
        batch_button.setCursor(Qt.CursorShape.PointingHandCursor)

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
        assignment_button.setObjectName("primaryButton")
        assignment_button.setCursor(Qt.CursorShape.PointingHandCursor)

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
        schedule_button.setObjectName("primaryButton")
        schedule_button.setCursor(Qt.CursorShape.PointingHandCursor)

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
        calendar_button.setObjectName("primaryButton")
        calendar_button.setCursor(Qt.CursorShape.PointingHandCursor)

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
        payment_dashboard_button.setObjectName("primaryButton")
        payment_dashboard_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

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

        backup_button = QPushButton("Open Backup && Restore")
        backup_button.setObjectName("primaryButton")
        backup_button.setCursor(Qt.CursorShape.PointingHandCursor)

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


    def open_students_list(self):
        self.navigate(self.students_page_index)

    def open_student_form(self):
        self.student_form_page.reset_form()
        self.navigate(self.add_student_page_index)

    def open_student_profile_page(self, student_id: int):
        self.student_profile_page.load_student(student_id)
        self.navigate(self.student_profile_page_index)

    def open_edit_student_page(self, student_id: int):
        self.student_edit_page.load_student(student_id)
        self.navigate(self.edit_student_page_index)

    def _on_student_added(self, _student_id: int):
        if (
            self.navigation_history
            and self.navigation_history[-1] == self.students_page_index
        ):
            self.navigation_history.pop()
        self.student_directory.refresh()
        self.navigate(self.students_page_index, record_history=False)

    def _on_student_edited(self, _student_id: int):
        self.student_directory.refresh()
        self.go_back()

    def open_attendance_screen(self):
        """Open the attendance manager."""
        self.attendance_screen.open_for_date_and_batch(
            target_date=self.home_page._today_provider(),
            batch_id=None,
        )
        self.navigate(self.attendance_page_index)

    def open_attendance_reports(self):
        self.attendance_reports_screen.load_data()
        self.navigate(self.attendance_reports_page_index)

    def open_payment_dashboard(self):
        self.navigate(self.fees_page_index)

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

    def apply_theme(self, theme):
        self.setStyleSheet(build_app_stylesheet(theme))
        self._refresh_nav_icons(theme)

    def _active_sidebar_index(self, index: int) -> int:
        if index in (
            self.students_page_index,
            self.add_student_page_index,
            self.edit_student_page_index,
            self.student_profile_page_index,
        ):
            return self.students_page_index
        if index in (
            self.attendance_page_index,
            self.attendance_reports_page_index,
        ):
            return self.attendance_page_index
        return index

    def _refresh_nav_icons(self, theme=None):
        if theme is None:
            theme = get_theme()

        active_index = self._active_sidebar_index(self.current_page_index)

        for button_index, button in self.nav_buttons.items():
            is_active = button_index == active_index
            icon_key, _name = self.nav_button_data[button_index]
            icon_color = (
                theme.sidebar_icon_active if is_active else theme.sidebar_icon
            )
            svg = self.nav_svg_data[icon_key].replace("{stroke}", icon_color)
            button.setIcon(self.create_svg_icon(svg))

        is_settings_active = active_index == self.settings_page_index
        settings_icon_color = (
            theme.sidebar_icon_active
            if is_settings_active
            else theme.sidebar_icon
        )
        settings_svg = self.nav_svg_data["settings"].replace(
            "{stroke}", settings_icon_color
        )
        self.settings_button.setIcon(self.create_svg_icon(settings_svg))

    def open_student_form_from_home(self):
        self.open_student_form()

    def open_payment_dashboard_from_home(self):
        self.navigate(self.fees_page_index)

    def open_attendance_from_home(self, batch_id: int | None = None):
        target_batch_id = (
            batch_id
            if batch_id is not None
            else self.home_page._preferred_attendance_batch_id
        )
        self.attendance_screen.open_for_date_and_batch(
            target_date=self.home_page._today_provider(),
            batch_id=target_batch_id,
        )
        self.navigate(self.attendance_page_index)

    def open_backup_from_home(self):
        dialog = BackupScreen(self)
        dialog.exec()
        self.home_page.refresh()

    def open_transaction_from_home(self):
        dialog = TransactionDialog(self)
        if dialog.exec():
            self.finance_dashboard.refresh_dashboard()
            self.home_page.refresh()

    def can_go_back(self) -> bool:
        """Return whether navigating back will switch to a previous page."""
        return bool(self.navigation_history) or (
            self.current_page_index != self.home_page_index
        )

    def go_back(self) -> bool:
        """Navigate back to the previous page in router history."""
        if self.navigation_history:
            previous_index = self.navigation_history.pop()
            self.navigate(previous_index, record_history=False)
            return True

        if self.current_page_index != self.home_page_index:
            self.navigate(self.home_page_index, record_history=False)
            return True

        return False

    def navigate(self, index: int, record_history: bool = True) -> None:
        if index < 0 or index >= self.pages.count():
            return

        if (
            record_history
            and self._has_navigated
            and index != self.current_page_index
        ):
            self.navigation_history.append(self.current_page_index)
            if len(self.navigation_history) > 50:
                self.navigation_history.pop(0)

        self._has_navigated = True
        self.current_page_index = index
        self.pages.setCurrentIndex(index)
        if index == self.home_page_index and not self.home_page.isVisible():
            self.home_page.refresh()
        elif (
            index == self.fees_page_index
            and not self.payment_dashboard.isVisible()
        ):
            self.payment_dashboard.refresh()
        elif (
            index == self.students_page_index
            and not self.student_directory.isVisible()
        ):
            self.student_directory.refresh()
        elif (
            index == self.student_profile_page_index
            and not self.student_profile_page.isVisible()
            and self.student_profile_page.student_id is not None
        ):
            self.student_profile_page.refresh()
        elif (
            index == self.add_student_page_index
            and not self.student_form_page.isVisible()
        ):
            self.student_form_page.reload_batches()
        elif (
            index == self.attendance_page_index
            and not self.attendance_screen.isVisible()
        ):
            self.attendance_screen.refresh()
        elif (
            index == self.attendance_reports_page_index
            and not self.attendance_reports_screen.isVisible()
        ):
            self.attendance_reports_screen.load_data()

        active_index = self._active_sidebar_index(index)
        for button_index, button in self.nav_buttons.items():
            is_active = button_index == active_index
            button.setProperty("active", is_active)
            button.style().unpolish(button)
            button.style().polish(button)

        is_settings_active = active_index == self.settings_page_index
        self.settings_button.setProperty("active", is_settings_active)
        self.settings_button.style().unpolish(self.settings_button)
        self.settings_button.style().polish(self.settings_button)

        self._refresh_nav_icons()

def _confirm_past_dues_dialog(title, message):
    confirmation = QMessageBox.question(
        None,
        title,
        message,
        QMessageBox.StandardButton.Yes
        | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    return confirmation == QMessageBox.StandardButton.Yes


if __name__ == "__main__":
    create_startup_backup()
    initialize_database()
    run_startup_repairs()

    app = QApplication(sys.argv)
    get_theme_manager().load_from_settings()
    generate_startup_monthly_dues(
        confirm_past_dues=_confirm_past_dues_dialog
    )

    window = MyDesk()
    window.show()

    sys.exit(app.exec())