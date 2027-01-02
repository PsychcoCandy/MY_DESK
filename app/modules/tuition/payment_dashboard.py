"""Fees page (PaymentDashboard) for MY DESK."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.modules.tuition.payment_service import get_payment_dashboard_data
from app.modules.tuition.record_payment_dialog import RecordPaymentDialog
from app.modules.tuition.student_profile import StudentProfile
from app.ui.components import PageHeader
from app.ui.formatting import format_inr
from app.ui.styles import build_table_stylesheet
from app.ui.theme import ThemeTokens, get_theme, get_theme_manager


class PaymentDashboard(QWidget):
    """Fixed Warm Sand Fees page inside the MY DESK page router."""

    back_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)

        self.setObjectName("pageCanvas")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self.summaries: list[dict] = []
        self._summary_cards: list[tuple[QFrame, QLabel, QLabel, str]] = []

        self.setup_ui()
        self.apply_theme(get_theme())
        get_theme_manager().theme_changed.connect(self.apply_theme)
        self.load_dashboard()

    def setup_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(32, 24, 32, 24)
        main_layout.setSpacing(16)

        self.page_header = PageHeader(
            title="Fees",
            subtitle=(
                "Monitor student fees, collections, and outstanding balances."
            ),
            show_back=True,
            actions=[
                ("+ Record payment", self.open_record_payment_dialog, True),
            ],
            parent=self,
        )
        self.page_header.back_clicked.connect(self.back_requested.emit)
        main_layout.addWidget(self.page_header)

        # Summary KPI cards
        self.summary_layout = QGridLayout()
        self.summary_layout.setContentsMargins(0, 0, 0, 0)
        self.summary_layout.setSpacing(14)

        card_specs = [
            ("Net Fees", "info"),
            ("Collected", "good"),
            ("Outstanding", "bad"),
            ("Advance", "warn"),
        ]
        for column, (title, color_token) in enumerate(card_specs):
            card, title_label, value_label = self._create_summary_card(
                title,
                format_inr(0),
            )
            self._summary_cards.append(
                (card, title_label, value_label, color_token)
            )
            self.summary_layout.addWidget(card, 0, column)
            self.summary_layout.setColumnStretch(column, 1)

        main_layout.addLayout(self.summary_layout)

        # Filter + table container card
        self.table_card = QFrame(self)
        self.table_card.setObjectName("surfaceCard")
        self.table_card.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground, True
        )

        card_layout = QVBoxLayout(self.table_card)
        card_layout.setContentsMargins(20, 18, 20, 18)
        card_layout.setSpacing(14)

        # Search and status filters
        filter_layout = QHBoxLayout()
        filter_layout.setContentsMargins(0, 0, 0, 0)
        filter_layout.setSpacing(12)

        self.search_input = QLineEdit(self.table_card)
        self.search_input.setPlaceholderText("Search student by name...")
        self.search_input.setMinimumHeight(38)
        self.search_input.textChanged.connect(self.apply_filters)

        self.status_filter = QComboBox(self.table_card)
        self.status_filter.addItems([
            "All",
            "Paid",
            "Partial",
            "Unpaid",
            "Advance",
            "No dues",
        ])
        self.status_filter.setMinimumWidth(160)
        self.status_filter.setMinimumHeight(38)
        self.status_filter.currentTextChanged.connect(self.apply_filters)

        self.count_label = QLabel("0 of 0 students", self.table_card)
        self.count_label.setObjectName("muted")
        self.count_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

        filter_layout.addWidget(self.search_input, 3)
        filter_layout.addWidget(self.status_filter, 1)
        filter_layout.addWidget(self.count_label)

        card_layout.addLayout(filter_layout)

        # Student payment table
        self.payment_table = QTableWidget(self.table_card)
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
        self.payment_table.setDragEnabled(False)
        self.payment_table.setDragDropMode(
            QTableWidget.DragDropMode.NoDragDrop
        )
        self.payment_table.verticalHeader().setVisible(False)
        self.payment_table.verticalHeader().setDefaultSectionSize(40)

        header = self.payment_table.horizontalHeader()
        header.setSectionsMovable(False)
        header.setMinimumSectionSize(72)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in range(1, 9):
            header.setSectionResizeMode(
                col,
                QHeaderView.ResizeMode.ResizeToContents,
            )
        header.setStretchLastSection(False)

        self.payment_table.cellDoubleClicked.connect(
            self.open_student_profile
        )

        card_layout.addWidget(self.payment_table, 1)

        self.hint_label = QLabel(
            "Double-click a student row to view profile, fee breakdown, "
            "and payment history.",
            self.table_card,
        )
        self.hint_label.setObjectName("muted")
        card_layout.addWidget(self.hint_label)

        main_layout.addWidget(self.table_card, 1)

    def _create_summary_card(
        self,
        title: str,
        value: str,
    ) -> tuple[QFrame, QLabel, QLabel]:
        card = QFrame(self)
        card.setObjectName("surfaceCard")
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(6)

        title_label = QLabel(title, card)
        value_label = QLabel(value, card)

        layout.addWidget(title_label)
        layout.addWidget(value_label)
        return card, title_label, value_label

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not event.spontaneous():
            self.refresh()

    def apply_theme(self, theme: ThemeTokens) -> None:
        """Apply Warm Sand theme tokens across cards, table, and labels."""
        kpi_card_qss = f"""
            QFrame#surfaceCard {{
                background-color: {theme.surface};
                border: 1px solid {theme.border};
                border-radius: {theme.radius_inner}px;
            }}
        """
        for card, title_label, value_label, color_token in self._summary_cards:
            value_color = theme.get(color_token, theme.text_primary)
            card.setStyleSheet(kpi_card_qss)
            title_label.setStyleSheet(
                f"color: {theme.text_muted}; font-size: 12px; "
                "font-weight: 600; border: none;"
            )
            value_label.setStyleSheet(
                f"color: {value_color}; font-size: 22px; "
                "font-weight: bold; border: none;"
            )

        self.table_card.setStyleSheet(f"""
            QFrame#surfaceCard {{
                background-color: {theme.surface};
                border: 1px solid {theme.border};
                border-radius: {theme.radius_card}px;
            }}
        """)
        muted_qss = (
            f"color: {theme.text_muted}; font-size: 12px; border: none;"
        )
        self.count_label.setStyleSheet(muted_qss)
        self.hint_label.setStyleSheet(muted_qss)
        self.payment_table.setStyleSheet(build_table_stylesheet(theme))
        self.apply_filters()

    def open_student_profile(self, row: int, column: int) -> None:
        item = self.payment_table.item(row, 0)
        if item is None:
            return

        student_id = item.data(Qt.ItemDataRole.UserRole)
        if student_id is None:
            return

        dialog = StudentProfile(student_id, self)
        dialog.exec()
        self.load_dashboard()

    def open_record_payment_dialog(self) -> None:
        """Open a small popup dialog to record a payment for a student."""
        if not self.summaries:
            QMessageBox.information(
                self,
                "No Students",
                "Register a student first before recording a payment.",
            )
            return

        selected_student_id = None
        current_row = self.payment_table.currentRow()
        if current_row >= 0:
            item = self.payment_table.item(current_row, 0)
            if item is not None:
                selected_student_id = item.data(Qt.ItemDataRole.UserRole)

        dialog = RecordPaymentDialog(
            self.summaries,
            selected_student_id=selected_student_id,
            parent=self,
        )
        if dialog.exec():
            self.load_dashboard()

    def refresh(self) -> None:
        """Reload all fee numbers and table rows from the payment service."""
        self.load_dashboard()

    def load_dashboard(self) -> None:
        self.summaries = get_payment_dashboard_data()
        self.update_summary_cards()
        self.apply_filters()

    def update_summary_cards(self) -> None:
        total_fees = sum(item["net_dues"] for item in self.summaries)
        total_received = sum(
            item["total_received"] for item in self.summaries
        )
        total_outstanding = sum(
            item["outstanding"] for item in self.summaries
        )
        total_advance = sum(
            item["advance_balance"] for item in self.summaries
        )

        amounts = (
            total_fees,
            total_received,
            total_outstanding,
            total_advance,
        )
        for (_card, _title, value_label, _token), amount in zip(
            self._summary_cards, amounts
        ):
            value_label.setText(format_inr(amount))

    @staticmethod
    def _payment_status_color(status: str, theme: ThemeTokens) -> QColor:
        color_by_status = {
            "Paid": theme.good,
            "Partial": theme.warn,
            "Unpaid": theme.bad,
            "Advance": theme.info,
            "No dues": theme.text_muted,
        }
        return QColor(color_by_status.get(status, theme.text_primary))

    def apply_filters(self) -> None:
        theme = get_theme()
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

        total_count = len(self.summaries)
        shown_count = len(filtered_summaries)
        student_word = "student" if total_count == 1 else "students"
        self.count_label.setText(
            f"{shown_count} of {total_count} {student_word}"
        )

        self.payment_table.setRowCount(shown_count)

        for row, student in enumerate(filtered_summaries):
            is_active = bool(student.get("is_active", 1))
            values = [
                student["name"],
                format_inr(student["monthly_fee"]),
                format_inr(student["total_dues"]),
                format_inr(student["total_waived"]),
                format_inr(student["total_received"]),
                format_inr(student["outstanding"]),
                format_inr(student["advance_balance"]),
                student["status"],
                "Active" if is_active else "Inactive",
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
                elif column == 7:
                    cell.setForeground(
                        self._payment_status_color(student["status"], theme)
                    )
                elif column == 8:
                    cell.setForeground(
                        QColor(theme.good if is_active else theme.bad)
                    )

                self.payment_table.setItem(row, column, cell)
