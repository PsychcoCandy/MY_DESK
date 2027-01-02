
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QPushButton,
    QMessageBox,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor

from app.modules.finance import transaction_service
from app.ui.styles import build_app_stylesheet
from app.ui.theme import get_theme


class RecycleBinDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Deleted Transactions | Recycle Bin")
        self.setMinimumSize(850, 500)
        self.setModal(True)

        self.setup_ui()
        self.setStyleSheet(build_app_stylesheet(get_theme()))
        self.load_deleted_transactions()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(14)
        main_layout.setContentsMargins(20, 20, 20, 20)

        heading = QLabel("Recycle Bin")
        heading.setObjectName("sectionHeading")

        main_layout.addWidget(heading)

        subtitle = QLabel(
            "View and restore previously deleted transactions."
        )
        subtitle.setObjectName("muted")

        main_layout.addWidget(subtitle)

        self.transactions_table = QTableWidget()
        self.transactions_table.setColumnCount(5)
        self.transactions_table.setHorizontalHeaderLabels([
            "Date",
            "Type",
            "Category",
            "Description",
            "Amount",
        ])

        self.transactions_table.setAlternatingRowColors(True)
        self.transactions_table.verticalHeader().setVisible(False)
        self.transactions_table.verticalHeader().setDefaultSectionSize(42)

        header = self.transactions_table.horizontalHeader()

        for column in (0, 1, 2, 4):
            header.setSectionResizeMode(
                column,
                QHeaderView.ResizeToContents,
            )

        header.setSectionResizeMode(3, QHeaderView.Stretch)

        main_layout.addWidget(self.transactions_table)

        button_layout = QHBoxLayout()

        self.restore_button = QPushButton("Restore Selected")
        self.restore_button.setObjectName("successButton")
        self.restore_button.setMinimumHeight(40)

        self.restore_button.clicked.connect(
            self.restore_selected_transaction
        )

        button_layout.addWidget(self.restore_button)

        self.permanent_delete_button = QPushButton("Permanently Delete")
        self.permanent_delete_button.setObjectName("dangerButton")
        self.permanent_delete_button.setMinimumHeight(40)

        button_layout.addWidget(self.permanent_delete_button)

        self.permanent_delete_button.clicked.connect(
            self.permanently_delete_selected_transaction
        )

        self.close_button = QPushButton("Close")
        self.close_button.setObjectName("secondaryButton")
        self.close_button.setMinimumHeight(40)

        self.close_button.clicked.connect(self.reject)

        button_layout.addWidget(self.close_button)

        main_layout.addLayout(button_layout)

    def load_deleted_transactions(self):
        theme = get_theme()
        transactions = transaction_service.get_deleted_transactions()

        self.transactions_table.setRowCount(
            max(len(transactions), 1)
        )

        if not transactions:
            self.transactions_table.setSpan(0, 0, 1, 5)

            empty_item = QTableWidgetItem(
                "Recycle Bin is empty."
            )
            empty_item.setTextAlignment(Qt.AlignCenter)
            empty_item.setForeground(QColor(theme.text_muted))
            empty_item.setFlags(
                empty_item.flags() & ~Qt.ItemFlag.ItemIsEditable
            )

            self.transactions_table.setItem(0, 0, empty_item)
            self.restore_button.setEnabled(False)
            return

        self.restore_button.setEnabled(True)

        for row, transaction in enumerate(transactions):
            values = [
                transaction["transaction_date"],
                transaction["transaction_type"].title(),
                transaction["category"],
                transaction["description"] or "",
                f"₹{transaction['amount']:,.2f}",
            ]

            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setFlags(
                    item.flags() & ~Qt.ItemFlag.ItemIsEditable
                )

                if column == 4:
                    item.setFont(
                        QFont(theme.font_sans, 10, QFont.Weight.Bold)
                    )
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight
                        | Qt.AlignmentFlag.AlignVCenter
                    )

                    if transaction["transaction_type"] == "income":
                        item.setForeground(QColor(theme.good))
                    else:
                        item.setForeground(QColor(theme.bad))

                self.transactions_table.setItem(row, column, item)

            self.transactions_table.item(row, 0).setData(
                Qt.ItemDataRole.UserRole,
                transaction["id"],
            )

    def permanently_delete_selected_transaction(self):
        row = self.transactions_table.currentRow()

        if row < 0:
            QMessageBox.warning(
                self,
                "No Transaction Selected",
                "Please select a transaction to permanently delete.",
            )
            return

        item = self.transactions_table.item(row, 0)

        if item is None:
            return

        transaction_id = item.data(Qt.ItemDataRole.UserRole)

        if transaction_id is None:
            return

        reply = QMessageBox.warning(
            self,
            "Permanent Deletion",
            "This transaction will be permanently deleted.\n"
            "This action cannot be undone.\n\n"
            "Are you sure you want to continue?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        success = transaction_service.permanently_delete_transaction(
            transaction_id
        )

        if success:
            QMessageBox.information(
                self,
                "Transaction Deleted",
                "The transaction was permanently deleted.",
            )
        else:
            QMessageBox.warning(
                self,
                "Deletion Failed",
                "Could not permanently delete the transaction.",
            )

        self.load_deleted_transactions()

    def restore_selected_transaction(self):
        row = self.transactions_table.currentRow()

        if row < 0:
            QMessageBox.warning(
                self,
                "No Transaction Selected",
                "Please select a transaction to restore.",
            )
            return

        item = self.transactions_table.item(row, 0)

        if item is None:
            return

        transaction_id = item.data(Qt.ItemDataRole.UserRole)

        if transaction_id is None:
            return

        reply = QMessageBox.question(
            self,
            "Confirm Restoration",
            "Are you sure you want to restore this transaction?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        success = transaction_service.restore_transaction(
            transaction_id
        )

        if success:
            QMessageBox.information(
                self,
                "Transaction Restored",
                "The transaction has been restored successfully.",
            )
            self.load_deleted_transactions()
        else:
            QMessageBox.warning(
                self,
                "Restoration Failed",
                "Could not restore the selected transaction.",
            )
            self.load_deleted_transactions()
