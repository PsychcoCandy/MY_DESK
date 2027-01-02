"""Tests for Home page widgets, service accuracy, navigation, and themes."""

import os
from datetime import date, datetime, timedelta

import pytest
from PySide6.QtWidgets import QApplication

from app.database import db
from app.main import MyDesk
from app.modules.finance import (
    account_service,
    investment_service,
    transaction_service,
    transfer_service,
)
from app.modules.home.home_page import HomePage
from app.modules.settings import settings_service
from app.modules.tuition import (
    attendance_service,
    batch_service,
    calendar_service,
    payment_service,
    student_service,
)
from app.ui import theme as theme_module
from app.ui.components import (
    AttentionRow,
    ModuleCard,
    QuickActionBar,
    StatCard,
    WeekRow,
)
from app.ui.theme import DARK_THEME, LIGHT_THEME, ThemeManager, apply_theme


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture
def isolated_home_env(tmp_path, monkeypatch, qapp):
    database_path = tmp_path / "test_home.db"
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DATABASE_PATH", database_path)
    db.initialize_database()
    settings_service.initialize_settings()

    original_manager = theme_module._theme_manager
    theme_module._theme_manager = ThemeManager()
    yield tmp_path
    theme_module._theme_manager = original_manager


def test_reusable_components_follow_theme_tokens(isolated_home_env, qapp):
    apply_theme("light", persist=False)

    stat = StatCard("Outstanding", "₹1,200", color_token="bad")
    assert LIGHT_THEME.bad in stat.value_widget.styleSheet()

    card = ModuleCard("Tuition", "2 active students", "Open Tuition", note_text="All time")
    card.set_stats([
        ("Expected", "₹2,000", "text_primary"),
        ("Collected", "₹800", "good"),
        ("Outstanding", "₹1,200", "bad"),
        ("Attendance", "90%", "accent"),
    ])
    assert len(card.stat_cards) == 4
    assert card.note_label.text() == "All time"
    assert not hasattr(card, "secondary_button")
    assert not card.note_label.isHidden()

    action_bar = QuickActionBar([
        ("+ Add student", None, True),
        ("+ Record payment", None, False),
        ("+ Mark attendance", None, False),
        ("+ Add transaction", None, False),
    ])
    assert [btn.text() for btn in action_bar.buttons] == [
        "+ Add student",
        "+ Record payment",
        "+ Mark attendance",
        "+ Add transaction",
    ]
    assert action_bar.buttons[0].objectName() == "primaryButton"
    assert all(btn.objectName() == "secondaryButton" for btn in action_bar.buttons[1:])

    # Wrapping behavior when container narrows
    action_bar.show()
    action_bar.resize(900, 100)
    qapp.processEvents()
    single_row_ys = {btn.y() for btn in action_bar.buttons}
    assert len(single_row_ys) == 1

    action_bar.resize(360, 200)
    qapp.processEvents()
    wrapped_ys = {btn.y() for btn in action_bar.buttons}
    assert len(wrapped_ys) >= 2
    assert all(btn.geometry().right() <= 360 for btn in action_bar.buttons)
    assert action_bar.flow_layout.heightForWidth(360) > action_bar.flow_layout.heightForWidth(900)

    row = AttentionRow("Unpaid fees", "₹1,200 outstanding", "Review", dot_color_token="bad")
    assert LIGHT_THEME.bad in row.dot.styleSheet()

    today_row = WeekRow("SAT", "02", "Today", "2 batches", is_today=True)
    other_row = WeekRow("SUN", "03", "No classes", "Free day", is_today=False)
    assert LIGHT_THEME.accent_button_bg in today_row.chip.styleSheet()
    assert LIGHT_THEME.surface in other_row.chip.styleSheet()

    apply_theme("dark", persist=False)
    assert DARK_THEME.bad in stat.value_widget.styleSheet()
    assert DARK_THEME.accent_button_bg in today_row.chip.styleSheet()

    for widget in (stat, card, action_bar, row, today_row, other_row):
        widget.close()
        widget.deleteLater()


