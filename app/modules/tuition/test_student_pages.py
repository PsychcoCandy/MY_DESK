"""Tests for Students list, Add Student, Edit Student, and Student Profile pages."""

from __future__ import annotations

from datetime import date, timedelta
import re

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHeaderView,
    QMessageBox,
    QWidget,
)

from app.database import db
from app.main import MyDesk
from app.modules.settings import settings_service
from app.modules.tuition import (
    attendance_service,
    batch_service,
    payment_service,
    student_service,
)
from app.modules.tuition.record_payment_dialog import RecordPaymentDialog
from app.modules.tuition.student_directory import StudentDirectory
from app.modules.tuition.student_edit_form import StudentEditForm
from app.modules.tuition.student_form import StudentForm
from app.modules.tuition.student_profile import StudentProfile
from app.ui import theme as theme_module
from app.ui.components import AmountLineEdit
from app.ui.formatting import format_inr
from app.ui.theme import DARK_THEME, LIGHT_THEME, ThemeManager, apply_theme

HEX_RE = re.compile(r"#[0-9A-Fa-f]{6}")


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture
def isolated_students_env(tmp_path, monkeypatch, qapp):
    database_path = tmp_path / "test_students_pages.db"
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


def test_student_views_are_pages_not_dialogs_and_use_theme_tokens(
    isolated_students_env, qapp
):
    for cls in (StudentDirectory, StudentForm, StudentEditForm, StudentProfile):
        assert issubclass(cls, QWidget)
        assert not issubclass(cls, QDialog)

    batch_id = batch_service.create_batch("Morning", [0, 2, 4], start_date="2026-12-01")
    sid = student_service.register_student(
        "Aarav", "9", "DPS", ["Math"], "9000000401", 1500, "2026-12-01"
    )
    batch_service.assign_student_to_batch(sid, batch_id, "2026-12-01")

    widgets = [
        StudentDirectory(),
        StudentForm(),
        StudentEditForm(sid),
        StudentProfile(sid),
    ]
    try:
        for tokens, mode in ((LIGHT_THEME, "light"), (DARK_THEME, "dark")):
            apply_theme(mode, persist=False)
            for page in widgets:
                _assert_only_theme_colors(page, tokens)
    finally:
        for page in widgets:
            page.close()
            page.deleteLater()
        qapp.processEvents()


def test_students_list_page_filters_and_double_click(isolated_students_env, qapp):
    today_iso = date.today().isoformat()
    b1 = batch_service.create_batch("Alpha", [0, 2], start_date="2026-11-01")
    b2 = batch_service.create_batch("Beta", [1, 3], start_date="2026-11-01")

    s1 = student_service.register_student(
        "Aarav", "9", "DPS", ["Math"], "9000000411", 1500, today_iso
    )
    s2 = student_service.register_student(
        "Diya", "10", "KV", ["Science"], "9000000412", 2000, today_iso
    )
    s3 = student_service.register_student(
        "Kabir", "8", "CMS", ["English"], "9000000413", 1000, today_iso
    )
    student_service.set_student_active_status(s3, False)
    batch_service.assign_student_to_batch(s1, b1, today_iso)
    batch_service.assign_student_to_batch(s2, b2, today_iso)

    page = StudentDirectory()
    try:
        assert not page.table.dragEnabled()
        header = page.table.horizontalHeader()
        assert not header.sectionsMovable()
        for col in range(page.table.columnCount()):
            assert header.sectionResizeMode(col) != QHeaderView.ResizeMode.Interactive

        assert page.table.rowCount() == 3
        assert page.count_label.text() == "3 of 3 students"

        # Filter by batch
        alpha_idx = page.batch_filter.findData(b1)
        page.batch_filter.setCurrentIndex(alpha_idx)
        assert page.table.rowCount() == 1
        assert page.table.item(0, 0).text() == "Aarav"

        # Unassigned batch filter
        unassigned_idx = page.batch_filter.findData("__unassigned__")
        page.batch_filter.setCurrentIndex(unassigned_idx)
        assert page.table.rowCount() == 1
        assert page.table.item(0, 0).text() == "Kabir"

        # Status filter + search box
        page.batch_filter.setCurrentIndex(0)
        page.status_filter.setCurrentText("Active Students")
        assert page.table.rowCount() == 2

        page.search_input.setText("diya")
        assert page.table.rowCount() == 1
        assert page.table.item(0, 0).data(Qt.ItemDataRole.UserRole) == s2

        # Double-click emits open_student_requested and + Add student emits add_student_requested
        opened = []
        adds = []
        page.open_student_requested.connect(opened.append)
        page.add_student_requested.connect(lambda: adds.append(True))

        page.open_student_profile(0, 0)
        page.page_header.action_buttons[0].click()
        assert opened == [s2]
        assert adds == [True]
    finally:
        page.close()
        page.deleteLater()
        qapp.processEvents()


