from datetime import date

from PySide6.QtCore import Qt, QDate
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QLabel,
    QComboBox,
    QLineEdit,
    QDateEdit,
    QPushButton,
    QMessageBox,
)

from app.modules.finance import transaction_service
from app.modules.finance import account_service




class TransactionDialog(QDialog):
    def __init__(self, parent=None, transaction=None):
        super().__init__(parent)

        self.transaction = transaction

        self.setWindowTitle(
            "Edit Transaction" if transaction else "Add Transaction"
        )
        self.setMinimumWidth(420)
        self.setModal(True)

        self.setup_ui()

        if self.transaction:
            self.load_transaction()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        self.type_combo = QComboBox()
        self.type_combo.addItems(["Income", "Expense"])

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd MMM yyyy")
        self.date_edit.setDate(date.today())

        self.amount_input = QLineEdit()
        self.amount_input.setPlaceholderText("Enter amount")

        self.account_combo = QComboBox()
        self.category_combo = QComboBox()

        self.description_input = QLineEdit()
        self.description_input.setPlaceholderText("Optional description")

        form_layout.addRow("Transaction Type:", self.type_combo)
        form_layout.addRow("Date:", self.date_edit)
        form_layout.addRow("Amount (₹):", self.amount_input)
        form_layout.addRow("Account:", self.account_combo)
        form_layout.addRow("Category:", self.category_combo)
        form_layout.addRow("Description:", self.description_input)

        main_layout.addLayout(form_layout)

        button_layout = QHBoxLayout()

        self.save_button = QPushButton("Save Transaction")
        self.cancel_button = QPushButton("Cancel")

        self.save_button.setStyleSheet("""
            QPushButton {
                background-color: #2563EB;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 10px 18px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1D4ED8;
            }
            QPushButton:disabled {
                background-color: #475569;
                color: #94A3B8;
            }
        """)

        self.cancel_button.setStyleSheet("""
            QPushButton {
                background-color: #334155;
                color: white;
                border: 1px solid #475569;
                border-radius: 6px;
                padding: 10px 18px;
            }
            QPushButton:hover {
                background-color: #475569;
            }
        """)

        self.save_button.clicked.connect(self.save_transaction)
        self.cancel_button.clicked.connect(self.reject)

        button_layout.addWidget(self.save_button)
        button_layout.addWidget(self.cancel_button)

        main_layout.addLayout(button_layout)

        self.type_combo.currentTextChanged.connect(
            self.update_categories
        )

        self.load_accounts()
        self.update_categories()

    def load_accounts(self):
        self.account_combo.clear()

        accounts = account_service.get_accounts(active_only=True)

        if not accounts:
            self.account_combo.addItem("No active accounts", None)
            self.save_button.setEnabled(False)
            return

        self.save_button.setEnabled(True)

        for account in accounts:
            self.account_combo.addItem(
                account["account_name"],
                account["id"],
            )

    def update_categories(self):
        self.category_combo.clear()

        if self.type_combo.currentText() == "Income":
            categories = transaction_service.INCOME_CATEGORIES
        else:
            categories = transaction_service.EXPENSE_CATEGORIES

        self.category_combo.addItems(categories)

    def load_transaction(self):
        transaction = self.transaction

        self.type_combo.setCurrentText(
            transaction["transaction_type"].title()
        )

        self.update_categories()

        self.date_edit.setDate(
            QDate.fromString(
                transaction["transaction_date"],
                "yyyy-MM-dd",
            )
        )

        self.amount_input.setText(str(transaction["amount"]))

        self.account_combo.setCurrentIndex(
            self.account_combo.findData(transaction["account_id"])
        )

        self.category_combo.setCurrentText(
            transaction["category"]
        )

        self.description_input.setText(
            transaction["description"] or ""
        )

    def save_transaction(self):
        try:
            amount_text = self.amount_input.text().strip()

            if not amount_text.isdigit():
                raise ValueError("Please enter a valid whole-number amount.")

            account_id = self.account_combo.currentData()

            if account_id is None:
                raise ValueError("Please select an active account.")

            transaction_type = self.type_combo.currentText().lower()

            transaction_data = {
                "transaction_type": transaction_type,
                "amount": int(amount_text),
                "category": self.category_combo.currentText(),
                "account_id": account_id,
                "transaction_date": self.date_edit.date().toString("yyyy-MM-dd"),
                "description": self.description_input.text().strip() or None,
            }

            if self.transaction:
                transaction_service.update_transaction(
                    transaction_id=self.transaction["id"],
                    **transaction_data,
                )
            else:
                transaction_service.create_transaction(**transaction_data)

            QMessageBox.information(
                self,
                "Success",
                "Transaction saved successfully!",
            )

            self.accept()

        except ValueError as error:
            QMessageBox.warning(self, "Invalid Transaction", str(error))

        except Exception as error:
            QMessageBox.critical(
                self,
                "Error",
                f"Could not save transaction:\n{error}",
            )