def test_home_page_displays_accurate_tuition_and_finance_data(isolated_home_env):
    fixed_today = date(2027, 1, 2)
    fixed_now = datetime(2027, 1, 2, 10, 30)

    # Seed Tuition data: 2 active students, 1 inactive student, 1 batch
    batch_id = batch_service.create_batch(
        "Morning Batch",
        working_days=[fixed_today.weekday(), (fixed_today + timedelta(days=2)).weekday()],
        start_date="2026-11-01",
    )
    s1 = student_service.register_student(
        "Aarav", "9", "DPS", ["Math"], "9000000001", 1500, "2026-12-01"
    )
    s2 = student_service.register_student(
        "Diya", "10", "KV", ["Science"], "9000000002", 2000, "2027-01-01"
    )
    s3 = student_service.register_student(
        "Inactive Kid", "8", "KV", ["English"], "9000000003", 1000, "2026-12-01"
    )
    student_service.set_student_active_status(s3, False)

    batch_service.assign_student_to_batch(s1, batch_id, "2026-12-01")
    batch_service.assign_student_to_batch(s2, batch_id, "2027-01-01")

    # Carried-over Dec due + Jan dues; partial & advance payments
    payment_service.generate_monthly_dues("2026-12")
    payment_service.generate_monthly_dues("2027-01")
    # Aarav owes 1500 (Dec) + 1500 (Jan) = 3000; pays 2000 -> 1000 outstanding
    payment_service.record_payment(s1, 2000, "2027-01-02")
    # Diya owes 2000 (Jan); pays 3500 -> 0 outstanding + 1500 advance
    payment_service.record_payment(s2, 3500, "2027-01-02")

    # Attendance in Jan: 1 present, 1 unmarked -> 100% of marked
    attendance_service.mark_attendance(s1, "2027-01-02", "present")

    # Seed Finance data: 2 accounts, 1 investment, income, expense, and a transfer
    acc1 = account_service.create_account("Bank", "bank", 50000)
    acc2 = account_service.create_account("Cash", "cash", 10000)
    investment_service.create_investment("stocks", "Index Fund")

    transaction_service.create_transaction("income", 246300, "Tuition", acc1, "2027-01-02")
    transaction_service.create_transaction("expense", 46300, "Expenses", acc1, "2027-01-02")
    # Transfer between own accounts MUST NOT affect Earning, Expense, or Transactions
    transfer_service.create_transfer(acc1, acc2, 15000, "2027-01-02", "Wallet top-up")

    # Fresh backup so backup alert does not fire
    backup_dir = isolated_home_env / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    fresh_backup = backup_dir / "my_desk_backup_20270102_100000_000000.db"
    fresh_backup.write_bytes(b"backup")

    apply_theme("light", persist=False)
    page = HomePage(
        today_provider=lambda: fixed_today,
        now_provider=lambda: fixed_now,
    )
    try:
        assert page.greeting_label.text() == "Good morning"
        assert page.date_label.text() == "Saturday, 2 January 2027"

        # Tuition card checks (exact match with get_payment_dashboard_data)
        summaries = payment_service.get_payment_dashboard_data()
        assert page.tuition_card.note_label.text() == "All time"
        assert page.tuition_card.subtitle_label.text() == "2 active students in 1 batch"

        tuition_stats = [
            (c.label_widget.text(), c.value_widget.text())
            for c in page.tuition_card.stat_cards
        ]
        assert tuition_stats == [
            ("Expected", "₹5,000"),
            ("Collected", "₹5,500"),
            ("Outstanding", "₹1,000"),
            ("Attendance", "100%"),
        ]
        assert sum(item["net_dues"] for item in summaries) == 5000
        assert sum(item["total_received"] for item in summaries) == 5500
        assert sum(item["outstanding"] for item in summaries) == 1000
        assert LIGHT_THEME.bad in page.tuition_card.stat_cards[2].value_widget.styleSheet()

        # Finance card checks (transfers excluded)
        assert page.finance_card.subtitle_label.text() == "2 accounts, 1 investment"
        finance_stats = [
            (c.label_widget.text(), c.value_widget.text())
            for c in page.finance_card.stat_cards
        ]
        assert finance_stats == [
            ("Earning", "₹2,46,300"),
            ("Expense", "₹46,300"),
            ("Savings", "₹2,00,000"),
            ("Transactions", "2"),
        ]
        assert LIGHT_THEME.accent in page.finance_card.stat_cards[2].value_widget.styleSheet()

        # Attention panel: unpaid fees + unmarked attendance (Diya)
        attention_rows = [
            page.attention_list_layout.itemAt(i).widget()
            for i in range(page.attention_list_layout.count())
        ]
        assert len(attention_rows) == 2
        assert "1 student with unpaid fees" in attention_rows[0].title_label.text()
        assert attention_rows[0].action_button.text() == "Review"
        assert "Morning Batch" in attention_rows[1].title_label.text()
        assert attention_rows[1].action_button.text() == "Mark now"

        # Week panel: 4 days with today's chip highlighted, unpaid count in Today's subtitle,
        # and no invented fee reminders on day <= 5
        week_rows = [
            page.week_list_layout.itemAt(i).widget()
            for i in range(page.week_list_layout.count())
        ]
        assert len(week_rows) == 4
        assert week_rows[0].title_label.text() == "Today"
        assert "1 student unpaid" in week_rows[0].subtitle_label.text()
        assert LIGHT_THEME.accent_button_bg in week_rows[0].chip.styleSheet()
        assert LIGHT_THEME.surface in week_rows[1].chip.styleSheet()
        assert week_rows[1].title_label.text() == "No classes scheduled"
        assert week_rows[2].title_label.text() == "1 batch scheduled"
        assert week_rows[3].title_label.text() == "No classes scheduled"
        for row in week_rows:
            assert "Fee" not in row.title_label.text()
    finally:
        page.close()
        page.deleteLater()


