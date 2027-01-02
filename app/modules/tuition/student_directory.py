"""Students list page (StudentDirectory) inside the MY DESK page router."""

from __future__ import annotations

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.modules.tuition.batch_service import (
    get_student_current_batch,
    list_batches,
)
from app.modules.tuition.student_service import list_students
from app.ui.components import PageHeader
from app.ui.formatting import format_inr
from app.ui.styles import build_table_stylesheet
from app.ui.theme import ThemeTokens, get_theme, get_theme_manager

_UNASSIGNED_BATCH = "__unassigned__"


class StudentDirectory(QWidget):
    """Fixed Warm Sand Students list page with search and batch/status filters."""

    back_requested = Signal()
    add_student_requested = Signal()
    open_student_requested = Signal(int)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)

        self.setObjectName("pageCanvas")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self.students: list[dict] = []
        self._batches: list[dict] = []

        self._build_ui()
        self.apply_theme(get_theme())
        get_theme_manager().theme_changed.connect(self.apply_theme)
        self.refresh()

    def _build_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(32, 24, 32, 24)
        main_layout.setSpacing(16)

        self.page_header = PageHeader(
            title="Students",
            subtitle=(
                "Search students, filter by batch or status, "
                "and open individual profiles."
            ),
            show_back=True,
            actions=[
                ("+ Add student", self.add_student_requested.emit, True),
            ],
            parent=self,
        )
        self.page_header.back_clicked.connect(self.back_requested.emit)
        main_layout.addWidget(self.page_header)

        # Filter + table container card
        self.table_card = QFrame(self)
        self.table_card.setObjectName("surfaceCard")
        self.table_card.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground, True
        )

        card_layout = QVBoxLayout(self.table_card)
        card_layout.setContentsMargins(20, 18, 20, 18)
        card_layout.setSpacing(14)

        filter_layout = QHBoxLayout()
        filter_layout.setContentsMargins(0, 0, 0, 0)
        filter_layout.setSpacing(12)

        self.search_input = QLineEdit(self.table_card)
        self.search_input.setPlaceholderText("Search students by name...")
        self.search_input.setMinimumHeight(38)
        self.search_input.textChanged.connect(self.filter_students)

        self.batch_filter = QComboBox(self.table_card)
        self.batch_filter.setMinimumWidth(170)
        self.batch_filter.setMinimumHeight(38)
        self.batch_filter.addItem("All Batches", None)
        self.batch_filter.currentIndexChanged.connect(self.filter_students)

        self.status_filter = QComboBox(self.table_card)
        self.status_filter.setMinimumWidth(160)
        self.status_filter.setMinimumHeight(38)
        self.status_filter.addItems([
            "All Students",
            "Active Students",
            "Inactive Students",
        ])
        self.status_filter.currentIndexChanged.connect(self.filter_students)

        self.count_label = QLabel("0 of 0 students", self.table_card)
        self.count_label.setObjectName("muted")
        self.count_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

        filter_layout.addWidget(self.search_input, 3)
        filter_layout.addWidget(self.batch_filter, 1)
        filter_layout.addWidget(self.status_filter, 1)
        filter_layout.addWidget(self.count_label)
        card_layout.addLayout(filter_layout)

        # Student table (fixed, no drag, no interactive resize handles)
        self.table = QTableWidget(self.table_card)
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "Name",
            "Class",
            "Batch",
            "Subjects",
            "Phone",
            "Monthly Fee",
            "Status",
        ])

        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self.table.setAlternatingRowColors(True)
        self.table.setDragEnabled(False)
        self.table.setDragDropMode(QTableWidget.DragDropMode.NoDragDrop)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(40)

        header = self.table.horizontalHeader()
        header.setSectionsMovable(False)
        header.setMinimumSectionSize(72)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        header.setStretchLastSection(False)

        self.table.cellDoubleClicked.connect(self.open_student_profile)

        card_layout.addWidget(self.table, 1)

        self.hint_label = QLabel(
            "Double-click a student row to open their profile.",
            self.table_card,
        )
        self.hint_label.setObjectName("muted")
        card_layout.addWidget(self.hint_label)

        main_layout.addWidget(self.table_card, 1)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not event.spontaneous():
            self.refresh()

    def apply_theme(self, theme: ThemeTokens) -> None:
        """Apply Warm Sand theme tokens to the card, labels, and table."""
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
        self.table.setStyleSheet(build_table_stylesheet(theme))
        self.filter_students()

    def _reload_batch_filter(self) -> None:
        selected_batch = self.batch_filter.currentData()
        self._batches = list_batches(active_only=False)

        with QSignalBlocker(self.batch_filter):
            self.batch_filter.clear()
            self.batch_filter.addItem("All Batches", None)
            self.batch_filter.addItem("Unassigned", _UNASSIGNED_BATCH)
            for batch in self._batches:
                label = batch["name"]
                if not batch["is_active"]:
                    label = f"{label} (Inactive)"
                self.batch_filter.addItem(label, batch["id"])

            idx = self.batch_filter.findData(selected_batch)
            self.batch_filter.setCurrentIndex(idx if idx >= 0 else 0)

    def refresh(self) -> None:
        """Reload students and batch assignments from the services."""
        self._reload_batch_filter()

        raw_students = list_students()
        enriched = []
        for student in raw_students:
            item = dict(student)
            current_batch = get_student_current_batch(student["id"])
            item["batch_id"] = (
                current_batch["batch_id"] if current_batch else None
            )
            item["batch_name"] = (
                current_batch["batch_name"] if current_batch else "—"
            )
            enriched.append(item)

        self.students = enriched
        self.filter_students()

    def filter_students(self) -> None:
        """Display students matching search, batch, and status filters."""
        theme = get_theme()
        search_text = self.search_input.text().strip().casefold()
        selected_batch = self.batch_filter.currentData()
        selected_status = self.status_filter.currentIndex()

        filtered = []
        for student in self.students:
            if search_text and search_text not in student["name"].casefold():
                continue

            student_batch_id = student.get("batch_id")
            if selected_batch == _UNASSIGNED_BATCH:
                if student_batch_id is not None:
                    continue
            elif selected_batch is not None:
                if student_batch_id != selected_batch:
                    continue

            is_active = bool(student["is_active"])
            if selected_status == 1 and not is_active:
                continue
            if selected_status == 2 and is_active:
                continue

            filtered.append(student)

        total_count = len(self.students)
        shown_count = len(filtered)
        student_word = "student" if total_count == 1 else "students"
        self.count_label.setText(
            f"{shown_count} of {total_count} {student_word}"
        )

        self.table.setRowCount(shown_count)

        for row, student in enumerate(filtered):
            is_active = bool(student["is_active"])
            values = [
                student["name"],
                student["class_name"] or "—",
                student.get("batch_name") or "—",
                student["subjects"] or "—",
                student["phone"] or "—",
                format_inr(student["monthly_fee"]),
                "Active" if is_active else "Inactive",
            ]

            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))

                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, student["id"])

                if column == 5:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight
                        | Qt.AlignmentFlag.AlignVCenter
                    )
                elif column == 6:
                    item.setForeground(
                        QColor(theme.good if is_active else theme.bad)
                    )

                self.table.setItem(row, column, item)

    def open_student_profile(self, row: int, column: int) -> None:
        item = self.table.item(row, 0)
        if item is None:
            return

        student_id = item.data(Qt.ItemDataRole.UserRole)
        if student_id is None:
            return

        self.open_student_requested.emit(int(student_id))
