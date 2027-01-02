"""Attendance Reports page (AttendanceReportsScreen) inside the MY DESK router."""

from __future__ import annotations

import calendar
from datetime import date

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.modules.tuition.attendance_service import (
    get_attendance_dashboard,
    get_batch_attendance_rankings,
    get_batch_attendance_report,
)
from app.modules.tuition.batch_service import list_batches
from app.ui.components import PageHeader, StatCard
from app.ui.styles import build_table_stylesheet
from app.ui.theme import ThemeTokens, get_theme, get_theme_manager


class AttendanceReportsScreen(QWidget):
    """Fixed Warm Sand Attendance Reports page with month & batch filters."""

    back_requested = Signal()
    open_student_requested = Signal(int)

    def __init__(
        self,
        parent: QWidget | None = None,
        today_provider=None,
    ):
        super().__init__(parent)
        self._today_provider = today_provider or date.today

        self.setObjectName("pageCanvas")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self._batches: list[dict] = []
        self._build_ui()
        self.apply_theme(get_theme())
        get_theme_manager().theme_changed.connect(self.apply_theme)
        self.load_data()

    def _build_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(32, 24, 32, 24)
        main_layout.setSpacing(16)

        self.page_header = PageHeader(
            title="Attendance Reports",
            subtitle=(
                "Monitor monthly attendance rates, batch performance, "
                "and student standings."
            ),
            show_back=True,
            actions=[
                ("Refresh", self.refresh_reports, False),
            ],
            parent=self,
        )
        self.page_header.back_clicked.connect(self.back_requested.emit)
        main_layout.addWidget(self.page_header)

        # Summary card with month/batch filters + StatCards
        self.summary_card = QFrame(self)
        self.summary_card.setObjectName("surfaceCard")
        self.summary_card.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground, True
        )

        summary_layout = QVBoxLayout(self.summary_card)
        summary_layout.setContentsMargins(20, 16, 20, 16)
        summary_layout.setSpacing(12)

        filter_layout = QHBoxLayout()
        filter_layout.setContentsMargins(0, 0, 0, 0)
        filter_layout.setSpacing(12)

        self.month_label = QLabel("Month:", self.summary_card)
        self.month_filter = QComboBox(self.summary_card)
        self.month_filter.setMinimumWidth(175)
        self.month_filter.setMinimumHeight(36)
        self._populate_months()

        self.batch_label = QLabel("Batch:", self.summary_card)
        self.batch_filter = QComboBox(self.summary_card)
        self.batch_filter.setMinimumWidth(190)
        self.batch_filter.setMinimumHeight(36)

        self.view_label = QLabel("View:", self.summary_card)
        self.view_filter = QComboBox(self.summary_card)
        self.view_filter.setMinimumWidth(165)
        self.view_filter.setMinimumHeight(36)
        self.view_filter.addItem("Student Summary", "students")
        self.view_filter.addItem("Best Attendance", "best_attendance")
        self.view_filter.addItem("Most Absences", "most_absences")
        self.view_filter.addItem("Most Leaves", "most_leaves")

        self.summary_context_label = QLabel("", self.summary_card)
        self.summary_context_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

        filter_layout.addWidget(self.month_label)
        filter_layout.addWidget(self.month_filter)
        filter_layout.addSpacing(4)
        filter_layout.addWidget(self.batch_label)
        filter_layout.addWidget(self.batch_filter)
        filter_layout.addSpacing(4)
        filter_layout.addWidget(self.view_label)
        filter_layout.addWidget(self.view_filter)
        filter_layout.addStretch()
        filter_layout.addWidget(self.summary_context_label)
        summary_layout.addLayout(filter_layout)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)
        self.stat_cards: dict[str, StatCard] = {}
        stat_specs = (
            ("rate", "Attendance Rate", "accent"),
            ("present", "Present", "good"),
            ("absent", "Absent", "bad"),
            ("leave", "Leave", "warn"),
            ("unmarked", "Unmarked", "text_muted"),
        )
        for key, label, token in stat_specs:
            card = StatCard(
                label=label,
                value="—",
                color_token=token,
                parent=self.summary_card,
            )
            self.stat_cards[key] = card
            stats_row.addWidget(card, 1)

        summary_layout.addLayout(stats_row)
        main_layout.addWidget(self.summary_card)

        # Table card
        self.table_card = QFrame(self)
        self.table_card.setObjectName("surfaceCard")
        self.table_card.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground, True
        )

        table_layout = QVBoxLayout(self.table_card)
        table_layout.setContentsMargins(20, 18, 20, 18)
        table_layout.setSpacing(12)

        table_header_row = QHBoxLayout()
        self.table_heading = QLabel("Batch Performance", self.table_card)
        self.table_count_label = QLabel("0 items", self.table_card)
        self.table_count_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        table_header_row.addWidget(self.table_heading)
        table_header_row.addStretch()
        table_header_row.addWidget(self.table_count_label)
        table_layout.addLayout(table_header_row)

        self.report_table = QTableWidget(self.table_card)
        self.report_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.report_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.report_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self.report_table.setAlternatingRowColors(True)
        self.report_table.setDragEnabled(False)
        self.report_table.setDragDropMode(
            QTableWidget.DragDropMode.NoDragDrop
        )
        self.report_table.verticalHeader().setVisible(False)
        self.report_table.verticalHeader().setDefaultSectionSize(40)

        header = self.report_table.horizontalHeader()
        header.setSectionsMovable(False)
        header.setMinimumSectionSize(72)
        header.setStretchLastSection(False)

        self.report_table.cellDoubleClicked.connect(self._on_row_double_clicked)

        table_layout.addWidget(self.report_table, 1)

        self.hint_label = QLabel(
            "Double-click a batch row to inspect its students, "
            "or double-click a student to open their profile.",
            self.table_card,
        )
        table_layout.addWidget(self.hint_label)

        main_layout.addWidget(self.table_card, 1)

        self.month_filter.currentIndexChanged.connect(self.refresh_reports)
        self.batch_filter.currentIndexChanged.connect(self._on_batch_changed)
        self.view_filter.currentIndexChanged.connect(self.refresh_reports)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not event.spontaneous():
            self.load_data()

    def _populate_months(self, months_count: int = 24) -> None:
        today = self._today_provider()
        with QSignalBlocker(self.month_filter):
            self.month_filter.clear()
            for offset in range(months_count):
                month_num = today.month - offset
                year = today.year
                while month_num <= 0:
                    month_num += 12
                    year -= 1
                month_value = f"{year:04d}-{month_num:02d}"
                month_label = date(year, month_num, 1).strftime("%B %Y")
                self.month_filter.addItem(month_label, month_value)

    def _selected_month_range(self) -> tuple[str, str]:
        month_value = self.month_filter.currentData()
        if not month_value:
            today = self._today_provider()
            month_value = today.strftime("%Y-%m")
        year, month_num = map(int, month_value.split("-"))
        last_day = calendar.monthrange(year, month_num)[1]
        return f"{year:04d}-{month_num:02d}-01", f"{year:04d}-{month_num:02d}-{last_day:02d}"

    def _on_batch_changed(self) -> None:
        has_batch = self.batch_filter.currentData() is not None
        self.view_label.setVisible(has_batch)
        self.view_filter.setVisible(has_batch)
        self.refresh_reports()

    def load_data(self) -> None:
        """Reload batches (preserving selection) and refresh reports."""
        selected_batch = self.batch_filter.currentData()
        try:
            self._batches = list_batches(active_only=False)
        except Exception as error:
            QMessageBox.critical(
                self,
                "Loading Error",
                f"Could not load report batches:\n{error}",
            )
            self._batches = []

        with QSignalBlocker(self.batch_filter):
            self.batch_filter.clear()
            self.batch_filter.addItem("All Batches", None)
            for batch in self._batches:
                label = batch["name"]
                if not batch["is_active"]:
                    label = f"{label} (Inactive)"
                self.batch_filter.addItem(label, batch["id"])

            idx = self.batch_filter.findData(selected_batch)
            self.batch_filter.setCurrentIndex(idx if idx >= 0 else 0)

        has_batch = self.batch_filter.currentData() is not None
        self.view_label.setVisible(has_batch)
        self.view_filter.setVisible(has_batch)
        self.refresh_reports()

    @staticmethod
    def _format_pct(value: float | int) -> str:
        num = float(value)
        if num.is_integer():
            return f"{int(num)}%"
        return f"{num:.1f}%"

    @staticmethod
    def _pct_color(pct: float | int, theme: ThemeTokens) -> QColor:
        num = float(pct)
        if num >= 80:
            return QColor(theme.good)
        if num >= 50:
            return QColor(theme.warn)
        return QColor(theme.bad)

    def _configure_columns(
        self,
        headers: list[str],
        stretch_col: int,
    ) -> None:
        self.report_table.setColumnCount(len(headers))
        self.report_table.setHorizontalHeaderLabels(headers)
        header = self.report_table.horizontalHeader()
        for col in range(len(headers)):
            mode = (
                QHeaderView.ResizeMode.Stretch
                if col == stretch_col
                else QHeaderView.ResizeMode.ResizeToContents
            )
            header.setSectionResizeMode(col, mode)

    def _update_summary_cards(self, report: dict, context_text: str) -> None:
        counted = report.get("counted_days", 0)
        rate_text = (
            self._format_pct(report["attendance_percentage"])
            if counted > 0
            else "—"
        )
        self.stat_cards["rate"].set_value(rate_text)
        self.stat_cards["present"].set_value(str(report["present_days"]))
        self.stat_cards["absent"].set_value(str(report["absent_days"]))
        self.stat_cards["leave"].set_value(str(report["leave_days"]))
        self.stat_cards["unmarked"].set_value(str(report["unmarked_days"]))
        self.summary_context_label.setText(context_text)

    def refresh_reports(self) -> None:
        """Reload summary stat cards and table for selected month and batch."""
        start_date, end_date = self._selected_month_range()
        batch_id = self.batch_filter.currentData()

        try:
            if batch_id is None:
                self._load_all_batches_view(start_date, end_date)
            else:
                self._load_single_batch_view(batch_id, start_date, end_date)
        except Exception as error:
            QMessageBox.critical(
                self,
                "Report Error",
                f"Could not load attendance reports:\n{error}",
            )

    def _load_all_batches_view(self, start_date: str, end_date: str) -> None:
        theme = get_theme()
        report = get_attendance_dashboard(start_date, end_date)

        batch_count = report["total_batches"]
        student_count = report["total_students"]
        batch_word = "batch" if batch_count == 1 else "batches"
        student_word = "student" if student_count == 1 else "students"
        context = (
            f"{batch_count} {batch_word}  •  {student_count} {student_word}  "
            f"•  {report['scheduled_days']} scheduled"
        )
        if report["cancelled_days"] > 0:
            context += f"  •  {report['cancelled_days']} cancelled"
        self._update_summary_cards(report, context)

        self.table_heading.setText("Batch Performance")
        batches = report["batches"]
        self.table_count_label.setText(
            f"{len(batches)} {'batch' if len(batches) == 1 else 'batches'}"
        )

        self._configure_columns(
            [
                "Batch",
                "Students",
                "Scheduled",
                "Present",
                "Absent",
                "Leave",
                "Unmarked",
                "Attendance %",
            ],
            stretch_col=0,
        )
        self.report_table.setRowCount(len(batches))

        for row, batch in enumerate(batches):
            pct = batch["attendance_percentage"]
            pct_text = (
                self._format_pct(pct) if batch["counted_days"] > 0 else "—"
            )
            values = [
                batch["batch_name"],
                str(batch["total_students"]),
                str(batch["scheduled_days"]),
                str(batch["present_days"]),
                str(batch["absent_days"]),
                str(batch["leave_days"]),
                str(batch["unmarked_days"]),
                pct_text,
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                if col == 0:
                    matching = next(
                        (
                            b["id"]
                            for b in self._batches
                            if b["name"] == batch["batch_name"]
                        ),
                        None,
                    )
                    item.setData(Qt.ItemDataRole.UserRole, ("batch", matching))
                else:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight
                        | Qt.AlignmentFlag.AlignVCenter
                    )
                if col == 7 and batch["counted_days"] > 0:
                    item.setForeground(self._pct_color(pct, theme))
                self.report_table.setItem(row, col, item)

    def _load_single_batch_view(
        self,
        batch_id: int,
        start_date: str,
        end_date: str,
    ) -> None:
        theme = get_theme()
        report = get_batch_attendance_report(batch_id, start_date, end_date)
        student_count = report["total_students"]
        student_word = "student" if student_count == 1 else "students"
        context = (
            f"{report['batch_name']}  •  {student_count} {student_word}  "
            f"•  {report['scheduled_days']} scheduled"
        )
        if report["cancelled_days"] > 0:
            context += f"  •  {report['cancelled_days']} cancelled"
        self._update_summary_cards(report, context)

        view_mode = self.view_filter.currentData() or "students"
        if view_mode == "students":
            self.table_heading.setText(
                f"Student Attendance — {report['batch_name']}"
            )
            students = report["students"]
            self.table_count_label.setText(
                f"{len(students)} {'student' if len(students) == 1 else 'students'}"
            )
            self._configure_columns(
                [
                    "Student",
                    "Scheduled",
                    "Present",
                    "Absent",
                    "Leave",
                    "Unmarked",
                    "Attendance %",
                ],
                stretch_col=0,
            )
            self.report_table.setRowCount(len(students))

            for row, student in enumerate(students):
                pct = student["attendance_percentage"]
                pct_text = (
                    self._format_pct(pct)
                    if student["counted_days"] > 0
                    else "—"
                )
                values = [
                    student["student_name"],
                    str(student["scheduled_days"]),
                    str(student["present_days"]),
                    str(student["absent_days"]),
                    str(student["leave_days"]),
                    str(student["unmarked_days"]),
                    pct_text,
                ]
                for col, value in enumerate(values):
                    item = QTableWidgetItem(value)
                    if col == 0:
                        item.setData(
                            Qt.ItemDataRole.UserRole,
                            ("student", student["student_id"]),
                        )
                    else:
                        item.setTextAlignment(
                            Qt.AlignmentFlag.AlignRight
                            | Qt.AlignmentFlag.AlignVCenter
                        )
                    if col == 6 and student["counted_days"] > 0:
                        item.setForeground(self._pct_color(pct, theme))
                    self.report_table.setItem(row, col, item)
            return

        rankings = get_batch_attendance_rankings(
            batch_id, start_date, end_date
        )
        ranking_map = {
            "best_attendance": (
                f"Best Attendance — {report['batch_name']}",
                rankings["best_attendance"],
            ),
            "most_absences": (
                f"Most Absences — {report['batch_name']}",
                rankings["most_absences"],
            ),
            "most_leaves": (
                f"Most Leaves — {report['batch_name']}",
                rankings["most_leaves"],
            ),
        }
        heading_text, students = ranking_map[view_mode]
        self.table_heading.setText(heading_text)
        self.table_count_label.setText(
            f"{len(students)} {'student' if len(students) == 1 else 'students'}"
        )
        self._configure_columns(
            ["Rank", "Student", "Attendance %", "Absences", "Leaves"],
            stretch_col=1,
        )
        self.report_table.setRowCount(len(students))

        for row, student in enumerate(students):
            pct = student["attendance_percentage"]
            pct_text = (
                self._format_pct(pct) if student["counted_days"] > 0 else "—"
            )
            values = [
                str(row + 1),
                student["student_name"],
                pct_text,
                str(student["absent_days"]),
                str(student["leave_days"]),
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                if col == 1:
                    item.setData(
                        Qt.ItemDataRole.UserRole,
                        ("student", student["student_id"]),
                    )
                else:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight
                        | Qt.AlignmentFlag.AlignVCenter
                    )
                if col == 2 and student["counted_days"] > 0:
                    item.setForeground(self._pct_color(pct, theme))
                self.report_table.setItem(row, col, item)

    def _on_row_double_clicked(self, row: int, _column: int) -> None:
        batch_mode = self.batch_filter.currentData() is None
        col = 0 if (batch_mode or (self.view_filter.currentData() == "students")) else 1
        item = self.report_table.item(row, col)
        if item is None:
            return
        payload = item.data(Qt.ItemDataRole.UserRole)
        if not payload:
            return
        kind, target_id = payload
        if target_id is None:
            return
        if kind == "batch":
            idx = self.batch_filter.findData(target_id)
            if idx >= 0:
                self.batch_filter.setCurrentIndex(idx)
        elif kind == "student":
            self.open_student_requested.emit(int(target_id))

    def apply_theme(self, theme: ThemeTokens) -> None:
        """Apply Warm Sand theme tokens across cards, headings, and table."""
        card_qss = f"""
            QFrame#surfaceCard {{
                background-color: {theme.surface};
                border: 1px solid {theme.border};
                border-radius: {theme.radius_card}px;
            }}
        """
        self.summary_card.setStyleSheet(card_qss)
        self.table_card.setStyleSheet(card_qss)

        self.table_heading.setStyleSheet(
            f"font-family: '{theme.font_serif}'; font-size: 18px; "
            f"font-weight: bold; color: {theme.text_primary}; border: none;"
        )
        field_qss = (
            f"color: {theme.text_secondary}; font-size: 13px; "
            "font-weight: 600; border: none;"
        )
        self.month_label.setStyleSheet(field_qss)
        self.batch_label.setStyleSheet(field_qss)
        self.view_label.setStyleSheet(field_qss)

        muted_qss = (
            f"color: {theme.text_muted}; font-size: 12px; border: none;"
        )
        self.summary_context_label.setStyleSheet(muted_qss)
        self.table_count_label.setStyleSheet(muted_qss)
        self.hint_label.setStyleSheet(muted_qss)
        self.report_table.setStyleSheet(build_table_stylesheet(theme))
        self.refresh_reports()