def test_home_page_week_shows_only_real_calendar_and_schedule_on_first_of_month(
    isolated_home_env,
):
    # Jan 31 -> Feb 1..3 (includes 1st of month with unpaid student and teacher leave)
    fixed_today = date(2027, 1, 31)
    fixed_now = datetime(2027, 1, 31, 9, 0)

    batch_service.create_batch(
        "Alpha Batch",
        working_days=[0],  # Monday Feb 1
        start_date="2027-01-01",
    )
    student_service.register_student(
        "Rohan", "9", "DPS", ["Math"], "9000000022", 1000, "2027-01-01"
    )
    payment_service.generate_monthly_dues("2027-01")

    calendar_service.create_class_cancellation(
        "teacher_leave",
        "2027-02-02",
        "2027-02-02",
        reason="Personal leave",
    )

    page = HomePage(
        today_provider=lambda: fixed_today,
        now_provider=lambda: fixed_now,
    )
    try:
        week_rows = [
            page.week_list_layout.itemAt(i).widget()
            for i in range(page.week_list_layout.count())
        ]
        assert len(week_rows) == 4
        assert week_rows[0].title_label.text() == "Today"
        assert "1 student unpaid" in week_rows[0].subtitle_label.text()
        assert week_rows[1].title_label.text() == "1 batch scheduled"
        assert week_rows[1].subtitle_label.text() == "Alpha Batch"
        assert week_rows[2].title_label.text() == "Teacher leave"
        assert week_rows[2].subtitle_label.text() == "Personal leave"
        assert week_rows[3].title_label.text() == "No classes scheduled"
    finally:
        page.close()
        page.deleteLater()


