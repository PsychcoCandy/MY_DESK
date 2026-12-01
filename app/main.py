from app.modules.tuition.student_directory import StudentDirectory
import sys
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame,
    QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QStackedWidget, QScrollArea
)
from PySide6.QtCore import Qt
from app.modules.tuition.student_form import StudentForm
from app.modules.tuition.bulk_fee_waiver import BulkFeeWaiver

class MyDesk(QMainWindow):
    def __init__(self):
        super().__init__()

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
        self.pages.addWidget(
            self.create_module_page(
                "Finance Manager",
                "Track your personal income, expenses and savings.",
                "Your personal finance workspace will be built here."
            )
        )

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
        layout.addWidget(waiver_card)
        layout.addStretch()

        scroll_area.setWidget(content_widget)
        page_layout.addWidget(scroll_area)

        return page




    def open_student_form(self):
        dialog = StudentForm(self)

        if dialog.exec():
            self.student_directory.refresh()
            
    def navigate(self, index):
        self.pages.setCurrentIndex(index)

        for button_index, button in self.nav_buttons.items():
            button.setProperty("active", button_index == index)
            button.style().unpolish(button)
            button.style().polish(button)


if __name__ == "__main__":
    app = QApplication(sys.argv)

    window = MyDesk()
    window.show()

    sys.exit(app.exec())
