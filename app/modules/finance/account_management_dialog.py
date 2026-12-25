from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QLabel,
    QLineEdit,
    QComboBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QMessageBox,
    QHeaderView,
)

from PySide6.QtCore import Qt

from app.modules.finance import account_service


class AccountManagementDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Account Management")
        self.setMinimumSize(850, 550)
        self.setModal(True)

        self.setup_ui()


    def setup_ui(self):
        main_layout = QVBoxLayout(self)

        heading = QLabel("Manage Your Accounts")
        heading.setStyleSheet("""
            font-size: 22px;
            font-weight: bold;
            color: #E5E7EB;
            border: none;
        """)

        main_layout.addWidget(heading)

        form_layout = QFormLayout()

        self.account_name_input = QLineEdit()
        self.account_name_input.setPlaceholderText("e.g. Personal Savings")

        self.account_type_combo = QComboBox()
        self.account_type_combo.addItems(["Cash", "Bank"])

        self.opening_balance_input = QLineEdit()
        self.opening_balance_input.setPlaceholderText("e.g. 5000")

        form_layout.addRow("Account Name:", self.account_name_input)
        form_layout.addRow("Account Type:", self.account_type_combo)
        form_layout.addRow("Opening Balance (₹):", self.opening_balance_input)

        main_layout.addLayout(form_layout)

        self.create_button = QPushButton("Create Account")
        self.create_button.clicked.connect(self.create_account)

        main_layout.addWidget(self.create_button)        

        accounts_heading = QLabel("Your Accounts")
        accounts_heading.setStyleSheet("""
            font-size: 18px;
            font-weight: bold;
            color: #E5E7EB;
            border: none;
        """)

        main_layout.addWidget(accounts_heading)

        self.accounts_table = QTableWidget()

        self.accounts_table.setStyleSheet("""
            QTableWidget {
                background-color: #1E293B;
                color: #E5E7EB;
                gridline-color: #475569;
                border: 1px solid #475569;
                border-radius: 8px;
                alternate-background-color: #263449;
            }

            QTableWidget::item {
                color: #E5E7EB;
                padding: 8px;
                border-bottom: 1px solid #334155;
            }

            QTableWidget::item:selected {
                background-color: #356CCB;
                color: white;
            }

            QHeaderView::section {
                background-color: #172235;
                color: white;
                padding: 10px;
                border: 1px solid #475569;
                font-weight: bold;
            }
        """)

        self.accounts_table.setColumnCount(5)
        self.accounts_table.setHorizontalHeaderLabels([
            "Account Name",
            "Type",
            "Opening Balance",
            "Current Balance",
            "Status",
        ])

        self.accounts_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.Stretch
        )

        self.accounts_table.setEditTriggers(
            QTableWidget.NoEditTriggers
        )

        main_layout.addWidget(self.accounts_table)

        self.load_accounts()

        action_layout = QHBoxLayout()

        self.edit_button = QPushButton("Edit Selected")
        self.toggle_button = QPushButton("Activate / Deactivate")

        self.edit_button.clicked.connect(self.edit_account)
        self.toggle_button.clicked.connect(self.toggle_account_status)

        action_layout.addWidget(self.edit_button)
        action_layout.addWidget(self.toggle_button)
        action_layout.addStretch()

        main_layout.addLayout(action_layout)

    def create_account(self):
        try:
            account_name = self.account_name_input.text().strip()
            balance_text = self.opening_balance_input.text().strip()

            if not account_name:
                raise ValueError("Please enter an account name.")

            if not balance_text.isdigit():
                raise ValueError(
                    "Opening balance must be a valid whole number."
                )

            account_service.create_account(
                account_name=account_name,
                account_type=self.account_type_combo.currentText().lower(),
                opening_balance=int(balance_text),
            )

            QMessageBox.information(
                self,
                "Success",
                "Account created successfully!",
            )

            self.account_name_input.clear()
            self.opening_balance_input.clear()
            self.load_accounts()

        except ValueError as error:
            QMessageBox.warning(self, "Invalid Account", str(error))

        except Exception as error:
            QMessageBox.critical(
                self,
                "Error",
                f"Could not create account:\n{error}",
            )

    def load_accounts(self):
        accounts = account_service.get_accounts(active_only=False)

        self.accounts_table.setRowCount(len(accounts))

        for row, account in enumerate(accounts):
            current_balance = account_service.get_account_balance(
                account["id"]
            )

            values = [
                account["account_name"],
                account["account_type"].title(),
                f"₹{account['opening_balance']:,.2f}",
                f"₹{current_balance:,.2f}",
                "Active" if account["is_active"] else "Inactive",
            ]

            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)

                if column in (2, 3):
                    item.setTextAlignment(
                        Qt.AlignRight | Qt.AlignVCenter
                    )

                self.accounts_table.setItem(row, column, item)

    def get_selected_account(self):
        selected_row = self.accounts_table.currentRow()

        if selected_row < 0:
            QMessageBox.warning(
                self,
                "No Selection",
                "Please select an account first.",
            )
            return None

        accounts = account_service.get_accounts(active_only=False)

        if selected_row >= len(accounts):
            return None

        return accounts[selected_row]

    def toggle_account_status(self):
        account = self.get_selected_account()

        if account is None:
            return

        new_status = not bool(account["is_active"])

        action = "activate" if new_status else "deactivate"

        confirm = QMessageBox.question(
            self,
            "Confirm Action",
            f"Are you sure you want to {action} "
            f"'{account['account_name']}'?",
        )

        if confirm != QMessageBox.Yes:
            return

        try:
            account_service.set_account_active(
                account["id"],
                new_status,
            )

            self.load_accounts()

            QMessageBox.information(
                self,
                "Success",
                f"Account {action}d successfully.",
            )

        except Exception as error:
            QMessageBox.critical(
                self,
                "Error",
                f"Could not update account status:\n{error}",
            )

    def edit_account(self):
        account = self.get_selected_account()

        if account is None:
            return

        self.account_name_input.setText(account["account_name"])
        self.account_type_combo.setCurrentText(
            account["account_type"].title()
        )
        self.opening_balance_input.setText(
            str(account["opening_balance"])
        )

        self.create_button.setStyleSheet(
            "background-color: #D97706; color: white;"
        )

        self.editing_account_id = account["id"]

        self.create_button.setText("Update Account")
        self.create_button.clicked.disconnect()
        self.create_button.clicked.connect(self.update_account)

    def update_account(self):
        try:
            account_name = self.account_name_input.text().strip()
            balance_text = self.opening_balance_input.text().strip()

            if not account_name:
                raise ValueError("Please enter an account name.")

            if not balance_text.isdigit():
                raise ValueError(
                    "Opening balance must be a valid whole number."
                )

            account_service.update_account(
                account_id=self.editing_account_id,
                account_name=account_name,
                account_type=self.account_type_combo.currentText().lower(),
                opening_balance=int(balance_text),
            )

            QMessageBox.information(
                self,
                "Success",
                "Account updated successfully!",
            )

            self.editing_account_id = None
            self.account_name_input.clear()
            self.opening_balance_input.clear()

            self.create_button.clicked.disconnect()
            self.create_button.setText("Create Account")
            self.create_button.clicked.connect(self.create_account)

            self.load_accounts()

        except ValueError as error:
            QMessageBox.warning(self, "Invalid Account", str(error))

        except Exception as error:
            QMessageBox.critical(
                self,
                "Error",
                f"Could not update account:\n{error}",
            )