def test_home_page_negative_savings_and_all_caught_up_and_holiday(isolated_home_env):
    fixed_today = date(2027, 1, 2)
    fixed_now = datetime(2027, 1, 2, 18, 0)

    # Fresh backup so backup alert does not trigger
    backup_dir = isolated_home_env / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    (backup_dir / "my_desk_backup_20270102_090000_000000.db").write_bytes(b"ok")

    # Holiday tomorrow
    calendar_service.create_class_cancellation(
        "holiday",
        "2027-01-03",
        "2027-01-03",
        reason="Sunday Festival",
    )

    # Negative savings this month
    acc = account_service.create_account("Bank", "bank", 50000)
    transaction_service.create_transaction("income", 1000, "Other Income", acc, "2027-01-02")
    transaction_service.create_transaction("expense", 3500, "Food", acc, "2027-01-02")

    apply_theme("dark", persist=False)
    page = HomePage(
        today_provider=lambda: fixed_today,
        now_provider=lambda: fixed_now,
    )
    try:
        assert page.greeting_label.text() == "Good evening"
        assert page.finance_card.stat_cards[2].value_widget.text() == "-₹2,500"
        assert DARK_THEME.bad in page.finance_card.stat_cards[2].value_widget.styleSheet()

        # No students, no pending attendance, fresh backup -> All caught up
        caught_up_widget = page.attention_list_layout.itemAt(0).widget()
        assert caught_up_widget.objectName() == "caughtUpCard"
        assert caught_up_widget.title_label.text() == "All caught up"

        # Tomorrow shows Holiday
        tomorrow_row = page.week_list_layout.itemAt(1).widget()
        assert tomorrow_row.title_label.text() == "Holiday"
        assert tomorrow_row.subtitle_label.text() == "Sunday Festival"
    finally:
        page.close()
        page.deleteLater()


def test_home_page_attention_caps_at_three_items_and_old_backup(isolated_home_env):
    fixed_today = date(2027, 1, 2)
    fixed_now = datetime(2027, 1, 15, 13, 0)

    # Old backup (10 days old)
    backup_dir = isolated_home_env / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    old_backup = backup_dir / "my_desk_backup_20270105_090000_000000.db"
    old_backup.write_bytes(b"old")
    old_ts = datetime(2027, 1, 5, 9, 0).timestamp()
    os.utime(old_backup, (old_ts, old_ts))

    # Student with unpaid dues + unmarked attendance today
    batch_id = batch_service.create_batch(
        "Evening Batch",
        working_days=[fixed_today.weekday()],
        start_date="2027-01-01",
    )
    sid = student_service.register_student(
        "Kiran", "10", "School", ["Math"], "9000000009", 1200, "2027-01-01"
    )
    batch_service.assign_student_to_batch(sid, batch_id, "2027-01-01")

    page = HomePage(
        today_provider=lambda: fixed_today,
        now_provider=lambda: fixed_now,
    )
    try:
        assert page.greeting_label.text() == "Good afternoon"
        rows = [
            page.attention_list_layout.itemAt(i).widget()
            for i in range(page.attention_list_layout.count())
        ]
        assert len(rows) == 3
        assert [r.action_button.text() for r in rows] == [
            "Review",
            "Mark now",
            "Back up",
        ]
    finally:
        page.close()
        page.deleteLater()