def test_student_profile_cards_actions_and_confirmation_popup(
    isolated_students_env, monkeypatch, qapp
):
    join_date = (date.today() - timedelta(days=5)).isoformat()
    att_day_1 = (date.today() - timedelta(days=2)).isoformat()
    att_day_2 = (date.today() - timedelta(days=1)).isoformat()

    batch_id = batch_service.create_batch("Evening", [0, 1, 2, 3, 4, 5, 6], start_date=join_date)
    sid = student_service.register_student(
        "Meera", "10", "DPS", ["Math", "Physics"], "9000000421", 1800, join_date
    )
    batch_service.assign_student_to_batch(sid, batch_id, join_date)
    payment_service.generate_monthly_dues(date.today().strftime("%Y-%m"))
    payment_service.record_payment(sid, 800, att_day_1, "First installment")

    attendance_service.mark_attendance(sid, att_day_1, "present")
    attendance_service.mark_attendance(sid, att_day_2, "absent")

    profile = StudentProfile(sid)
    try:
        assert profile.page_header.title_label.text() == "Meera"
        assert profile.detail_value_labels["batch"].text() == "Evening"
        assert profile.detail_value_labels["monthly_fee"].text() == format_inr(1800)
        assert profile.detail_value_labels["status"].text() == "Active"

        assert profile.fee_value_labels["total_received"].text() == format_inr(800)
        assert profile.fee_value_labels["outstanding"].text() == format_inr(1000)

        assert profile.attendance_stat_cards["percentage"].value_widget.text() == "50%"
        assert profile.attendance_stat_cards["present"].value_widget.text() == "1"
        assert profile.attendance_stat_cards["absent"].value_widget.text() == "1"
        assert profile.payment_table.rowCount() == 1

        # + Record payment uses RecordPaymentDialog popup and refreshes profile
        monkeypatch.setattr(QMessageBox, "information", lambda *args, **kwargs: None)

        class FakeRecordDialog(RecordPaymentDialog):
            def exec(self):
                assert self.student_combo.isEnabled() is False
                assert isinstance(self.amount_input, AmountLineEdit)
                self.amount_input.setFocus()
                QTest.keyClicks(self.amount_input, "1000")
                self.save_payment()
                return 1

        monkeypatch.setattr(
            "app.modules.tuition.student_profile.RecordPaymentDialog",
            FakeRecordDialog,
        )
        profile.record_button.click()
        assert profile.fee_value_labels["total_received"].text() == format_inr(1800)
        assert profile.fee_value_labels["outstanding"].text() == format_inr(0)
        assert profile.payment_table.rowCount() == 2

        # Deactivation asks confirmation popup first
        asked = []
        monkeypatch.setattr(
            QMessageBox,
            "question",
            lambda _p, title, _msg, *_a: (
                asked.append(title),
                QMessageBox.StandardButton.No,
            )[1],
        )
        profile.status_button.click()
        assert asked == ["Deactivate Student"]
        assert student_service.get_student(sid)["is_active"] == 1

        monkeypatch.setattr(
            QMessageBox,
            "question",
            lambda *_a: QMessageBox.StandardButton.Yes,
        )
        profile.status_button.click()
        assert student_service.get_student(sid)["is_active"] == 0
        assert profile.detail_value_labels["status"].text() == "Inactive"
        assert profile.status_button.text() == "Reactivate Student"
    finally:
        profile.close()
        profile.deleteLater()
        qapp.processEvents()


