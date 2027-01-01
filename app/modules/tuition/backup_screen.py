from pathlib import Path

from datetime import datetime
from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QListWidget,
    QMessageBox,
)

from app.database import db
from app.database.backup_service import (
    create_backup,
    restore_backup,
)


class BackupScreen(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("MY DESK | Backup & Restore")
        self.setMinimumSize(650, 500)
        self.resize(750, 550)

        self.setStyleSheet("""
            QDialog {
                background-color: #0F172A;
                color: #F8FAFC;
            }

            QLabel {
                color: #F8FAFC;
                background-color: transparent;
            }

            QListWidget {
                background-color: #1E293B;
                color: #F8FAFC;
                border: 1px solid #475569;
                border-radius: 7px;
            }

            QListWidget::item {
                color: #F8FAFC;
                padding: 9px;
            }

            QListWidget::item:selected {
                background-color: #356CCB;
                color: white;
            }
        """)

        self.setup_ui()

        self.load_backups()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(15)

        title = QLabel("Backup & Restore")
        title.setStyleSheet("""
            font-size: 22px;
            font-weight: bold;
        """)

        subtitle = QLabel(
            "Create a safe copy of your MY DESK data "
            "or restore it from an earlier backup."
        )
        subtitle.setWordWrap(True)

        backup_dir = db.DATA_DIR / "backups"
        self.backup_folder_label = QLabel(
            f"Backup folder: {backup_dir}"
        )
        self.backup_folder_label.setWordWrap(True)
        self.backup_folder_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.backup_folder_label.setStyleSheet("""
            color: #94A3B8;
            font-size: 12px;
        """)

        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(self.backup_folder_label)
        backup_label = QLabel("Available Backups")
        backup_label.setStyleSheet("""
            font-size: 16px;
            font-weight: bold;
        """)

        self.backup_list = QListWidget()
        self.backup_list.setMinimumHeight(200)
        self.backup_list.setStyleSheet("""
            QListWidget {
                background-color: #1E293B;
                color: #F8FAFC;
                border: 1px solid #475569;
                border-radius: 7px;
                padding: 6px;
            }

            QListWidget::item {
                padding: 9px;
                border-radius: 4px;
            }

            QListWidget::item:selected {
                background-color: #356CCB;
                color: white;
            }
        """)

        layout.addWidget(backup_label)
        layout.addWidget(self.backup_list)

        button_layout = QHBoxLayout()

        self.create_button = QPushButton("Create Backup")
        self.refresh_button = QPushButton("Refresh List")
        self.restore_button = QPushButton("Restore Selected Backup")

        for button in (
            self.create_button,
            self.refresh_button,
            self.restore_button,
        ):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setMinimumHeight(40)
            button.setStyleSheet("""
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

                QPushButton:disabled {
                    background-color: #64748B;
                    color: #CBD5E1;
                }
            """)
        self.create_button.clicked.connect(self.create_backup)
        self.refresh_button.clicked.connect(self.load_backups)
        self.restore_button.clicked.connect(self.restore_selected_backup)

        button_layout.addWidget(self.create_button)
        button_layout.addWidget(self.refresh_button)
        button_layout.addWidget(self.restore_button)

        layout.addLayout(button_layout)

    def show_message(self, icon, title, message):
        box = QMessageBox(self)
        box.setIcon(icon)
        box.setWindowTitle(title)
        box.setText(message)
        box.setStyleSheet("""
            QMessageBox {
                background-color: #0F172A;
                color: #F8FAFC;
            }

            QMessageBox QLabel {
                color: #F8FAFC;
                background-color: transparent;
            }

            QMessageBox QPushButton {
                background-color: #356CCB;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 18px;
                min-width: 75px;
                font-weight: bold;
            }

            QMessageBox QPushButton:hover {
                background-color: #477FDF;
            }
        """)
        return box

    def load_backups(self):
        backup_dir = db.DATA_DIR / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)

        self.backup_list.clear()

        backups = sorted(
            backup_dir.glob("my_desk_backup_*.db"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )

        for backup in backups:
            modified = datetime.fromtimestamp(
                backup.stat().st_mtime
            ).strftime("%d-%m-%Y %I:%M %p")

            size_kb = backup.stat().st_size / 1024

            self.backup_list.addItem(
                f"{backup.name}  |  {modified}  |  {size_kb:.1f} KB"
            )

            self.backup_list.item(
                self.backup_list.count() - 1
            ).setData(Qt.ItemDataRole.UserRole, str(backup))

    def create_backup(self):
        try:
            backup_path = create_backup()

            self.show_message(
                QMessageBox.Icon.Information,
                "Backup Successful",
                f"Your backup was created successfully:\n\n"
                f"{backup_path.name}",
            ).exec()

            self.load_backups()

        except Exception as error:
            self.show_message(
                QMessageBox.Icon.Critical,
                "Backup Failed",
                f"Could not create backup:\n\n{error}",
            ).exec()

    def restore_selected_backup(self):
        selected_item = self.backup_list.currentItem()

        if selected_item is None:
            self.show_message(
                QMessageBox.Icon.Warning,
                "No Backup Selected",
                "Please select a backup file to restore.",
            ).exec()
            return

        backup_path = selected_item.data(
            Qt.ItemDataRole.UserRole
        )

        confirmation = self.show_message(
            QMessageBox.Icon.Warning,
            "Confirm Restore",
            "Restoring this backup will replace your current MY DESK data.\n\n"
            "A safety backup of your current data will be created automatically.\n\n"
            "Do you want to continue?",
        )

        confirmation.setStandardButtons(
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No
        )
        confirmation.setDefaultButton(
            QMessageBox.StandardButton.No
        )

        if confirmation.exec() != QMessageBox.StandardButton.Yes:
            return

        try:
            safety_backup = restore_backup(backup_path)

            self.show_message(
                QMessageBox.Icon.Information,
                "Restore Successful",
                "Your data has been restored successfully.\n\n"
                f"A safety backup was saved as:\n"
                f"{safety_backup.name}\n\n"
                "Please close and reopen MY DESK.",
            ).exec()

            self.load_backups()

        except Exception as error:
            self.show_message(
                QMessageBox.Icon.Critical,
                "Restore Failed",
                f"Could not restore backup:\n\n{error}",
            ).exec()