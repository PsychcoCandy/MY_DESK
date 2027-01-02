"""Tests for Attendance and Attendance Reports router pages."""

from __future__ import annotations

from datetime import date, timedelta
import re

import pytest
from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QWidget,
)

from app.database import db
from app.main import MyDesk
from app.modules.settings import settings_service
from app.modules.tuition import (
    attendance_service,
    batch_service,
    calendar_service,
    student_service,
)
from app.modules.tuition.attendance_reports_screen import AttendanceReportsScreen
from app.modules.tuition.attendance_screen import AttendanceScreen
from app.ui import theme as theme_module
from app.ui.theme import DARK_THEME, LIGHT_THEME, ThemeManager, apply_theme

HEX_RE = re.compile(r"#[0-9A-Fa-f]{6}")


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture
def isolated_attendance_env(tmp_path, monkeypatch, qapp):
    database_path = tmp_path / "test_attendance_pages.db"
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DATABASE_PATH", database_path)
    db.initialize_database()
    settings_service.initialize_settings()

    original_manager = theme_module._theme_manager
    theme_module._theme_manager = ThemeManager()
    apply_theme("light", persist=False)
    yield tmp_path
    theme_module._theme_manager = original_manager


def _assert_only_theme_colors(widget: QWidget, tokens) -> None:
    allowed_hex = {
        value.upper()
        for value in tokens.to_dict().values()
        if isinstance(value, str) and value.startswith("#")
    }
    for child in [widget, *widget.findChildren(QWidget)]:
        qss = child.styleSheet()
        if not qss:
            continue
        found = {color.upper() for color in HEX_RE.findall(qss)}
        assert found <= allowed_hex, (
            f"Hard-coded color(s) {found - allowed_hex} in {child!r}"
        )


def _assert_fixed_table(table) -> None:
    assert not table.dragEnabled()
    header = table.horizontalHeader()
    assert not header.sectionsMovable()
    for col in range(table.columnCount()):
        assert header.sectionResizeMode(col) != QHeaderView.ResizeMode.Interactive


def test_attendance_pages_are_widgets_fixed_tables_and_theme_tokens(
    isolated_attendance_env, qapp
):
    for cls in (AttendanceScreen, AttendanceReportsScreen):
        assert issubclass(cls, QWidget)
        assert not issubclass(cls, QDialog)

    join_iso = (date.today() - timedelta(days=10)).isoformat()
    batch_id = batch_service.create_batch(
        "Morning Batch", [0, 1, 2, 3, 4, 5, 6], start_date=join_iso
    )
    sid = student_service.register_student(
        "Aarav", "9", "DPS", ["Math"], "9000000501", 1500, join_iso
    )
    batch_service.assign_student_to_batch(sid, batch_id, join_iso)

    att_page = AttendanceScreen()
    rep_page = AttendanceReportsScreen()
    try:
        _assert_fixed_table(att_page.attendance_table)
        _assert_fixed_table(rep_page.report_table)

        for tokens, mode in ((LIGHT_THEME, "light"), (DARK_THEME, "dark")):
            apply_theme(mode, persist=False)
            _assert_only_theme_colors(att_page, tokens)
            _assert_only_theme_colors(rep_page, tokens)
    finally:
        for page in (att_page, rep_page):
            page.close()
            page.deleteLater()
        qapp.processEvents()


