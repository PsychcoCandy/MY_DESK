
from PySide6.QtCore import Qt, QSignalBlocker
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
from app.ui.theme import (
    DEFAULT_THEME_MODE,
    get_theme,
    get_theme_manager,
    normalize_theme_mode,
)

from pathlib import Path
from app.database.db import DATABASE_PATH
from app.modules.tuition.backup_screen import BackupScreen

class SettingsPage(QWidget):
    def __init__(self):
        super().__init__()

        initialize_settings()

        self.setObjectName("pageCanvas")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self.theme_manager = get_theme_manager()
        self.build_interface()
        self.apply_theme(get_theme())
        self.theme_manager.theme_changed.connect(self.apply_theme)
        self.theme_manager.mode_changed.connect(self._sync_appearance_combo)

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
            button = QPushButton(section.replace("&", "&&"))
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
            heading.setObjectName("sectionHeading")

            panel_layout.addWidget(heading)

            if index == 0:
                # Appearance setting
                appearance_title = QLabel("Appearance")
                appearance_title.setStyleSheet(
                    "font-size: 15px; font-weight: bold;"
                )

                appearance_description = QLabel(
                    "Choose Light (Warm Sand), Dark, or follow your System theme."
                )
                appearance_description.setObjectName("muted")
                appearance_description.setWordWrap(True)

                panel_layout.addWidget(appearance_title)
                panel_layout.addWidget(appearance_description)

                self.appearance_combo = QComboBox()
                self.appearance_combo.addItem("Light", "light")
                self.appearance_combo.addItem("Dark", "dark")
                self.appearance_combo.addItem("System", "system")

                self.appearance_combo.setFixedWidth(220)
                self.appearance_combo.setMinimumHeight(38)

                saved_appearance = normalize_theme_mode(
                    get_setting("appearance", DEFAULT_THEME_MODE)
                )
                self._sync_appearance_combo(saved_appearance)

                self.appearance_combo.currentIndexChanged.connect(
                    self._on_appearance_changed
                )

                panel_layout.addWidget(self.appearance_combo)
                panel_layout.addSpacing(12)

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
                    "Open Backup && Restore"
                )
                self.open_backup_button.setObjectName("primaryButton")
                self.open_backup_button.setCursor(
                    Qt.CursorShape.PointingHandCursor
                )
                self.open_backup_button.setFixedWidth(220)
                self.open_backup_button.setMinimumHeight(40)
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

    def _sync_appearance_combo(self, mode):
        appearance_index = self.appearance_combo.findData(mode)
        if appearance_index >= 0:
            with QSignalBlocker(self.appearance_combo):
                self.appearance_combo.setCurrentIndex(appearance_index)

    def _on_appearance_changed(self):
        selected_mode = self.appearance_combo.currentData()
        if selected_mode:
            self.theme_manager.set_mode(selected_mode, persist=True)

    def apply_theme(self, theme):
        self.setStyleSheet(f"""
            QWidget#pageCanvas {{
                background-color: {theme.bg};
                color: {theme.text_primary};
                font-family: '{theme.font_sans}';
            }}

            QLabel#pageTitle {{
                font-family: '{theme.font_serif}';
                font-size: 28px;
                font-weight: bold;
                color: {theme.text_primary};
            }}

            QLabel#sectionHeading {{
                font-family: '{theme.font_serif}';
                font-size: 20px;
                font-weight: bold;
                color: {theme.text_primary};
            }}

            QLabel#muted {{
                color: {theme.text_muted};
                font-size: 13px;
            }}

            QFrame#settingsMenu, QFrame#settingsContent {{
                background-color: {theme.surface};
                border: 1px solid {theme.border};
                border-radius: 14px;
            }}

            QPushButton#settingsNav {{
                background-color: transparent;
                color: {theme.sidebar_text};
                border: none;
                border-radius: {theme.radius_control}px;
                text-align: left;
                padding: 12px 14px;
                font-size: 13px;
            }}

            QPushButton#settingsNav:hover {{
                background-color: {theme.sidebar_hover};
                color: {theme.sidebar_text_active};
            }}

            QPushButton#settingsNav[active="true"] {{
                background-color: {theme.sidebar_active_bg};
                color: {theme.sidebar_text_active};
                font-weight: bold;
            }}
        """)

    def open_backup_screen(self):
        dialog = BackupScreen(self)
        dialog.exec()
