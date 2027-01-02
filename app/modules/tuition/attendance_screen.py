"""Attendance page (AttendanceScreen) inside the MY DESK page router."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.modules.tuition.attendance_service import (
    get_batch_attendance_roster,
    mark_attendance,
)
from app.modules.tuition.batch_service import list_batches
from app.modules.tuition.calendar_service import list_class_cancellations
from app.ui.components import PageHeader, StatCard
from app.ui.styles import build_calendar_stylesheet, build_table_stylesheet
from app.ui.theme import ThemeTokens, get_theme, get_theme_manager

_STATUS_CHOICES = (
    ("present", "Present", "good", "good_soft"),
    ("absent", "Absent", "bad", "bad_soft"),
    ("leave", "Leave", "warn", "warn_soft"),
)


class AttendanceScreen(QWidget):
    """Fixed Warm Sand page for marking daily student attendance by batch."""

    back_requested = Signal()
    open_reports_requested = Signal()
    attendance_saved = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)

        self.setObjectName("pageCanvas")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self._row_statuses: list[str | None] = []
        self._row_buttons: list[dict[str, QPushButton]] = []
        self._banner_tone: str = "muted"
        self._active_cancellation: dict | None = None
        self._batches: list[dict] = []

        self._build_ui()
        self.apply_theme(get_theme())
        get_theme_manager().theme_changed.connect(self.apply_theme)
        self.load_batches()
        self.load_roster()

    def _build_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(32, 24, 32, 24)
        main_layout.setSpacing(16)

        self.page_header = PageHeader(
            title="Attendance",
            subtitle="Record and manage daily student attendance by batch.",
            show_back=True,
            actions=[
                ("Attendance Reports", self.open_reports_requested.emit, False),
            ],
            parent=self,
        )
        self.page_header.back_clicked.connect(self.back_requested.emit)
        main_layout.addWidget(self.page_header)

        # Top Summary Card (Present / Absent / Leave / Not Marked)
        self.summary_card = QFrame(self)
        self.summary_card.setObjectName("surfaceCard")
        self.summary_card.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground, True
        )

        summary_card_layout = QVBoxLayout(self.summary_card)
        summary_card_layout.setContentsMargins(20, 14, 20, 14)
        summary_card_layout.setSpacing(10)

        summary_header = QHBoxLayout()
        self.summary_heading = QLabel("Session Summary", self.summary_card)
        self.summary_context_label = QLabel("", self.summary_card)
        summary_header.addWidget(self.summary_heading)
        summary_header.addStretch()
        summary_header.addWidget(self.summary_context_label)
        summary_card_layout.addLayout(summary_header)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)
        self.summary_cards: dict[str, StatCard] = {}
        stat_specs = (
            ("present", "Present", "good"),
            ("absent", "Absent", "bad"),
            ("leave", "Leave", "warn"),
            ("unmarked", "Not Marked", "text_muted"),
        )
        for key, label, token in stat_specs:
            card = StatCard(
                label=label,
                value="0",
                color_token=token,
                parent=self.summary_card,
            )
            self.summary_cards[key] = card
            stats_row.addWidget(card, 1)

        summary_card_layout.addLayout(stats_row)
        main_layout.addWidget(self.summary_card)

        # Roster Card (batch/date filters, status notice, table, save footer)
        self.roster_card = QFrame(self)
        self.roster_card.setObjectName("surfaceCard")
        self.roster_card.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground, True
        )

        card_layout = QVBoxLayout(self.roster_card)
        card_layout.setContentsMargins(20, 18, 20, 18)
        card_layout.setSpacing(14)

        controls_layout = QHBoxLayout()
        controls_layout.setContentsMargins(0, 0, 0, 0)
        controls_layout.setSpacing(12)

        self.batch_label = QLabel("Batch:", self.roster_card)
        self.batch_combo = QComboBox(self.roster_card)
        self.batch_combo.setMinimumWidth(220)
        self.batch_combo.setMinimumHeight(38)

        self.date_label = QLabel("Date:", self.roster_card)
        self.date_edit = QDateEdit(self.roster_card)
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd-MM-yyyy")
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.setMinimumWidth(150)
        self.date_edit.setMinimumHeight(38)

        self.roster_count_label = QLabel("0 students", self.roster_card)
        self.roster_count_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

        controls_layout.addWidget(self.batch_label)
        controls_layout.addWidget(self.batch_combo)
        controls_layout.addSpacing(8)
        controls_layout.addWidget(self.date_label)
        controls_layout.addWidget(self.date_edit)
        controls_layout.addStretch()
        controls_layout.addWidget(self.roster_count_label)
        card_layout.addLayout(controls_layout)

        # Notice banner for holidays / teacher leave / future dates / empty roster
        self.status_banner = QFrame(self.roster_card)
        self.status_banner.setObjectName("statusBanner")
        self.status_banner.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground, True
        )
        banner_layout = QHBoxLayout(self.status_banner)
        banner_layout.setContentsMargins(14, 10, 14, 10)
        self.status_banner_label = QLabel("", self.status_banner)
        self.status_banner_label.setWordWrap(True)
        banner_layout.addWidget(self.status_banner_label)
        self.status_banner.setVisible(False)
        card_layout.addWidget(self.status_banner)

        # Student roster table (fixed, no drag, no resizable columns)
        self.attendance_table = QTableWidget(self.roster_card)
        self.attendance_table.setColumnCount(4)
        self.attendance_table.setHorizontalHeaderLabels([
            "Student Name",
            "Class",
            "Attendance",
            "Notes",
        ])

        self.attendance_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.attendance_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.attendance_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self.attendance_table.setAlternatingRowColors(True)
        self.attendance_table.setDragEnabled(False)
        self.attendance_table.setDragDropMode(
            QTableWidget.DragDropMode.NoDragDrop
        )
        self.attendance_table.verticalHeader().setVisible(False)
        self.attendance_table.verticalHeader().setDefaultSectionSize(48)

        header = self.attendance_table.horizontalHeader()
        header.setSectionsMovable(False)
        header.setMinimumSectionSize(72)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setStretchLastSection(False)

        card_layout.addWidget(self.attendance_table, 1)

        # Footer action row
        footer_layout = QHBoxLayout()
        footer_layout.setContentsMargins(0, 0, 0, 0)
        footer_layout.setSpacing(12)

        self.refresh_button = QPushButton("Refresh", self.roster_card)
        self.refresh_button.setObjectName("secondaryButton")
        self.refresh_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_button.setMinimumHeight(38)

        self.save_button = QPushButton("Save attendance", self.roster_card)
        self.save_button.setObjectName("primaryButton")
        self.save_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_button.setMinimumHeight(38)

        footer_layout.addWidget(self.refresh_button)
        footer_layout.addStretch()
        footer_layout.addWidget(self.save_button)
        card_layout.addLayout(footer_layout)

        main_layout.addWidget(self.roster_card, 1)

        self.refresh_button.clicked.connect(self.refresh)
        self.save_button.clicked.connect(self.save_attendance)
        self.batch_combo.currentIndexChanged.connect(lambda: self.load_roster())
        self.date_edit.dateChanged.connect(lambda: self.load_roster())

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not event.spontaneous():
            self.refresh()

    def refresh(self) -> None:
        """Reload batches (preserving current choice) and refresh roster."""
        current_batch_id = self.batch_combo.currentData()
        self.load_batches(selected_batch_id=current_batch_id)
        self.load_roster()

    def open_for_date_and_batch(
        self,
        target_date: date | QDate | None = None,
        batch_id: int | None = None,
    ) -> None:
        """Preselect a specific date (default today) and batch, then load roster."""
        if isinstance(target_date, date):
            qdate = QDate(target_date.year, target_date.month, target_date.day)
        elif isinstance(target_date, QDate):
            qdate = target_date
        else:
            qdate = QDate.currentDate()

        with QSignalBlocker(self.date_edit):
            self.date_edit.setDate(qdate)

        self.load_batches(selected_batch_id=batch_id)
        self.load_roster()

    def load_batches(self, selected_batch_id: int | None = None) -> None:
        """Load active batches into the batch selector."""
        try:
            self._batches = list_batches(active_only=True)
        except Exception as error:
            QMessageBox.critical(
                self,
                "Error",
                f"Could not load batches:\n{error}",
            )
            self._batches = []

        with QSignalBlocker(self.batch_combo):
            self.batch_combo.clear()
            for batch in self._batches:
                self.batch_combo.addItem(batch["name"], batch["id"])

            if selected_batch_id is not None:
                idx = self.batch_combo.findData(selected_batch_id)
                if idx >= 0:
                    self.batch_combo.setCurrentIndex(idx)

    def _set_banner(self, message: str | None, tone: str = "muted") -> None:
        self._banner_tone = tone
        if not message:
            self.status_banner.setVisible(False)
            self.status_banner_label.setText("")
            return

        self.status_banner_label.setText(message)
        self.status_banner.setVisible(True)
        self._apply_banner_style(get_theme())

    def _apply_banner_style(self, theme: ThemeTokens) -> None:
        if self._banner_tone == "bad":
            bg, fg, border = theme.bad_soft, theme.bad, theme.bad
        elif self._banner_tone == "warn":
            bg, fg, border = theme.warn_soft, theme.warn, theme.warn
        else:
            bg, fg, border = theme.surface_alt, theme.text_muted, theme.border

        self.status_banner.setStyleSheet(f"""
            QFrame#statusBanner {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: {theme.radius_control}px;
            }}
        """)
        self.status_banner_label.setStyleSheet(
            f"color: {fg}; font-size: 13px; font-weight: 600; border: none;"
        )

    def load_roster(self) -> None:
        """Load scheduled students for the selected batch and date."""
        self.attendance_table.setRowCount(0)
        self._row_statuses.clear()
        self._row_buttons.clear()
        self._active_cancellation = None

        batch_id = self.batch_combo.currentData()
        batch_name = self.batch_combo.currentText()
        attendance_date = self.date_edit.date().toString("yyyy-MM-dd")
        display_date = self.date_edit.date().toString("dd MMM yyyy")

        if batch_id is None:
            self.summary_context_label.setText("No active batches")
            self.roster_count_label.setText("0 students")
            self._set_banner(
                "No active batches found. Create a batch first to record attendance.",
                tone="muted",
            )
            self._update_summary_counts()
            return

        self.summary_context_label.setText(f"{batch_name}  •  {display_date}")

        if attendance_date > date.today().isoformat():
            self.roster_count_label.setText("0 students")
            self._set_banner(
                "Future dates are not allowed. Select today or an earlier date.",
                tone="bad",
            )
            self._update_summary_counts()
            return

        try:
            cancellations = list_class_cancellations(
                start_date=attendance_date,
                end_date=attendance_date,
                batch_id=batch_id,
            )
            roster = get_batch_attendance_roster(batch_id, attendance_date)
        except Exception as error:
            QMessageBox.critical(
                self,
                "Error",
                f"Could not load attendance roster:\n{error}",
            )
            self._update_summary_counts()
            return

        if cancellations and not roster:
            cancellation = cancellations[0]
            self._active_cancellation = cancellation
            reason = cancellation.get("reason")
            kind = cancellation["cancellation_type"]
            if kind == "holiday":
                detail = f"Holiday ({reason})" if reason else "Holiday"
                msg = f"{detail} — classes are closed on this date."
            elif kind == "teacher_leave":
                detail = f"Teacher Leave ({reason})" if reason else "Teacher Leave"
                msg = f"{detail} — classes are cancelled on this date."
            else:
                detail = (
                    f"Class Cancelled ({reason})" if reason else "Class Cancelled"
                )
                msg = f"{detail} — this batch is cancelled on this date."
            self._set_banner(msg, tone="warn")
        elif not roster:
            self._set_banner(
                "No students scheduled for this batch on this date "
                "(check batch schedule days or student joining dates).",
                tone="muted",
            )
        else:
            self._set_banner(None)

        student_count = len(roster)
        student_word = "student" if student_count == 1 else "students"
        self.roster_count_label.setText(f"{student_count} {student_word}")

        self.attendance_table.setRowCount(student_count)
        theme = get_theme()

        for row, student in enumerate(roster):
            name_item = QTableWidgetItem(student["name"])
            name_item.setData(Qt.ItemDataRole.UserRole, student["student_id"])

            class_item = QTableWidgetItem(student["class_name"] or "—")

            self.attendance_table.setItem(row, 0, name_item)
            self.attendance_table.setItem(row, 1, class_item)

            choice_container, row_buttons = self._create_row_choices(
                row,
                student["status"],
                theme,
            )
            self._row_statuses.append(student["status"])
            self._row_buttons.append(row_buttons)
            self.attendance_table.setCellWidget(row, 2, choice_container)

            notes_input = QLineEdit(self.attendance_table)
            notes_input.setObjectName("tableNotesInput")
            notes_input.setPlaceholderText("Optional notes")
            notes_input.setText(student["notes"] or "")
            self.attendance_table.setCellWidget(row, 3, notes_input)
            self.attendance_table.setRowHeight(row, 48)

        self._update_summary_counts()

    def _create_row_choices(
        self,
        row: int,
        initial_status: str | None,
        theme: ThemeTokens,
    ) -> tuple[QWidget, dict[str, QPushButton]]:
        container = QWidget(self.attendance_table)
        layout = QHBoxLayout(container)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(6)

        buttons: dict[str, QPushButton] = {}
        for status_key, label, _fg, _bg in _STATUS_CHOICES:
            btn = QPushButton(label, container)
            btn.setCheckable(True)
            btn.setChecked(initial_status == status_key)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            btn.setMinimumHeight(28)
            btn.setMinimumWidth(68)
            btn.clicked.connect(
                lambda checked=False, r=row, s=status_key: self._on_choice_clicked(
                    r, s, checked
                )
            )
            buttons[status_key] = btn
            layout.addWidget(btn)

        self._style_row_buttons(buttons, initial_status, theme)
        return container, buttons

    def _on_choice_clicked(
        self,
        row: int,
        status_key: str,
        checked: bool,
    ) -> None:
        new_status = status_key if checked else None
        self.set_row_status(row, new_status)

    def set_row_status(self, row: int, status: str | None) -> None:
        """Programmatically or interactively set Present/Absent/Leave/None for a row."""
        if not (0 <= row < len(self._row_statuses)):
            return
        self._row_statuses[row] = status
        buttons = self._row_buttons[row]
        for key, btn in buttons.items():
            with QSignalBlocker(btn):
                btn.setChecked(key == status)
        self._style_row_buttons(buttons, status, get_theme())
        self._update_summary_counts()

    def get_row_status(self, row: int) -> str | None:
        """Return the selected attendance status ('present'/'absent'/'leave'/None)."""
        if 0 <= row < len(self._row_statuses):
            return self._row_statuses[row]
        return None

    def row_choice_buttons(self, row: int) -> dict[str, QPushButton]:
        """Return the Present/Absent/Leave button dict for the given row."""
        return self._row_buttons[row]

    def _style_row_buttons(
        self,
        buttons: dict[str, QPushButton],
        selected_status: str | None,
        theme: ThemeTokens,
    ) -> None:
        for status_key, _label, fg_token, bg_token in _STATUS_CHOICES:
            btn = buttons[status_key]
            if status_key == selected_status:
                fg = theme.get(fg_token, theme.accent)
                bg = theme.get(bg_token, theme.accent_soft)
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {bg};
                        color: {fg};
                        border: 1px solid {fg};
                        border-radius: {theme.radius_control}px;
                        padding: 4px 10px;
                        font-size: 12px;
                        font-weight: bold;
                    }}
                """)
            else:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {theme.surface};
                        color: {theme.text_secondary};
                        border: 1px solid {theme.border};
                        border-radius: {theme.radius_control}px;
                        padding: 4px 10px;
                        font-size: 12px;
                        font-weight: normal;
                    }}
                    QPushButton:hover {{
                        background-color: {theme.surface_hover};
                        border-color: {theme.border_strong};
                    }}
                """)

    def _update_summary_counts(self) -> None:
        counts = {"present": 0, "absent": 0, "leave": 0, "unmarked": 0}
        for status in self._row_statuses:
            if status in ("present", "absent", "leave"):
                counts[status] += 1
            else:
                counts["unmarked"] += 1

        for key, card in self.summary_cards.items():
            card.set_value(str(counts[key]))

    def save_attendance(self) -> bool:
        """Validate and save attendance for all marked students."""
        batch_id = self.batch_combo.currentData()
        if batch_id is None:
            QMessageBox.warning(
                self,
                "No Batch Selected",
                "Please select a batch first.",
            )
            return False

        attendance_date = self.date_edit.date().toString("yyyy-MM-dd")
        if attendance_date > date.today().isoformat():
            QMessageBox.warning(
                self,
                "Invalid Date",
                "Attendance date cannot be in the future.",
            )
            return False

        if self._active_cancellation is not None:
            QMessageBox.warning(
                self,
                "Class Not Scheduled",
                self.status_banner_label.text(),
            )
            return False

        row_count = self.attendance_table.rowCount()
        if row_count == 0:
            QMessageBox.information(
                self,
                "Nothing to Save",
                "No students are scheduled for this batch on the selected date.",
            )
            return False

        entries_to_save: list[tuple[int, str, str]] = []
        for row in range(row_count):
            status = self.get_row_status(row)
            if status is None:
                continue
            name_item = self.attendance_table.item(row, 0)
            student_id = name_item.data(Qt.ItemDataRole.UserRole)
            notes_widget = self.attendance_table.cellWidget(row, 3)
            notes_text = (
                notes_widget.text() if isinstance(notes_widget, QLineEdit) else ""
            )
            entries_to_save.append((student_id, status, notes_text))

        if not entries_to_save:
            QMessageBox.information(
                self,
                "Nothing Marked",
                "Mark Present, Absent, or Leave for at least one student before saving.",
            )
            return False

        try:
            for student_id, status, notes_text in entries_to_save:
                mark_attendance(
                    student_id,
                    attendance_date,
                    status,
                    notes_text,
                )
        except ValueError as error:
            QMessageBox.warning(
                self,
                "Invalid Attendance",
                str(error),
            )
            return False
        except Exception as error:
            QMessageBox.critical(
                self,
                "Save Failed",
                f"Could not save attendance:\n{error}",
            )
            return False

        QMessageBox.information(
            self,
            "Attendance Saved",
            f"Attendance saved for {len(entries_to_save)} student(s).",
        )
        self.load_roster()
        self.attendance_saved.emit()
        return True

    def apply_theme(self, theme: ThemeTokens) -> None:
        """Apply Warm Sand theme tokens across cards, table, calendar, and buttons."""
        card_qss = f"""
            QFrame#surfaceCard {{
                background-color: {theme.surface};
                border: 1px solid {theme.border};
                border-radius: {theme.radius_card}px;
            }}
        """
        self.summary_card.setStyleSheet(card_qss)
        self.roster_card.setStyleSheet(card_qss)

        self.summary_heading.setStyleSheet(
            f"font-family: '{theme.font_serif}'; font-size: 18px; "
            f"font-weight: bold; color: {theme.text_primary}; border: none;"
        )
        muted_qss = (
            f"color: {theme.text_muted}; font-size: 12px; border: none;"
        )
        self.summary_context_label.setStyleSheet(muted_qss)
        self.roster_count_label.setStyleSheet(muted_qss)

        field_label_qss = (
            f"color: {theme.text_secondary}; font-size: 13px; "
            "font-weight: 600; border: none;"
        )
        self.batch_label.setStyleSheet(field_label_qss)
        self.date_label.setStyleSheet(field_label_qss)

        self.attendance_table.setStyleSheet(
            build_table_stylesheet(theme)
            + f"""
            QLineEdit#tableNotesInput {{
                background-color: {theme.input_bg};
                color: {theme.text_primary};
                border: 1px solid {theme.input_border};
                border-radius: {theme.radius_control}px;
                padding: 4px 10px;
                min-height: 24px;
            }}
            QLineEdit#tableNotesInput:focus {{
                border: 1px solid {theme.input_focus};
            }}
            """
        )
        calendar = self.date_edit.calendarWidget()
        if calendar is not None:
            calendar.setStyleSheet(build_calendar_stylesheet(theme))

        if self.status_banner.isVisible():
            self._apply_banner_style(theme)

        for row, buttons in enumerate(self._row_buttons):
            self._style_row_buttons(buttons, self._row_statuses[row], theme)