def test_attendance_page_summary_counts_choices_and_save(
    isolated_attendance_env, monkeypatch, qapp
):
    target = date.today() - timedelta(days=1)
    join_iso = (target - timedelta(days=5)).isoformat()
    batch_id = batch_service.create_batch(
        "Alpha Batch", [0, 1, 2, 3, 4, 5, 6], start_date=join_iso
    )
    s1 = student_service.register_student(
        "Aarav", "9", "DPS", ["Math"], "9000000511", 1500, join_iso
    )
    s2 = student_service.register_student(
        "Diya", "10", "KV", ["Science"], "9000000512", 1800, join_iso
    )
    s3 = student_service.register_student(
        "Kabir", "8", "CMS", ["English"], "9000000513", 1200, join_iso
    )
    for sid in (s1, s2, s3):
        batch_service.assign_student_to_batch(sid, batch_id, join_iso)

    info_calls = []
    monkeypatch.setattr(
        QMessageBox,
        "information",
        lambda _parent, title, text: info_calls.append((title, text)),
    )

    page = AttendanceScreen()
    saved_signals = []
    page.attendance_saved.connect(lambda: saved_signals.append(True))
    try:
        page.open_for_date_and_batch(target_date=target, batch_id=batch_id)
        assert page.attendance_table.rowCount() == 3
        assert page.summary_cards["present"].value_widget.text() == "0"
        assert page.summary_cards["absent"].value_widget.text() == "0"
        assert page.summary_cards["leave"].value_widget.text() == "0"
        assert page.summary_cards["unmarked"].value_widget.text() == "3"

        # Rows ordered alphabetically: Aarav (0), Diya (1), Kabir (2)
        page.row_choice_buttons(0)["present"].click()
        page.row_choice_buttons(1)["absent"].click()
        page.row_choice_buttons(2)["leave"].click()

        notes_widget = page.attendance_table.cellWidget(2, 3)
        assert isinstance(notes_widget, QLineEdit)
        notes_widget.setText("Family function")

        assert page.summary_cards["present"].value_widget.text() == "1"
        assert page.summary_cards["absent"].value_widget.text() == "1"
        assert page.summary_cards["leave"].value_widget.text() == "1"
        assert page.summary_cards["unmarked"].value_widget.text() == "0"

        page.save_button.click()
        assert len(saved_signals) == 1
        assert info_calls and info_calls[0][0] == "Attendance Saved"

        roster = attendance_service.get_batch_attendance_roster(
            batch_id, target.isoformat()
        )
        by_name = {row["name"]: row for row in roster}
        assert by_name["Aarav"]["status"] == "present"
        assert by_name["Diya"]["status"] == "absent"
        assert by_name["Kabir"]["status"] == "leave"
        assert by_name["Kabir"]["notes"] == "Family function"
    finally:
        page.close()
        page.deleteLater()
        qapp.processEvents()


def test_attendance_page_preserves_future_date_joining_date_and_holiday_rules(
    isolated_attendance_env, monkeypatch, qapp
):
    today = date.today()
    d_early = today - timedelta(days=5)
    d_holiday = today - timedelta(days=2)
    d_leave = today - timedelta(days=3)
    d_before_b = today - timedelta(days=4)
    d_tomorrow = today + timedelta(days=1)

    batch_id = batch_service.create_batch(
        "Rules Batch",
        [0, 1, 2, 3, 4, 5, 6],
        start_date=(today - timedelta(days=10)).isoformat(),
    )
    s_early = student_service.register_student(
        "Aarav Early", "9", "DPS", ["Math"], "9000000521", 1500, d_early.isoformat()
    )
    s_late = student_service.register_student(
        "Zara Late", "10", "KV", ["Science"], "9000000522", 1500, today.isoformat()
    )
    batch_service.assign_student_to_batch(s_early, batch_id, d_early.isoformat())
    batch_service.assign_student_to_batch(s_late, batch_id, today.isoformat())

    calendar_service.create_class_cancellation(
        "holiday", d_holiday.isoformat(), d_holiday.isoformat(), reason="Festival"
    )
    calendar_service.create_class_cancellation(
        "teacher_leave", d_leave.isoformat(), d_leave.isoformat(), reason="Sick leave"
    )

    warnings = []
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        lambda _parent, title, text: warnings.append((title, text)),
    )

    page = AttendanceScreen()
    try:
        # 1. Joining date rule: Zara Late joined today, so 4 days ago only Aarav appears
        page.open_for_date_and_batch(target_date=d_before_b, batch_id=batch_id)
        names_before = [
            page.attendance_table.item(r, 0).text()
            for r in range(page.attendance_table.rowCount())
        ]
        assert names_before == ["Aarav Early"]

        # Date before any student joined shows banner and 0 rows
        page.open_for_date_and_batch(
            target_date=today - timedelta(days=8),
            batch_id=batch_id,
        )
        assert page.attendance_table.rowCount() == 0
        assert not page.status_banner.isHidden()

        # 2. Future date rule
        page.open_for_date_and_batch(target_date=d_tomorrow, batch_id=batch_id)
        assert not page.status_banner.isHidden()
        assert "future" in page.status_banner_label.text().lower()
        assert page.save_attendance() is False
        assert warnings[-1][0] == "Invalid Date"
        assert "future" in warnings[-1][1].lower()

        # 3. Holiday & teacher leave handling
        page.open_for_date_and_batch(target_date=d_holiday, batch_id=batch_id)
        assert not page.status_banner.isHidden()
        assert "holiday" in page.status_banner_label.text().lower()
        assert page.save_attendance() is False
        assert warnings[-1][0] == "Class Not Scheduled"

        page.open_for_date_and_batch(target_date=d_leave, batch_id=batch_id)
        assert not page.status_banner.isHidden()
        assert "teacher leave" in page.status_banner_label.text().lower()
        assert page.save_attendance() is False
        assert warnings[-1][0] == "Class Not Scheduled"
    finally:
        page.close()
        page.deleteLater()
        qapp.processEvents()


