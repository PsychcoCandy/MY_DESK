
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QFrame,
    QPushButton,
    QStackedWidget,
    QComboBox
)

from app.modules.settings.settings_service import (
    initialize_settings,
    get_setting,
    save_setting,
)

from pathlib import Path
from app.database.db import DATABASE_PATH
from app.modules.tuition.backup_screen import BackupScreen

class SettingsPage(QWidget):
    def __init__(self):
        super().__init__()

        initialize_settings()

        self.setStyleSheet("""
            QWidget {
                background-color: #0F172A;
                color: #E5E7EB;
                font-family: 'Segoe UI';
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

            QFrame#settingsMenu {
                background-color: #172235;
                border: 1px solid #26364D;
                border-radius: 12px;
            }

            QPushButton#settingsNav {
                background-color: transparent;
                color: #AAB7C9;
                border: none;
                border-radius: 7px;
                text-align: left;
                padding: 12px 14px;
                font-size: 13px;
            }

            QPushButton#settingsNav:hover {
                background-color: #202F45;
                color: white;
            }

            QPushButton#settingsNav[active="true"] {
                background-color: #29466F;
                color: white;
                font-weight: bold;
            }

            QFrame#settingsContent {
                background-color: #172235;
                border: 1px solid #26364D;
                border-radius: 12px;
            }
        """)

        self.build_interface()

    def build_interface(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(40, 35, 40, 35)
        main_layout.setSpacing(18)

        title = QLabel("Settings")
        title.setObjectName("pageTitle")

        subtitle = QLabel(
            "Manage MY DESK preferences and application settings."
        )
        subtitle.setObjectName("muted")

        main_layout.addWidget(title)
        main_layout.addWidget(subtitle)
        main_layout.addSpacing(12)

        # Settings body
        body_layout = QHBoxLayout()
        body_layout.setSpacing(18)

        # Left navigation
        self.settings_menu = QFrame()
        self.settings_menu.setObjectName("settingsMenu")
        self.settings_menu.setFixedWidth(190)

        menu_layout = QVBoxLayout(self.settings_menu)
        menu_layout.setContentsMargins(10, 15, 10, 15)
        menu_layout.setSpacing(6)

        self.section_buttons = []

        sections = [
            "General",
            "Data & Backup",
            "Admin",
            "About",
        ]

        for index, section in enumerate(sections):
            button = QPushButton(section)
            button.setObjectName("settingsNav")
            button.setCursor(
                Qt.CursorShape.PointingHandCursor
            )
            button.setMinimumHeight(42)

            button.clicked.connect(
                lambda checked=False, i=index: self.show_section(i)
            )

            menu_layout.addWidget(button)
            self.section_buttons.append(button)

        menu_layout.addStretch()

        # Right content area
        self.content_stack = QStackedWidget()

        for index, section in enumerate(sections):
            panel = QFrame()
            panel.setObjectName("settingsContent")

            panel_layout = QVBoxLayout(panel)
            panel_layout.setContentsMargins(25, 25, 25, 25)
            panel_layout.setSpacing(15)

            heading = QLabel(section)
            heading.setObjectName("pageTitle")
            heading.setStyleSheet("font-size: 20px;")

            panel_layout.addWidget(heading)

            if index == 0:
                # Startup Page setting
                startup_title = QLabel("Startup Page")
                startup_title.setStyleSheet(
                    "font-size: 15px; font-weight: bold;"
                )

                startup_description = QLabel(
                    "Choose which page opens when MY DESK starts."
                )
                startup_description.setObjectName("muted")

                panel_layout.addWidget(startup_title)
                panel_layout.addWidget(startup_description)

                self.startup_combo = QComboBox()
                self.startup_combo.addItem("Dashboard", 0)
                self.startup_combo.addItem("Tuition Manager", 1)
                self.startup_combo.addItem("Finance Manager", 2)

                self.startup_combo.setFixedWidth(220)
                self.startup_combo.setMinimumHeight(38)

                self.startup_combo.setStyleSheet("""
                    QComboBox {
                        background-color: #0F172A;
                        color: #E5E7EB;
                        border: 1px solid #334155;
                        border-radius: 7px;
                        padding: 8px 12px;
                    }

                    QComboBox::drop-down {
                        border: none;
                        width: 25px;
                    }

                    QComboBox QAbstractItemView {
                        background-color: #172235;
                        color: #E5E7EB;
                        selection-background-color: #29466F;
                    }
                """)

                panel_layout.addWidget(self.startup_combo)

                saved_startup = int(
                    get_setting("startup_page", "0")
                )

                startup_index = self.startup_combo.findData(
                    saved_startup
                )

                if startup_index >= 0:
                    self.startup_combo.setCurrentIndex(startup_index)

                self.startup_combo.currentIndexChanged.connect(
                    lambda: save_setting(
                        "startup_page",
                        self.startup_combo.currentData()
                    )
                )

                panel_layout.addStretch()

            elif index == 1:
                # Data & Backup section

                database_title = QLabel("Database Information")
                database_title.setStyleSheet(
                    "font-size: 15px; font-weight: bold;"
                )

                database_description = QLabel(
                    "Information about your MY DESK database."
                )
                database_description.setObjectName("muted")

                panel_layout.addWidget(database_title)
                panel_layout.addWidget(database_description)

                # Database location
                database_path_label = QLabel(
                    f"Location: {DATABASE_PATH}"
                )
                database_path_label.setObjectName("muted")
                database_path_label.setWordWrap(True)

                # Database size
                database_path = Path(DATABASE_PATH)

                if database_path.exists():
                    database_size = database_path.stat().st_size
                    size_mb = database_size / (1024 * 1024)
                    size_text = f"{size_mb:.2f} MB"
                else:
                    size_text = "Not found"

                database_size_label = QLabel(
                    f"Database Size: {size_text}"
                )
                database_size_label.setObjectName("muted")

                panel_layout.addWidget(database_path_label)
                panel_layout.addWidget(database_size_label)

                backup_title = QLabel("Backup & Restore")
                backup_title.setStyleSheet(
                    "font-size: 15px; font-weight: bold;"
                )

                backup_description = QLabel(
                    "Manage your application data backups."
                )
                backup_description.setObjectName("muted")

                panel_layout.addSpacing(20)
                panel_layout.addWidget(backup_title)
                panel_layout.addWidget(backup_description)

                self.open_backup_button = QPushButton(
                    "Open Backup & Restore"
                )
                self.open_backup_button.setCursor(
                    Qt.CursorShape.PointingHandCursor
                )
                self.open_backup_button.setFixedWidth(220)
                self.open_backup_button.setMinimumHeight(40)
                self.open_backup_button.setStyleSheet("""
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
                self.open_backup_button.clicked.connect(
                    self.open_backup_screen
                )
                panel_layout.addWidget(self.open_backup_button)

                panel_layout.addStretch()

            else:
                description = QLabel(
                    f"{section} settings will appear here."
                )
                description.setObjectName("muted")

                panel_layout.addWidget(description)
                panel_layout.addStretch()

            self.content_stack.addWidget(panel)

        body_layout.addWidget(self.settings_menu)
        body_layout.addWidget(self.content_stack, 1)

        main_layout.addLayout(body_layout)

        self.show_section(0)

    def show_section(self, index):
        self.content_stack.setCurrentIndex(index)

        for button_index, button in enumerate(
            self.section_buttons
        ):
            button.setProperty(
                "active", button_index == index
            )

            button.style().unpolish(button)
            button.style().polish(button)

    def open_backup_screen(self):
        dialog = BackupScreen(self)
        dialog.exec()
