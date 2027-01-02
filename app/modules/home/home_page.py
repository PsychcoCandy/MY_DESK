"""Warm Sand Home page widget inside the MY DESK page router."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.database import db
from app.modules.finance import (
    account_service,
    dashboard_service,
    investment_service,
)
from app.modules.tuition import (
    attendance_service,
    batch_service,
    calendar_service,
    payment_service,
    student_service,
)
from app.ui.components import AttentionRow, ModuleCard, QuickActionBar, WeekRow
from app.ui.formatting import (
    format_full_date,
    format_inr,
    format_time_greeting,
)
from app.ui.theme import ThemeTokens, get_theme, get_theme_manager

BACKUP_STALE_DAYS = 7
MAX_ATTENTION_ITEMS = 3
WEEK_DAYS_COUNT = 4


class HomePage(QWidget):
    """Fixed Warm Sand Home page summarizing Tuition, Finance, alerts, and week."""

    add_student_requested = Signal()
    open_tuition_requested = Signal()
    open_finance_requested = Signal()
    open_fees_requested = Signal()
    open_attendance_requested = Signal()
    open_attendance_batch_requested = Signal(int)
    open_backup_requested = Signal()
    add_transaction_requested = Signal()

    def __init__(
        self,
        parent=None,
        today_provider: Callable[[], date] | None = None,
        now_provider: Callable[[], datetime] | None = None,
    ):
        super().__init__(parent)
        self._today_provider = today_provider or date.today
        self._now_provider = now_provider or datetime.now
        self._pending_attendance_batch_ids: list[int] = []
        self._today_scheduled_batch_ids: list[int] = []
        self._preferred_attendance_batch_id: int | None = None

        self.setObjectName("pageCanvas")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self._build_ui()
        self.apply_theme(get_theme())
        get_theme_manager().theme_changed.connect(self.apply_theme)
        self.refresh()

    def _build_ui(self) -> None:
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.viewport().setObjectName("pageCanvas")
        self.scroll_area.viewport().setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )

        self.content_widget = QWidget()
        self.content_widget.setObjectName("pageCanvas")
        self.content_widget.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )

        main_layout = QVBoxLayout(self.content_widget)
        main_layout.setContentsMargins(32, 20, 32, 20)
        main_layout.setSpacing(14)

        # 1. Greeting header
        header_layout = QVBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(4)

        self.greeting_label = QLabel()
        self.greeting_label.setObjectName("pageTitle")

        self.date_label = QLabel()
        self.date_label.setObjectName("muted")

        header_layout.addWidget(self.greeting_label)
        header_layout.addWidget(self.date_label)
        main_layout.addLayout(header_layout)

        # Quick actions row
        self.quick_action_bar = QuickActionBar([
            ("+ Add student", self.add_student_requested.emit, True),
            ("+ Record payment", self.open_fees_requested.emit, False),
            ("+ Mark attendance", self.open_attendance_requested.emit, False),
            ("+ Add transaction", self.add_transaction_requested.emit, False),
        ])
        main_layout.addWidget(self.quick_action_bar)

        # 2. Two large module cards side by side
        modules_layout = QHBoxLayout()
        modules_layout.setSpacing(18)

        self.tuition_card = ModuleCard(
            title="Tuition",
            subtitle="",
            primary_button_text="Open Tuition",
            note_text="All time",
        )
        self.tuition_card.primary_clicked.connect(
            self.open_tuition_requested.emit
        )

        self.finance_card = ModuleCard(
            title="Finance",
            subtitle="",
            primary_button_text="Open Finance",
        )
        self.finance_card.primary_clicked.connect(
            self.open_finance_requested.emit
        )

        modules_layout.addWidget(self.tuition_card, 1)
        modules_layout.addWidget(self.finance_card, 1)
        main_layout.addLayout(modules_layout)

        # 3. Bottom two panels side by side
        panels_layout = QHBoxLayout()
        panels_layout.setSpacing(18)

        self.attention_panel = self._create_panel_frame("Needs your attention")
        self.attention_list_layout = self.attention_panel.body_layout

        self.week_panel = self._create_panel_frame("This week")
        self.week_list_layout = self.week_panel.body_layout

        panels_layout.addWidget(self.attention_panel, 1)
        panels_layout.addWidget(self.week_panel, 1)
        main_layout.addLayout(panels_layout)
        main_layout.addStretch()

        self.scroll_area.setWidget(self.content_widget)
        outer_layout.addWidget(self.scroll_area)

    def _create_panel_frame(self, title: str) -> QFrame:
        panel = QFrame()
        panel.setObjectName("surfaceCard")
        panel.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        panel.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(22, 16, 22, 16)
        layout.setSpacing(10)

        heading = QLabel(title)
        heading.setObjectName("cardTitle")
        layout.addWidget(heading)

        body_layout = QVBoxLayout()
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(7)
        layout.addLayout(body_layout)
        layout.addStretch()

        panel.heading_label = heading
        panel.body_layout = body_layout
        return panel

    @staticmethod
    def _clear_layout(layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
            elif item.layout() is not None:
                HomePage._clear_layout(item.layout())
                item.layout().deleteLater()

    @staticmethod
    def _format_percentage(value: float | int) -> str:
        numeric = float(value)
        if numeric.is_integer():
            return f"{int(numeric)}%"
        return f"{numeric:.1f}%"

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not event.spontaneous():
            self.refresh()

    def apply_theme(self, theme: ThemeTokens) -> None:
        """Apply Warm Sand theme tokens to the Home page panels."""
        panel_qss = f"""
            QFrame#surfaceCard {{
                background-color: {theme.surface};
                border: 1px solid {theme.border};
                border-radius: {theme.radius_card}px;
            }}
        """
        heading_qss = (
            f"font-family: '{theme.font_serif}'; font-size: 19px; "
            f"font-weight: bold; color: {theme.text_primary}; border: none;"
        )
        for panel in (self.attention_panel, self.week_panel):
            panel.setStyleSheet(panel_qss)
            panel.heading_label.setStyleSheet(heading_qss)

        empty_card = getattr(self, "_caught_up_card", None)
        if empty_card is not None and empty_card.parent() is not None:
            self._style_caught_up_card(empty_card, theme)

    def _style_caught_up_card(
        self,
        card: QFrame,
        theme: ThemeTokens,
    ) -> None:
        card.setStyleSheet(f"""
            QFrame#caughtUpCard {{
                background-color: {theme.surface_alt};
                border: 1px solid {theme.border};
                border-radius: {theme.radius_inner}px;
            }}
        """)
        card.title_label.setStyleSheet(
            f"color: {theme.good}; font-size: 14px; "
            "font-weight: 700; border: none;"
        )
        card.subtitle_label.setStyleSheet(
            f"color: {theme.text_muted}; font-size: 12px; border: none;"
        )

    def refresh(self) -> None:
        """Reload all dashboard numbers, alerts, and week schedule from services."""
        now = self._now_provider()
        today = self._today_provider()

        self.greeting_label.setText(format_time_greeting(now))
        self.date_label.setText(format_full_date(today))

        # --- Tuition data (all-time fees matching Fees screen + monthly attendance) ---
        all_students = student_service.list_students()
        active_students_count = sum(
            1 for student in all_students if student["is_active"]
        )
        active_batches = batch_service.list_batches(active_only=True)
        active_batches_count = len(active_batches)

        student_word = "student" if active_students_count == 1 else "students"
        batch_word = "batch" if active_batches_count == 1 else "batches"
        self.tuition_card.set_subtitle(
            f"{active_students_count} active {student_word} "
            f"in {active_batches_count} {batch_word}"
        )

        fee_summaries = payment_service.get_payment_dashboard_data()
        expected = sum(item["net_dues"] for item in fee_summaries)
        collected = sum(item["total_received"] for item in fee_summaries)
        outstanding = sum(item["outstanding"] for item in fee_summaries)

        month_start = today.replace(day=1).isoformat()
        month_end = today.isoformat()
        attendance_dashboard = attendance_service.get_attendance_dashboard(
            month_start,
            month_end,
        )
        attendance_text = self._format_percentage(
            attendance_dashboard["attendance_percentage"]
        )

        self.tuition_card.set_stats([
            ("Expected", format_inr(expected), "text_primary"),
            ("Collected", format_inr(collected), "good"),
            ("Outstanding", format_inr(outstanding), "bad"),
            ("Attendance", attendance_text, "accent"),
        ])

        # --- Finance data (current month) ---
        active_accounts = account_service.get_accounts(active_only=True)
        investments = investment_service.get_investments()
        account_word = "account" if len(active_accounts) == 1 else "accounts"
        investment_word = (
            "investment" if len(investments) == 1 else "investments"
        )
        self.finance_card.set_subtitle(
            f"{len(active_accounts)} {account_word}, "
            f"{len(investments)} {investment_word}"
        )

        finance_summary = dashboard_service.get_dashboard_summary(
            today.year,
            today.month,
        )
        monthly = finance_summary["monthly_summary"]
        savings = monthly["savings"]
        savings_token = "accent" if savings >= 0 else "bad"

        self.finance_card.set_stats([
            ("Earning", format_inr(monthly["income"]), "good"),
            ("Expense", format_inr(monthly["expense"]), "text_primary"),
            ("Savings", format_inr(savings), savings_token),
            ("Transactions", str(monthly["transaction_count"]), "text_primary"),
        ])

        # --- Needs your attention (up to 3 items) ---
        self._populate_attention_items(
            today=today,
            now=now,
            fee_summaries=fee_summaries,
            total_outstanding=outstanding,
            active_batches=active_batches,
        )

        # --- This week (next 4 days) ---
        self._populate_week_items(
            today=today,
            active_batches=active_batches,
            fee_summaries=fee_summaries,
        )

    def _populate_attention_items(
        self,
        today: date,
        now: datetime,
        fee_summaries: list[dict],
        total_outstanding: int,
        active_batches: list[dict],
    ) -> None:
        self._clear_layout(self.attention_list_layout)
        self._caught_up_card = None

        items: list[tuple[str, str, str, str, Callable[[], None]]] = []

        # 1. Unpaid fees
        unpaid_students = [
            item for item in fee_summaries if item["outstanding"] > 0
        ]
        if unpaid_students:
            count = len(unpaid_students)
            student_word = "student" if count == 1 else "students"
            items.append((
                "bad",
                f"{count} {student_word} with unpaid fees",
                f"{format_inr(total_outstanding)} total outstanding",
                "Review",
                self.open_fees_requested.emit,
            ))

        # 2. Unmarked attendance today
        today_iso = today.isoformat()
        today_cancellations = calendar_service.list_class_cancellations(
            start_date=today_iso,
            end_date=today_iso,
        )
        global_cancelled = any(
            c["type"] in ("holiday", "teacher_leave")
            for c in today_cancellations
        )
        cancelled_batch_ids = {
            c["batch_id"]
            for c in today_cancellations
            if c.get("batch_id") is not None
        }

        self._pending_attendance_batch_ids = []
        self._today_scheduled_batch_ids = []
        pending_batches: list[str] = []
        unmarked_students = 0
        for batch in active_batches:
            if (
                not global_cancelled
                and batch["id"] not in cancelled_batch_ids
                and today.weekday() in batch.get("working_days", ())
            ):
                self._today_scheduled_batch_ids.append(batch["id"])

            roster = attendance_service.get_batch_attendance_roster(
                batch["id"],
                today_iso,
            )
            missing = sum(1 for row in roster if row["status"] is None)
            if missing > 0:
                self._pending_attendance_batch_ids.append(batch["id"])
                pending_batches.append(batch["name"])
                unmarked_students += missing

        if self._pending_attendance_batch_ids:
            self._preferred_attendance_batch_id = next(
                (
                    bid
                    for bid in self._pending_attendance_batch_ids
                    if bid in self._today_scheduled_batch_ids
                ),
                self._pending_attendance_batch_ids[0],
            )
        elif self._today_scheduled_batch_ids:
            self._preferred_attendance_batch_id = (
                self._today_scheduled_batch_ids[0]
            )
        elif active_batches:
            self._preferred_attendance_batch_id = active_batches[0]["id"]
        else:
            self._preferred_attendance_batch_id = None

        if pending_batches:
            if len(pending_batches) == 1:
                att_title = f"Attendance unmarked for {pending_batches[0]}"
            else:
                att_title = (
                    f"Attendance unmarked for {len(pending_batches)} batches"
                )
            student_word = "student" if unmarked_students == 1 else "students"
            target_batch_id = self._preferred_attendance_batch_id
            items.append((
                "warn",
                att_title,
                f"{unmarked_students} {student_word} pending today",
                "Mark now",
                lambda b_id=target_batch_id: (
                    self.open_attendance_batch_requested.emit(b_id)
                    if b_id is not None
                    else self.open_attendance_requested.emit()
                ),
            ))

        # 3. Missing or old backup
        backup_status = self._get_backup_alert(now)
        if backup_status is not None:
            title, subtitle = backup_status
            items.append((
                "warn",
                title,
                subtitle,
                "Back up",
                self.open_backup_requested.emit,
            ))

        visible_items = items[:MAX_ATTENTION_ITEMS]
        if not visible_items:
            empty_card = QFrame()
            empty_card.setObjectName("caughtUpCard")
            empty_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            empty_layout = QVBoxLayout(empty_card)
            empty_layout.setContentsMargins(16, 16, 16, 16)
            empty_layout.setSpacing(4)

            title_label = QLabel("All caught up")
            subtitle_label = QLabel(
                "No unpaid fees, pending attendance, or overdue backups."
            )
            subtitle_label.setWordWrap(True)

            empty_layout.addWidget(title_label)
            empty_layout.addWidget(subtitle_label)
            empty_card.title_label = title_label
            empty_card.subtitle_label = subtitle_label

            self._style_caught_up_card(empty_card, get_theme())
            self._caught_up_card = empty_card
            self.attention_list_layout.addWidget(empty_card)
            return

        for dot_token, title, subtitle, action_text, callback in visible_items:
            row = AttentionRow(
                title=title,
                subtitle=subtitle,
                action_text=action_text,
                dot_color_token=dot_token,
                parent=self.attention_panel,
            )
            row.action_clicked.connect(callback)
            self.attention_list_layout.addWidget(row)

    @staticmethod
    def _get_backup_alert(now: datetime) -> tuple[str, str] | None:
        backup_dir = db.DATA_DIR / "backups"
        if not backup_dir.exists():
            return (
                "No backup found",
                "Create a backup to protect your records",
            )

        backups = sorted(
            backup_dir.glob("my_desk_backup_*.db"),
            key=lambda path: (path.stat().st_mtime_ns, path.name),
            reverse=True,
        )
        if not backups:
            return (
                "No backup found",
                "Create a backup to protect your records",
            )

        latest_mtime = datetime.fromtimestamp(backups[0].stat().st_mtime)
        age_days = (now - latest_mtime).days
        if age_days >= BACKUP_STALE_DAYS:
            return (
                f"Last backup was {age_days} days ago",
                f"Backed up on {latest_mtime.strftime('%d %b %Y')}",
            )
        return None

    def _populate_week_items(
        self,
        today: date,
        active_batches: list[dict],
        fee_summaries: list[dict],
    ) -> None:
        self._clear_layout(self.week_list_layout)

        days = [today + timedelta(days=offset) for offset in range(WEEK_DAYS_COUNT)]
        cancellations = calendar_service.list_class_cancellations(
            start_date=days[0].isoformat(),
            end_date=days[-1].isoformat(),
        )
        unpaid_count = sum(
            1 for item in fee_summaries if item["outstanding"] > 0
        )

        for target_day in days:
            day_iso = target_day.isoformat()
            is_today = target_day == today

            day_cancellations = [
                item
                for item in cancellations
                if item["start_date"] <= day_iso <= item["end_date"]
            ]
            general_holiday = next(
                (
                    item
                    for item in day_cancellations
                    if item["cancellation_type"] == "holiday"
                ),
                None,
            )
            teacher_leave = next(
                (
                    item
                    for item in day_cancellations
                    if item["cancellation_type"] == "teacher_leave"
                ),
                None,
            )
            cancelled_batch_ids = {
                item["batch_id"]
                for item in day_cancellations
                if item["cancellation_type"] == "batch_cancelled"
                and item["batch_id"] is not None
            }

            scheduled_batches = [
                batch
                for batch in active_batches
                if target_day.weekday() in batch.get("working_days", [])
                and batch["id"] not in cancelled_batch_ids
            ]

            title, subtitle = self._build_day_summary(
                is_today=is_today,
                general_holiday=general_holiday,
                teacher_leave=teacher_leave,
                scheduled_batches=scheduled_batches,
                cancelled_batch_count=len(cancelled_batch_ids),
                unpaid_count=unpaid_count,
            )

            row = WeekRow(
                day_abbr=target_day.strftime("%a"),
                day_number=f"{target_day.day:02d}",
                title=title,
                subtitle=subtitle,
                is_today=is_today,
                parent=self.week_panel,
            )
            self.week_list_layout.addWidget(row)

    @staticmethod
    def _build_day_summary(
        is_today: bool,
        general_holiday: dict | None,
        teacher_leave: dict | None,
        scheduled_batches: list[dict],
        cancelled_batch_count: int,
        unpaid_count: int,
    ) -> tuple[str, str]:
        batch_count = len(scheduled_batches)
        batch_word = "batch" if batch_count == 1 else "batches"

        if batch_count > 0:
            preview_names = ", ".join(
                batch["name"] for batch in scheduled_batches[:2]
            )
            if batch_count > 2:
                preview_names += f" +{batch_count - 2} more"
            schedule_subtitle = (
                f"{batch_count} {batch_word}: {preview_names}"
            )
        elif cancelled_batch_count > 0:
            schedule_subtitle = "Scheduled classes cancelled"
        else:
            schedule_subtitle = "No classes scheduled"

        if general_holiday is not None:
            reason = general_holiday.get("reason") or "All classes closed"
            title = "Today • Holiday" if is_today else "Holiday"
            return title, reason

        if teacher_leave is not None:
            reason = teacher_leave.get("reason") or "Teacher leave"
            title = "Today • Teacher leave" if is_today else "Teacher leave"
            return title, reason

        if is_today:
            parts = [schedule_subtitle]
            if unpaid_count > 0:
                student_word = "student" if unpaid_count == 1 else "students"
                parts.append(f"{unpaid_count} {student_word} unpaid")
            return "Today", "  •  ".join(parts)

        if batch_count > 0:
            title = f"{batch_count} {batch_word} scheduled"
            subtitle = ", ".join(batch["name"] for batch in scheduled_batches[:3])
            if batch_count > 3:
                subtitle += f" +{batch_count - 3} more"
            return title, subtitle

        if cancelled_batch_count > 0:
            return "Class cancelled", "No remaining classes scheduled"

        return "No classes scheduled", "Free day"