def test_attendance_reports_page_filters_stats_views_and_drilldown(
    isolated_attendance_env, qapp
):
    today = date.today()
    start_iso = today.replace(day=1).isoformat()
    b1 = batch_service.create_batch(
        "Morning", [0, 1, 2, 3, 4, 5, 6], start_date=start_iso
    )
    b2 = batch_service.create_batch(
        "Evening", [0, 1, 2, 3, 4, 5, 6], start_date=start_iso
    )

    s1 = student_service.register_student(
        "Aarav", "9", "DPS", ["Math"], "9000000531", 1500, start_iso
    )
    s2 = student_service.register_student(
        "Diya", "10", "KV", ["Science"], "9000000532", 1800, start_iso
    )
    batch_service.assign_student_to_batch(s1, b1, start_iso)
    batch_service.assign_student_to_batch(s2, b2, start_iso)

    attendance_service.mark_attendance(s1, today.isoformat(), "present")
    attendance_service.mark_attendance(s2, today.isoformat(), "absent")

    page = AttendanceReportsScreen()
    try:
        # Select current month explicitly
        cur_month = today.strftime("%Y-%m")
        m_idx = page.month_filter.findData(cur_month)
        if m_idx >= 0:
            page.month_filter.setCurrentIndex(m_idx)

        assert page.batch_filter.currentData() is None
        assert page.view_filter.isHidden()
        assert page.report_table.rowCount() == 2

        # Stat cards summarize all batches combined
        assert int(page.stat_cards["present"].value_widget.text()) >= 1
        assert int(page.stat_cards["absent"].value_widget.text()) >= 1

        # Double-clicking Morning row switches batch_filter to Morning
        morning_row = next(
            r
            for r in range(page.report_table.rowCount())
            if page.report_table.item(r, 0).text() == "Morning"
        )
        page._on_row_double_clicked(morning_row, 0)
        assert page.batch_filter.currentData() == b1
        assert not page.view_filter.isHidden()
        assert page.report_table.rowCount() == 1
        assert page.report_table.item(0, 0).text() == "Aarav"

        # Double-clicking student in Student Summary emits open_student_requested
        opened_students = []
        page.open_student_requested.connect(opened_students.append)
        page._on_row_double_clicked(0, 0)
        assert opened_students == [s1]

        # Switch view to Best Attendance rankings and double-click student row there too
        rankings_idx = page.view_filter.findData("best_attendance")
        assert rankings_idx >= 0
        page.view_filter.setCurrentIndex(rankings_idx)
        assert page.report_table.rowCount() == 1
        assert page.report_table.item(0, 1).text() == "Aarav"
        page._on_row_double_clicked(0, 1)
        assert opened_students == [s1, s1]
    finally:
        page.close()
        page.deleteLater()
        qapp.processEvents()


