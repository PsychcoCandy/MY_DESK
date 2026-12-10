from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QLineEdit,
    QComboBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QFrame,
    QPushButton,
    QMessageBox,
)

from PySide6.QtCore import Qt

from app.modules.tuition.payment_service import (
    get_payment_dashboard_data,
)

from app.modules.tuition.student_profile import StudentProfile


class PaymentDashboard(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Payment Dashboard")
        self.setMinimumSize(1100, 700)
        self.resize(1250, 780)

        self.setStyleSheet("""
            QDialog {
                background-color: #0F172A;
                color: #F1F5F9;
            }

            QLabel {
                color: #F1F5F9;
            }
        """)

        self.summaries = []

        self.setup_ui()
        self.load_dashboard()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(25, 25, 25, 25)
        main_layout.setSpacing(18)

        # Dashboard heading
        heading = QLabel("Payment Dashboard")
        heading.setStyleSheet("""
            font-size: 26px;
            font-weight: bold;
            color: #F1F5F9;
        """)

        subtitle = QLabel(
            "Monitor student fees, collections, and outstanding balances."
        )
        subtitle.setStyleSheet("""
            font-size: 13px;
            color: #94A3B8;
        """)

        main_layout.addWidget(heading)
        main_layout.addWidget(subtitle)

        # Summary cards
        self.summary_layout = QGridLayout()
        self.summary_layout.setSpacing(12)

        main_layout.addLayout(self.summary_layout)

        # Search and status filters
        filter_layout = QHBoxLayout()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search student by name...")
        self.search_input.textChanged.connect(
            self.apply_filters
        )

        self.status_filter = QComboBox()
        self.status_filter.addItems([
            "All",
            "Paid",
            "Partial",
            "Unpaid",
            "Advance",
            "No dues",
        ])
        self.status_filter.currentTextChanged.connect(
            self.apply_filters
        )

        self.search_input.setStyleSheet("""
            QLineEdit {
                background-color: #1E293B;
                color: #F1F5F9;
                border: 1px solid #475569;
                border-radius: 7px;
                padding: 10px;
            }
            QLineEdit:focus {
                border: 1px solid #60A5FA;
            }
        """)

        self.status_filter.setStyleSheet("""
            QComboBox {
                background-color: #1E293B;
                color: #F1F5F9;
                border: 1px solid #475569;
                border-radius: 7px;
                padding: 9px;
            }
            QComboBox QAbstractItemView {
                background-color: #1E293B;
                color: #F1F5F9;
                selection-background-color: #356CCB;
                selection-color: white;
            }
        """)

        filter_layout.addWidget(self.search_input, 3)
        filter_layout.addWidget(self.status_filter, 1)

        main_layout.addLayout(filter_layout)

        # Student payment table
        self.payment_table = QTableWidget()

        self.payment_table.setColumnCount(9)
        self.payment_table.setHorizontalHeaderLabels([
            "Student",
            "Monthly Fee",
            "Total Fees",
            "Waived",
            "Received",
            "Outstanding",
            "Advance",
            "Payment Status",
            "Student Status",
        ])

        self.payment_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )

        self.payment_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )

        self.payment_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )

        self.payment_table.setAlternatingRowColors(True)
        self.payment_table.verticalHeader().setVisible(False)

        header = self.payment_table.horizontalHeader()
        header.setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        header.setStretchLastSection(True)

        self.payment_table.setStyleSheet("""
            QTableWidget {
                background-color: #1E293B;
                alternate-background-color: #263449;
                color: #F1F5F9;
                gridline-color: #334155;
                border: none;
                border-radius: 8px;
            }

            QHeaderView::section {
                background-color: #334155;
                color: #F1F5F9;
                padding: 10px;
                border: none;
                font-weight: bold;
            }

            QTableWidget::item {
                padding: 7px;
            }

            QTableWidget::item:selected {
                background-color: #356CCB;
            }
        """)

        main_layout.addWidget(self.payment_table)

        self.payment_table.cellDoubleClicked.connect(
            self.open_student_profile
        )

    def create_summary_card(self, title, value, color):
        card = QFrame()
        card.setStyleSheet("""
            QFrame {
                background-color: #1E293B;
                border-radius: 12px;
            }
        """)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 15, 18, 15)
        layout.setSpacing(8)

        title_label = QLabel(title)
        title_label.setStyleSheet("""
            font-size: 12px;
            color: #94A3B8;
        """)

        value_label = QLabel(value)
        value_label.setStyleSheet(f"""
            font-size: 23px;
            font-weight: bold;
            color: {color};
        """)

        layout.addWidget(title_label)
        layout.addWidget(value_label)

        return card

    def open_student_profile(self, row, column):
        student_id = self.payment_table.item(row, 0).data(
            Qt.ItemDataRole.UserRole
        )

        if student_id is None:
            return

        dialog = StudentProfile(student_id, self)
        dialog.exec()

        self.load_dashboard()

    def load_dashboard(self):
        self.summaries = get_payment_dashboard_data()

        self.update_summary_cards()
        self.apply_filters()

    def update_summary_cards(self):
        # Remove existing cards
        while self.summary_layout.count():
            item = self.summary_layout.takeAt(0)
            widget = item.widget()

            if widget:
                widget.deleteLater()

        total_fees = sum(
            item["net_dues"] for item in self.summaries
        )

        total_received = sum(
            item["total_received"] for item in self.summaries
        )

        total_outstanding = sum(
            item["outstanding"] for item in self.summaries
        )

        total_advance = sum(
            item["advance_balance"] for item in self.summaries
        )

        cards = [
            ("Net Fees", total_fees, "#60A5FA"),
            ("Collected", total_received, "#4ADE80"),
            ("Outstanding", total_outstanding, "#F87171"),
            ("Advance", total_advance, "#FBBF24"),
        ]

        for column, (title, amount, color) in enumerate(cards):
            card = self.create_summary_card(
                title,
                f"₹{amount:,.0f}",
                color,
            )
            self.summary_layout.addWidget(card, 0, column)

    def apply_filters(self):
        search_text = self.search_input.text().strip().lower()
        selected_status = self.status_filter.currentText()

        filtered_summaries = []

        for student in self.summaries:
            name = student["name"].lower()
            status = student["status"]

            if search_text and search_text not in name:
                continue

            if selected_status != "All" and status != selected_status:
                continue

            filtered_summaries.append(student)

        self.payment_table.setRowCount(
            len(filtered_summaries)
        )

        for row, student in enumerate(filtered_summaries):
            values = [
                student["name"],
                f'₹{student["monthly_fee"]:,.0f}',
                f'₹{student["total_dues"]:,.0f}',
                f'₹{student["total_waived"]:,.0f}',
                f'₹{student["total_received"]:,.0f}',
                f'₹{student["outstanding"]:,.0f}',
                f'₹{student["advance_balance"]:,.0f}',
                student["status"],
                "Active" if student.get("is_active", 1) else "Inactive",
            ]

            for column, value in enumerate(values):
                cell = QTableWidgetItem(str(value))

                if column == 0:
                    cell.setData(
                        Qt.ItemDataRole.UserRole,
                        student["student_id"],
                    )

                if 1 <= column <= 6:
                    cell.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight
                        | Qt.AlignmentFlag.AlignVCenter
                    )

                self.payment_table.setItem(
                    row, column, cell
                )