def test_router_navigation_flows_and_back_history_for_students_pages(
    isolated_students_env, monkeypatch, qapp
):
    monkeypatch.setattr(QMessageBox, "information", lambda *args, **kwargs: None)
    batch_id = batch_service.create_batch("Morning", [0, 2, 4], start_date="2026-11-01")
    settings_service.save_setting("appearance", "light")

    window = MyDesk()
    try:
        # 1. Home -> + Add student -> Save -> Students list (refreshed) -> Back -> Home
        window.home_page.quick_action_bar.buttons[0].click()
        assert window.pages.currentIndex() == window.add_student_page_index
        assert window.navigation_history == [0]
        assert window.nav_buttons[window.students_page_index].property("active") is True

        add_page = window.student_form_page
        assert isinstance(add_page.fee_input, AmountLineEdit)
        add_page.name_input.setText("Rohan")
        add_page.subjects_input.setText("Mathematics")
        add_page.fee_input.setFocus()
        QTest.keyClicks(add_page.fee_input, "2050")
        batch_idx = add_page.batch_combo.findData(batch_id)
        add_page.batch_combo.setCurrentIndex(batch_idx)

        sid = add_page.save_student()
        assert sid is not None
        assert window.pages.currentIndex() == window.students_page_index
        assert window.student_directory.table.rowCount() == 1
        assert window.student_directory.table.item(0, 0).text() == "Rohan"
        assert window.student_directory.table.item(0, 2).text() == "Morning"

        window.student_directory.page_header.back_button.click()
        assert window.pages.currentIndex() == 0
        assert window.nav_buttons[0].property("active") is True
        assert window.home_page.tuition_card.stat_cards[0].value_widget.text() == format_inr(2050)

        # 2. Tuition Manager -> Open Students List -> Profile -> Edit -> Save -> Profile -> Back -> Students -> Back -> Tuition
        window.nav_buttons[window.tuition_page_index].click()
        assert window.pages.currentIndex() == window.tuition_page_index

        window.open_students_list()
        assert window.pages.currentIndex() == window.students_page_index

        window.student_directory.open_student_profile(0, 0)
        assert window.pages.currentIndex() == window.student_profile_page_index
        assert window.student_profile_page.page_header.title_label.text() == "Rohan"

        window.student_profile_page.edit_button.click()
        assert window.pages.currentIndex() == window.edit_student_page_index

        edit_page = window.student_edit_page
        edit_page.name_input.setText("Rohan Sharma")
        edit_page.fee_input.clear()
        edit_page.fee_input.setFocus()
        QTest.keyClicks(edit_page.fee_input, "2500")
        assert edit_page.save_changes() is True

        assert window.pages.currentIndex() == window.student_profile_page_index
        assert window.student_profile_page.page_header.title_label.text() == "Rohan Sharma"
        assert window.student_profile_page.detail_value_labels["monthly_fee"].text() == format_inr(2500)

        window.student_profile_page.page_header.back_button.click()
        assert window.pages.currentIndex() == window.students_page_index
        assert window.student_directory.table.item(0, 0).text() == "Rohan Sharma"

        window.student_directory.page_header.back_button.click()
        assert window.pages.currentIndex() == window.tuition_page_index

        # 3. Fees -> Double-click student -> Student Profile -> Back -> Fees
        window.nav_buttons[window.fees_page_index].click()
        assert window.pages.currentIndex() == window.fees_page_index
        window.payment_dashboard.open_student_profile(0, 0)
        assert window.pages.currentIndex() == window.student_profile_page_index
        assert window.nav_buttons[window.students_page_index].property("active") is True

        window.student_profile_page.page_header.back_button.click()
        assert window.pages.currentIndex() == window.fees_page_index
        assert window.nav_buttons[window.fees_page_index].property("active") is True

        # 4. Sidebar Students -> + Add student -> Cancel -> Students
        window.nav_buttons[window.students_page_index].click()
        assert window.pages.currentIndex() == window.students_page_index
        window.student_directory.page_header.action_buttons[0].click()
        assert window.pages.currentIndex() == window.add_student_page_index
        window.student_form_page.cancel_button.click()
        assert window.pages.currentIndex() == window.students_page_index
    finally:
        window.close()
        window.deleteLater()
        qapp.processEvents()


def test_all_student_pages_render_without_clipping_in_light_and_dark(
    isolated_students_env, qapp
):
    today_iso = date.today().isoformat()
    batch_id = batch_service.create_batch("Alpha", [0, 2, 4], start_date="2026-11-01")
    sid = student_service.register_student(
        "Aarav Sharma", "10", "DPS", ["Mathematics", "Science"], "9876543210", 2050, today_iso
    )
    batch_service.assign_student_to_batch(sid, batch_id, today_iso)
    payment_service.generate_monthly_dues(date.today().strftime("%Y-%m"))
    payment_service.record_payment(sid, 1000, today_iso)

    settings_service.save_setting("appearance", "light")
    window = MyDesk()
    try:
        window.show()
        window.open_students_list()
        window.open_student_profile_page(sid)
        window.open_edit_student_page(sid)
        window.open_student_form()

        page_checks = [
            (window.students_page_index, window.student_directory),
            (window.add_student_page_index, window.student_form_page),
            (window.edit_student_page_index, window.student_edit_page),
            (window.student_profile_page_index, window.student_profile_page),
        ]

        for size in ((1280, 720), (1920, 1080)):
            window.resize(*size)
            for mode in ("light", "dark"):
                apply_theme(mode, persist=False)
                for page_idx, page in page_checks:
                    window.navigate(page_idx, record_history=False)
                    qapp.processEvents()
                    header = page.page_header
                    assert header.width() <= page.width()
                    assert header.back_button.geometry().right() < header.title_label.geometry().left()
                    for btn in header.action_buttons:
                        assert btn.geometry().right() <= header.width()

                    if page is window.student_directory:
                        table = page.table
                        th = table.horizontalHeader()
                        total_w = sum(th.sectionSize(c) for c in range(table.columnCount()))
                        assert all(th.sectionSize(c) > 0 for c in range(table.columnCount()))
                        assert total_w <= table.viewport().width() + 2
    finally:
        window.close()
        window.deleteLater()
        qapp.processEvents()