def test_attendance_router_home_preselection_sidebar_and_back_navigation(
    isolated_attendance_env, qapp
):
    today = date.today()
    join_iso = (today - timedelta(days=5)).isoformat()
    all_days = [0, 1, 2, 3, 4, 5, 6]

    b_done = batch_service.create_batch("Alpha Done", all_days, start_date=join_iso)
    b_pending = batch_service.create_batch("Beta Pending", all_days, start_date=join_iso)

    s1 = student_service.register_student(
        "Aarav", "9", "DPS", ["Math"], "9000000541", 1500, join_iso
    )
    s2 = student_service.register_student(
        "Diya", "10", "KV", ["Science"], "9000000542", 1800, join_iso
    )
    batch_service.assign_student_to_batch(s1, b_done, join_iso)
    batch_service.assign_student_to_batch(s2, b_pending, join_iso)

    # Mark Alpha Done so only Beta Pending remains unmarked today
    attendance_service.mark_attendance(s1, today.isoformat(), "present")

    settings_service.save_setting("appearance", "light")
    window = MyDesk()
    try:
        # 1. Home "Needs your attention" -> "Mark now" preselects today and Beta Pending
        mark_now_btn = None
        for i in range(window.home_page.attention_list_layout.count()):
            row_widget = window.home_page.attention_list_layout.itemAt(i).widget()
            if hasattr(row_widget, "action_button") and row_widget.action_button.text() == "Mark now":
                mark_now_btn = row_widget.action_button
                break

        assert mark_now_btn is not None
        mark_now_btn.click()
        assert window.pages.currentIndex() == window.attendance_page_index
        assert window.attendance_screen.date_edit.date() == QDate(
            today.year, today.month, today.day
        )
        assert window.attendance_screen.batch_combo.currentData() == b_pending
        assert window.nav_buttons[window.attendance_page_index].property("active") is True

        # Back from Attendance returns to Home
        window.attendance_screen.page_header.back_button.click()
        assert window.pages.currentIndex() == 0
        assert window.nav_buttons[0].property("active") is True

        # 2. Home "+ Mark attendance" preselects today + Beta Pending, then open Reports
        window.home_page.quick_action_bar.buttons[2].click()
        assert window.pages.currentIndex() == window.attendance_page_index
        assert window.attendance_screen.batch_combo.currentData() == b_pending

        # Header action opens Attendance Reports; sidebar stays highlighted on Attendance
        window.attendance_screen.page_header.action_buttons[0].click()
        assert window.pages.currentIndex() == window.attendance_reports_page_index
        assert window.nav_buttons[window.attendance_page_index].property("active") is True

        # Back returns Reports -> Attendance -> Home
        window.attendance_reports_screen.page_header.back_button.click()
        assert window.pages.currentIndex() == window.attendance_page_index
        assert window.nav_buttons[window.attendance_page_index].property("active") is True

        window.attendance_screen.page_header.back_button.click()
        assert window.pages.currentIndex() == 0

        # 3. Tuition Manager links open Attendance and Reports, Back returns to Tuition Manager
        window.nav_buttons[window.tuition_page_index].click()
        assert window.pages.currentIndex() == window.tuition_page_index

        window.open_attendance_screen()
        assert window.pages.currentIndex() == window.attendance_page_index
        assert window.nav_buttons[window.attendance_page_index].property("active") is True
        window.attendance_screen.page_header.back_button.click()
        assert window.pages.currentIndex() == window.tuition_page_index

        window.open_attendance_reports()
        assert window.pages.currentIndex() == window.attendance_reports_page_index
        assert window.nav_buttons[window.attendance_page_index].property("active") is True
        window.attendance_reports_screen.page_header.back_button.click()
        assert window.pages.currentIndex() == window.tuition_page_index
    finally:
        window.close()
        window.deleteLater()
        qapp.processEvents()


def test_attendance_pages_render_without_clipping_in_light_and_dark(
    isolated_attendance_env, qapp
):
    today = date.today()
    join_iso = (today - timedelta(days=5)).isoformat()
    batch_id = batch_service.create_batch(
        "Morning Batch", [0, 1, 2, 3, 4, 5, 6], start_date=join_iso
    )
    sid = student_service.register_student(
        "Aarav Sharma", "10", "DPS", ["Math"], "9000000551", 2000, join_iso
    )
    batch_service.assign_student_to_batch(sid, batch_id, join_iso)
    attendance_service.mark_attendance(sid, today.isoformat(), "present")

    settings_service.save_setting("appearance", "light")
    window = MyDesk()
    try:
        window.show()
        pages = [
            (window.attendance_page_index, window.attendance_screen, window.attendance_screen.attendance_table),
            (window.attendance_reports_page_index, window.attendance_reports_screen, window.attendance_reports_screen.report_table),
        ]
        for size in ((1280, 720), (1920, 1080)):
            window.resize(*size)
            for mode in ("light", "dark"):
                apply_theme(mode, persist=False)
                for page_idx, page, table in pages:
                    window.navigate(page_idx, record_history=False)
                    qapp.processEvents()

                    header = page.page_header
                    assert header.width() <= page.width()
                    assert header.back_button.geometry().right() < header.title_label.geometry().left()
                    for btn in header.action_buttons:
                        assert btn.geometry().right() <= header.width()

                    th = table.horizontalHeader()
                    total_w = sum(th.sectionSize(c) for c in range(table.columnCount()))
                    assert all(th.sectionSize(c) > 0 for c in range(table.columnCount()))
                    assert total_w <= table.viewport().width() + 2
    finally:
        window.close()
        window.deleteLater()
        qapp.processEvents()
