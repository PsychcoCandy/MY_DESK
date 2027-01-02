from datetime import date
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QFrame,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QSizePolicy,
    QComboBox,
    QPushButton,
    QMessageBox,
)
from PySide6.QtCore import Qt

from app.modules.finance import dashboard_service
from app.modules.finance import reporting_service
from app.modules.finance import transaction_service
from app.modules.finance.transaction_dialog import TransactionDialog
from app.modules.finance.account_management_dialog import AccountManagementDialog
from app.modules.finance.recycle_bin_dialog import RecycleBinDialog
from app.ui.styles import build_table_stylesheet
from app.ui.theme import get_theme, get_theme_manager

from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.ticker import FuncFormatter
from PySide6.QtGui import QFont, QColor



class FinanceDashboard(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("pageCanvas")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setup_ui()
        get_theme_manager().theme_changed.connect(self.on_theme_changed)

    def on_theme_changed(self, _theme):
        selected_year = (
            self.year_selector.currentText()
            if hasattr(self, "year_selector")
            else None
        )
        self.refresh_dashboard(selected_year=selected_year)

    def open_transaction_dialog(self):
        dialog = TransactionDialog(self)

        if dialog.exec():
            self.refresh_dashboard()

    def create_summary_card(self, title, value, color):
        theme = get_theme()
        card = QFrame()
        card.setObjectName("surfaceCard")
        card.setStyleSheet(f"""
            QFrame#surfaceCard {{
                background-color: {theme.surface};
                border: 1px solid {theme.border};
                border-radius: {theme.radius_inner}px;
            }}
        """)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        title_label = QLabel(title)
        title_label.setStyleSheet(f"""
            color: {theme.text_muted};
            font-size: 13px;
            border: none;
        """)

        value_label = QLabel(value)
        value_label.setStyleSheet(f"""
            color: {color};
            font-size: 24px;
            font-weight: bold;
            border: none;
        """)

        layout.addWidget(title_label)
        layout.addWidget(value_label)

        return card

    def create_annual_chart(self, yearly):
        theme = get_theme()
        months = yearly["months"]

        month_names = [
            date(yearly["year"], month["month"], 1).strftime("%b")
            for month in months
        ]

        income = [month["income"] for month in months]
        expenses = [month["expense"] for month in months]
        savings = [month["savings"] for month in months]

        figure = Figure(figsize=(11, 4), dpi=100)
        figure.patch.set_facecolor(theme.chart_bg)

        axes = figure.subplots()
        axes.set_facecolor(theme.chart_plot_bg)

        axes.set_title(
            "Monthly Income, Expenses & Savings",
            color=theme.text_primary,
            fontsize=12,
            fontweight="bold",
            pad=16,
        )

        positions = list(range(len(months)))
        width = 0.25

        axes.bar(
            [x - width for x in positions],
            income,
            width,
            label="Income",
            color=theme.good,
        )

        axes.bar(
            positions,
            expenses,
            width,
            label="Expenses",
            color=theme.bad,
        )

        axes.bar(
            [x + width for x in positions],
            savings,
            width,
            label="Savings",
            color=theme.info,
        )

        axes.margins(y=0.15)
        axes.set_xticks(positions)
        axes.set_xticklabels(month_names)

        axes.set_xlabel("Month", color=theme.chart_text, labelpad=10)

        axes.tick_params(colors=theme.chart_text)
        axes.set_ylabel("Amount (₹)", color=theme.chart_text)

        axes.yaxis.set_major_formatter(
            FuncFormatter(lambda value, position: f"₹{value:,.0f}")
        )

        axes.grid(axis="y", color=theme.chart_grid, alpha=0.6)
        axes.set_axisbelow(True)

        for spine in axes.spines.values():
            spine.set_color(theme.chart_grid)

        axes.legend(
            loc="upper center",
            bbox_to_anchor=(0.5, 1.12),
            ncol=3,
            facecolor=theme.surface,
            edgecolor=theme.border,
            labelcolor=theme.text_primary,
        )

        figure.tight_layout(rect=[0, 0, 1, 0.90])

        canvas = FigureCanvasQTAgg(figure)
        canvas.setMinimumHeight(350)

        canvas.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )

        return canvas

    def clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)

            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

            elif item.layout() is not None:
                sub_layout = item.layout()
                self.clear_layout(sub_layout)
                sub_layout.deleteLater()

    def refresh_yearly_section(self, year_text):
        theme = get_theme()
        year = int(year_text)
        today = date.today()

        yearly = reporting_service.get_yearly_summary(year)

        category_breakdown = (
            reporting_service.get_yearly_category_breakdown(year)
        )

        self.clear_layout(self.yearly_content_layout)

        self.yearly_heading.setText(f"Yearly Overview — {year}")

        yearly_layout = QGridLayout()
        yearly_layout.setSpacing(16)

        yearly_layout.addWidget(
            self.create_summary_card(
                "Annual Income",
                f"₹{yearly['income']:,.2f}",
                theme.good,
            ),
            0, 0,
        )

        yearly_layout.addWidget(
            self.create_summary_card(
                "Annual Expenses",
                f"₹{yearly['expense']:,.2f}",
                theme.bad,
            ),
            0, 1,
        )

        yearly_layout.addWidget(
            self.create_summary_card(
                "Annual Savings",
                f"₹{yearly['savings']:,.2f}",
                theme.info if yearly["savings"] >= 0 else theme.bad,
            ),
            0, 2,
        )

        yearly_layout.addWidget(
            self.create_summary_card(
                "Annual Investment Profit / Loss",
                f"₹{yearly['investment_profit_loss']:,.2f}",
                theme.accent
                if yearly["investment_profit_loss"] >= 0
                else theme.bad,
            ),
            0, 3,
        )

        self.yearly_content_layout.addLayout(yearly_layout)

        chart_heading = QLabel("Annual Financial Chart")
        chart_heading.setObjectName("sectionHeading")

        self.yearly_content_layout.addWidget(chart_heading)

        annual_chart = self.create_annual_chart(yearly)
        self.yearly_content_layout.addWidget(annual_chart)

        monthly_breakdown_heading = QLabel("Monthly Breakdown")
        monthly_breakdown_heading.setObjectName("sectionHeading")

        self.yearly_content_layout.addWidget(monthly_breakdown_heading)

        self.monthly_table = QTableWidget()
        self.monthly_table.setStyleSheet(build_table_stylesheet(theme))

        self.monthly_table.setColumnCount(4)
        self.monthly_table.setHorizontalHeaderLabels([
            "Month",
            "Income",
            "Expenses",
            "Savings",
        ])

        self.monthly_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.monthly_table.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        self.yearly_content_layout.addWidget(self.monthly_table)

        earning_heading = QLabel("Earning")
        earning_heading.setObjectName("sectionHeading")

        self.yearly_content_layout.addWidget(earning_heading)

        self.earning_table = QTableWidget()
        self.earning_table.setAlternatingRowColors(True)
        self.earning_table.setStyleSheet(build_table_stylesheet(theme))

        self.earning_table.setColumnCount(7)
        self.earning_table.setHorizontalHeaderLabels([
            "Month",
            "Job",
            "Tuition",
            "Stock Profits",
            "Mutual Fund Profits",
            "Other Income",
            "Total",
        ])

        self.earning_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.earning_table.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        self.yearly_content_layout.addWidget(self.earning_table)

        self.earning_table.setRowCount(14)
        self.earning_table.setColumnWidth(0, 110)
        self.earning_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )

        earning_categories = category_breakdown["income"]

        for month in range(1, 13):
            row = month - 1

            month_name = date(year, month, 1).strftime("%B")
            self.earning_table.setItem(
                row, 0, QTableWidgetItem(month_name)
            )

            monthly_total = 0

            for column, category in enumerate(
                reporting_service.INCOME_CATEGORIES,
                start=1,
            ):
                amount = earning_categories[category][month]
                monthly_total += amount

                self.earning_table.setItem(
                    row,
                    column,
                    QTableWidgetItem(f"₹{amount:,.2f}"),
                )

            self.earning_table.setItem(
                row,
                6,
                QTableWidgetItem(f"₹{monthly_total:,.2f}"),
            )

        # Annual totals for each income category
        annual_income_totals = {}

        for category in reporting_service.INCOME_CATEGORIES:
            annual_income_totals[category] = sum(
                earning_categories[category][month]
                for month in range(1, 13)
            )

        # Total row
        total_row = 12

        self.earning_table.setItem(
            total_row, 0, QTableWidgetItem("Total")
        )

        annual_total = 0

        for column, category in enumerate(
            reporting_service.INCOME_CATEGORIES,
            start=1,
        ):
            amount = annual_income_totals[category]
            annual_total += amount

            self.earning_table.setItem(
                total_row,
                column,
                QTableWidgetItem(f"₹{amount:,.2f}"),
            )

        self.earning_table.setItem(
            total_row,
            6,
            QTableWidgetItem(f"₹{annual_total:,.2f}"),
        )

        # Average row
        average_row = 13

        self.earning_table.setItem(
            average_row, 0, QTableWidgetItem("Average")
        )

        for column, category in enumerate(
            reporting_service.INCOME_CATEGORIES,
            start=1,
        ):
            average = annual_income_totals[category] / 12

            self.earning_table.setItem(
                average_row,
                column,
                QTableWidgetItem(f"₹{average:,.2f}"),
            )

        self.earning_table.setItem(
            average_row,
            6,
            QTableWidgetItem(f"₹{annual_total / 12:,.2f}"),
        )

        self.earning_table.resizeRowsToContents()

        table_height = (
            self.earning_table.horizontalHeader().height()
            + sum(
                self.earning_table.rowHeight(row)
                for row in range(self.earning_table.rowCount())
            )
            + 2 * self.earning_table.frameWidth()
        )

        self.earning_table.setFixedHeight(table_height)

        self.earning_table.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        expense_heading = QLabel("Expense")
        expense_heading.setObjectName("sectionHeading")

        self.yearly_content_layout.addWidget(expense_heading)

        self.expense_table = QTableWidget()
        self.expense_table.setAlternatingRowColors(True)
        self.expense_table.setStyleSheet(build_table_stylesheet(theme))

        self.expense_table.setColumnCount(7)
        self.expense_table.setHorizontalHeaderLabels([
            "Month",
            "Food",
            "Travel",
            "Shopping / Purchases",
            "Expenses",
            "Other",
            "Total",
        ])

        self.expense_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.expense_table.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        self.expense_table.setRowCount(14)

        self.yearly_content_layout.addWidget(self.expense_table)

        expense_categories = category_breakdown["expense"]

        for month in range(1, 13):
            row = month - 1

            month_name = date(year, month, 1).strftime("%B")
            self.expense_table.setItem(
                row, 0, QTableWidgetItem(month_name)
            )

            monthly_total = 0

            for column, category in enumerate(
                reporting_service.EXPENSE_CATEGORIES,
                start=1,
            ):
                amount = expense_categories[category][month]
                monthly_total += amount

                self.expense_table.setItem(
                    row,
                    column,
                    QTableWidgetItem(f"₹{amount:,.2f}"),
                )

            self.expense_table.setItem(
                row,
                6,
                QTableWidgetItem(f"₹{monthly_total:,.2f}"),
            )

        # Annual totals for each expense category
        annual_expense_totals = {}

        for category in reporting_service.EXPENSE_CATEGORIES:
            annual_expense_totals[category] = sum(
                expense_categories[category][month]
                for month in range(1, 13)
            )

        # Total row
        total_row = 12

        self.expense_table.setItem(
            total_row, 0, QTableWidgetItem("Total")
        )

        annual_total = 0

        for column, category in enumerate(
            reporting_service.EXPENSE_CATEGORIES,
            start=1,
        ):
            amount = annual_expense_totals[category]
            annual_total += amount

            self.expense_table.setItem(
                total_row,
                column,
                QTableWidgetItem(f"₹{amount:,.2f}"),
            )

        self.expense_table.setItem(
            total_row,
            6,
            QTableWidgetItem(f"₹{annual_total:,.2f}"),
        )

        # Average row
        average_row = 13

        self.expense_table.setItem(
            average_row, 0, QTableWidgetItem("Average")
        )

        for column, category in enumerate(
            reporting_service.EXPENSE_CATEGORIES,
            start=1,
        ):
            average = annual_expense_totals[category] / 12

            self.expense_table.setItem(
                average_row,
                column,
                QTableWidgetItem(f"₹{average:,.2f}"),
            )

        self.expense_table.setItem(
            average_row,
            6,
            QTableWidgetItem(f"₹{annual_total / 12:,.2f}"),
        )

        months = yearly["months"]
        self.monthly_table.setRowCount(len(months))

        for row, month_data in enumerate(months):

            month_name = date(
                year,
                month_data["month"],
                1,
            ).strftime("%B")

            values = [
                month_name,
                f"₹{month_data['income']:,.2f}",
                f"₹{month_data['expense']:,.2f}",
                f"₹{month_data['savings']:,.2f}",
            ]

            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)

                if column > 0:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    item.setFont(QFont(theme.font_sans, 10, QFont.Weight.Bold))

                    if column == 1:
                        item.setForeground(QColor(theme.good))
                    elif column == 2:
                        item.setForeground(QColor(theme.bad))
                    elif column == 3:
                        item.setForeground(QColor(theme.info))

                self.monthly_table.setItem(row, column, item)

            if year == today.year and month_data["month"] == today.month:
                for column in range(4):
                    item = self.monthly_table.item(row, column)
                    item.setBackground(QColor(theme.accent_soft))
                    if column == 0:
                        item.setForeground(QColor(theme.accent_soft_text))

        header = self.monthly_table.horizontalHeader()

        header.setSectionResizeMode(
            0,
            QHeaderView.ResizeToContents,
        )

        for column in (1, 2, 3):
            header.setSectionResizeMode(
                column,
                QHeaderView.Stretch,
            )

        self.monthly_table.verticalHeader().setVisible(False)
        self.monthly_table.setAlternatingRowColors(True)
        self.monthly_table.verticalHeader().setDefaultSectionSize(42)

        self.monthly_table.resizeRowsToContents()

        table_height = (
            self.monthly_table.horizontalHeader().height()
            + sum(
                self.monthly_table.rowHeight(row)
                for row in range(self.monthly_table.rowCount())
            )
            + 2 * self.monthly_table.frameWidth()
        )

        self.monthly_table.setFixedHeight(table_height)

        self.monthly_table.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        self.expense_table.resizeRowsToContents()

        table_height = (
            self.expense_table.horizontalHeader().height()
            + sum(
                self.expense_table.rowHeight(row)
                for row in range(self.expense_table.rowCount())
            )
            + 2 * self.expense_table.frameWidth()
        )

        self.expense_table.setFixedHeight(table_height)

        self.expense_table.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

    def setup_ui(self, selected_year=None):
        theme = get_theme()
        if self.layout() is None:
            main_layout = QVBoxLayout(self)
        else:
            main_layout = self.layout()
        main_layout.setContentsMargins(40, 35, 40, 35)
        main_layout.setSpacing(18)

        today = date.today()

        summary = dashboard_service.get_dashboard_summary(
            today.year,
            today.month,
        )

        heading = QLabel("Finance Dashboard")
        heading.setObjectName("pageTitle")

        subtitle = QLabel(
            "Monitor your financial position, income, "
            "expenses and investments."
        )
        subtitle.setObjectName("muted")

        main_layout.addWidget(heading)
        main_layout.addWidget(subtitle)

        action_layout = QHBoxLayout()

        self.add_transaction_button = QPushButton("+ Add Transaction")
        self.add_transaction_button.setObjectName("primaryButton")
        self.add_transaction_button.setMinimumHeight(42)
        self.add_transaction_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_transaction_button.clicked.connect(
            self.open_transaction_dialog
        )

        action_layout.addWidget(self.add_transaction_button)

        self.manage_accounts_button = QPushButton("Manage Accounts")
        self.manage_accounts_button.setObjectName("secondaryButton")
        self.manage_accounts_button.setMinimumHeight(42)
        self.manage_accounts_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.manage_accounts_button.clicked.connect(
            self.open_account_management
        )

        action_layout.addWidget(self.manage_accounts_button)

        action_layout.addStretch()

        main_layout.addLayout(action_layout)

        cards_layout = QGridLayout()
        cards_layout.setSpacing(16)

        cards_layout.addWidget(
            self.create_summary_card(
                "Financial Position",
                f"₹{summary['financial_position']:,.2f}",
                theme.good,
            ),
            0, 0,
        )

        cards_layout.addWidget(
            self.create_summary_card(
                "Available Balance",
                f"₹{summary['available_balance']:,.2f}",
                theme.info,
            ),
            0, 1,
        )

        cards_layout.addWidget(
            self.create_summary_card(
                "Investment Value",
                f"₹{summary['investment_value']:,.2f}",
                theme.accent,
            ),
            0, 2,
        )

        investment_pl = summary["monthly_summary"]["investment_profit_loss"]
        cards_layout.addWidget(
            self.create_summary_card(
                "Investment Profit / Loss",
                f"₹{investment_pl:,.2f}",
                theme.warn if investment_pl >= 0 else theme.bad,
            ),
            0, 3,
        )

        main_layout.addLayout(cards_layout)

        monthly_heading = QLabel("Monthly Overview")
        monthly_heading.setObjectName("sectionHeading")

        main_layout.addWidget(monthly_heading)

        monthly_layout = QGridLayout()
        monthly_layout.setSpacing(16)

        monthly = summary["monthly_summary"]

        monthly_layout.addWidget(
            self.create_summary_card(
                "Monthly Income",
                f"₹{monthly['income']:,.2f}",
                theme.good,
            ),
            0, 0,
        )

        monthly_layout.addWidget(
            self.create_summary_card(
                "Monthly Expenses",
                f"₹{monthly['expense']:,.2f}",
                theme.bad,
            ),
            0, 1,
        )

        monthly_layout.addWidget(
            self.create_summary_card(
                "Monthly Savings",
                f"₹{monthly['savings']:,.2f}",
                theme.info if monthly["savings"] >= 0 else theme.bad,
            ),
            0, 2,
        )

        monthly_layout.addWidget(
            self.create_summary_card(
                "Transactions",
                str(monthly["transaction_count"]),
                theme.info,
            ),
            0, 3,
        )

        main_layout.addLayout(monthly_layout)

        transactions_heading = QLabel("Recent Transactions")
        transactions_heading.setObjectName("sectionHeading")

        main_layout.addWidget(transactions_heading)

        self.transactions_table = QTableWidget()
        self.transactions_table.setMinimumHeight(220)
        self.transactions_table.setStyleSheet(build_table_stylesheet(theme))

        self.transactions_table.setColumnCount(5)
        self.transactions_table.setHorizontalHeaderLabels([
            "Date",
            "Type",
            "Category",
            "Description",
            "Amount",
        ])

        main_layout.addWidget(self.transactions_table)

        self.delete_transaction_button = QPushButton("Delete Selected Transaction")
        self.delete_transaction_button.setObjectName("dangerButton")
        self.delete_transaction_button.setMinimumHeight(38)
        self.delete_transaction_button.setCursor(Qt.CursorShape.PointingHandCursor)

        self.delete_transaction_button.clicked.connect(
            self.delete_selected_transaction
        )

        action_buttons_layout = QHBoxLayout()

        action_buttons_layout.addWidget(
            self.delete_transaction_button
        )

        self.recycle_bin_button = QPushButton("♻ Recycle Bin")
        self.recycle_bin_button.setObjectName("secondaryButton")
        self.recycle_bin_button.setMinimumHeight(38)
        self.recycle_bin_button.setCursor(Qt.CursorShape.PointingHandCursor)

        self.recycle_bin_button.clicked.connect(
            self.open_recycle_bin
        )

        action_buttons_layout.addWidget(self.recycle_bin_button)

        main_layout.addLayout(action_buttons_layout)

        recent_transactions = summary["recent_transactions"]

        if recent_transactions:
            self.transactions_table.setRowCount(len(recent_transactions))
        else:
            self.transactions_table.setRowCount(1)
            self.transactions_table.setSpan(0, 0, 1, 5)

            empty_item = QTableWidgetItem("No transactions recorded yet.")
            empty_item.setTextAlignment(Qt.AlignCenter)
            empty_item.setForeground(QColor(theme.text_muted))
            empty_item.setFlags(empty_item.flags() & ~Qt.ItemIsEditable)

            self.transactions_table.setItem(0, 0, empty_item)

        for row, transaction in enumerate(recent_transactions):
            values = [
                transaction["transaction_date"],
                transaction["transaction_type"].title(),
                transaction["category"],
                transaction["description"] or "",
                f"₹{transaction['amount']:,.2f}",
            ]

            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)

                if column == 4:
                    item.setFont(QFont(theme.font_sans, 10, QFont.Weight.Bold))
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

                    if transaction["transaction_type"] == "income":
                        item.setForeground(QColor(theme.good))
                    else:
                        item.setForeground(QColor(theme.bad))
                self.transactions_table.setItem(row, column, item)

            self.transactions_table.item(row, 0).setData(
                Qt.ItemDataRole.UserRole,
                transaction["id"],
            )

        header = self.transactions_table.horizontalHeader()

        for column in (0, 1, 2, 4):
            header.setSectionResizeMode(
                column,
                QHeaderView.ResizeToContents,
            )

        header.setSectionResizeMode(3, QHeaderView.Stretch)

        self.transactions_table.setAlternatingRowColors(True)
        self.transactions_table.verticalHeader().setDefaultSectionSize(42)
        self.transactions_table.verticalHeader().setVisible(False)

        self.transactions_table.cellDoubleClicked.connect(
            self.edit_transaction
        )

        target_year = selected_year or str(today.year)
        self.yearly_heading = QLabel(f"Yearly Overview — {target_year}")
        self.yearly_heading.setObjectName("sectionHeading")

        self.year_selector = QComboBox()
        self.year_selector.addItems([
            str(year)
            for year in range(today.year - 5, today.year + 1)
        ])
        if self.year_selector.findText(target_year) >= 0:
            self.year_selector.setCurrentText(target_year)
        else:
            self.year_selector.setCurrentText(str(today.year))
        self.year_selector.setFixedWidth(120)

        yearly_header_layout = QHBoxLayout()
        yearly_header_layout.addWidget(self.yearly_heading)
        yearly_header_layout.addStretch()
        yearly_header_layout.addWidget(self.year_selector)

        main_layout.addLayout(yearly_header_layout)

        self.yearly_content = QWidget()
        self.yearly_content_layout = QVBoxLayout(self.yearly_content)
        self.yearly_content_layout.setContentsMargins(0, 0, 0, 0)
        self.yearly_content_layout.setSpacing(18)

        main_layout.addWidget(self.yearly_content)
        self.refresh_yearly_section(self.year_selector.currentText())

        self.year_selector.currentTextChanged.connect(
            self.refresh_yearly_section
        )

        main_layout.addStretch()

    def open_account_management(self):
        dialog = AccountManagementDialog(self)
        dialog.exec()
        self.refresh_dashboard()

    def open_recycle_bin(self):
        dialog = RecycleBinDialog(self)
        dialog.exec()
        self.refresh_dashboard()

    def edit_transaction(self, row, column):
        item = self.transactions_table.item(row, 0)

        if item is None:
            return

        transaction_id = item.data(Qt.ItemDataRole.UserRole)

        if transaction_id is None:
            return

        transactions = transaction_service.get_transactions()

        transaction = next(
            (
                transaction for transaction in transactions
                if transaction["id"] == transaction_id
            ),
            None,
        )

        if transaction is None:
            return

        dialog = TransactionDialog(self, transaction)

        if dialog.exec():
            self.refresh_dashboard()

    def delete_selected_transaction(self):
        row = self.transactions_table.currentRow()

        if row < 0:
            QMessageBox.warning(
                self,
                "No Transaction Selected",
                "Please select a transaction to delete.",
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
            "Confirm Deletion",
            "Are you sure you want to delete this transaction?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        success = transaction_service.delete_transaction(transaction_id)

        if success:
            QMessageBox.information(
                self,
                "Transaction Deleted",
                "The transaction was deleted successfully.",
            )
            self.refresh_dashboard()
        else:
            QMessageBox.warning(
                self,
                "Deletion Failed",
                "Could not delete the selected transaction.",
            )

    def refresh_dashboard(self, selected_year=None):
        layout = self.layout()
        self.clear_layout(layout)
        self.setup_ui(selected_year=selected_year)