def test_main_window_home_navigation_and_refresh(isolated_home_env, monkeypatch, qapp):
    settings_service.save_setting("appearance", "light")
    window = MyDesk()
    try:
        assert window.pages.currentIndex() == 0
        assert isinstance(window.pages.widget(0), HomePage)

        # Open Tuition & Open Finance buttons switch router pages
        window.home_page.tuition_card.primary_button.click()
        assert window.pages.currentIndex() == 1

        window.home_page.finance_card.primary_button.click()
        assert window.pages.currentIndex() == 2

        # Add a student + transaction behind the scenes, then switch back to Home
        student_service.register_student(
            "Meera", "9", "DPS", ["Math"], "9000000011", 1800, date.today().isoformat()
        )
        acc = account_service.create_account("Bank", "bank", 10000)
        transaction_service.create_transaction(
            "income", 5000, "Tuition", acc, date.today().isoformat()
        )

        window.navigate(0)
        qapp.processEvents()

        assert window.pages.currentIndex() == 0
        assert window.home_page.tuition_card.stat_cards[0].value_widget.text() == "₹1,800"
        assert window.home_page.finance_card.stat_cards[0].value_widget.text() == "₹5,000"

        # QuickActionBar has 4 buttons in exact order; ModuleCards keep only primary buttons
        assert not hasattr(window.home_page.tuition_card, "secondary_button")
        assert not hasattr(window.home_page.finance_card, "secondary_button")
        quick_buttons = window.home_page.quick_action_bar.buttons
        assert [btn.text() for btn in quick_buttons] == [
            "+ Add student",
            "+ Record payment",
            "+ Mark attendance",
            "+ Add transaction",
        ]
        assert quick_buttons[0].objectName() == "primaryButton"
        assert all(btn.objectName() == "secondaryButton" for btn in quick_buttons[1:])

        opened_dialogs = []
        refresh_calls = []
        original_refresh = window.home_page.refresh
        window.home_page.refresh = lambda: (refresh_calls.append(True), original_refresh())[1]

        monkeypatch.setattr(
            "app.main.TransactionDialog.exec",
            lambda self: (opened_dialogs.append("transaction"), 1)[1],
        )

        # + Add student (navigates to Add student page -> Back returns & refreshes Home)
        quick_buttons[0].click()
        assert window.pages.currentIndex() == window.add_student_page_index
        assert window.nav_buttons[window.students_page_index].property("active") is True
        assert window.nav_buttons[0].property("active") is False

        window.student_form_page.page_header.back_button.click()
        qapp.processEvents()
        assert window.pages.currentIndex() == 0
        assert window.nav_buttons[0].property("active") is True
        assert window.nav_buttons[window.students_page_index].property("active") is False
        assert len(refresh_calls) == 1

        # + Record payment (navigates to Fees page -> Back returns & refreshes Home)
        quick_buttons[1].click()
        assert window.pages.currentIndex() == window.fees_page_index
        assert window.nav_buttons[window.fees_page_index].property("active") is True
        assert window.nav_buttons[0].property("active") is False

        window.payment_dashboard.page_header.back_button.click()
        qapp.processEvents()
        assert window.pages.currentIndex() == 0
        assert window.nav_buttons[0].property("active") is True
        assert window.nav_buttons[window.fees_page_index].property("active") is False
        assert len(refresh_calls) == 2

        # + Mark attendance (navigates to Attendance page -> Back returns & refreshes Home)
        quick_buttons[2].click()
        assert window.pages.currentIndex() == window.attendance_page_index
        assert window.nav_buttons[window.attendance_page_index].property("active") is True
        assert window.nav_buttons[0].property("active") is False

        window.attendance_screen.page_header.back_button.click()
        qapp.processEvents()
        assert window.pages.currentIndex() == 0
        assert window.nav_buttons[0].property("active") is True
        assert window.nav_buttons[window.attendance_page_index].property("active") is False
        assert len(refresh_calls) == 3

        # + Add transaction (dialog -> refreshes Home)
        quick_buttons[3].click()

        assert opened_dialogs == ["transaction"]
        assert len(refresh_calls) == 4

        # Check Light and Dark at 1280x720 and 1920x1080
        window.show()
        for size in ((1280, 720), (1920, 1080)):
            window.resize(*size)
            for mode in ("light", "dark"):
                apply_theme(mode, persist=False)
                qapp.processEvents()
                heights = {btn.height() for btn in quick_buttons}
                assert len(heights) == 1
                assert len({btn.y() for btn in quick_buttons}) == 1
                assert quick_buttons[-1].geometry().right() <= window.home_page.quick_action_bar.width()
                tuition_rect = window.home_page.tuition_card.geometry()
                finance_rect = window.home_page.finance_card.geometry()
                assert not tuition_rect.intersects(finance_rect)
                assert window.home_page.attention_panel.width() > 0
                assert window.home_page.week_panel.width() > 0
    finally:
        window.close()
        window.deleteLater()
        qapp.processEvents()
