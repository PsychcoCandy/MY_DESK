"""Tests for PageHeader, router history, and the Fees page (PaymentDashboard)."""

from __future__ import annotations

from datetime import date
import re

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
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
from app.modules.tuition import payment_service, student_service
from app.modules.tuition.payment_dashboard import (
    PaymentDashboard,
    RecordPaymentDialog,
)
from app.ui import theme as theme_module
from app.ui.components import PageHeader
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
def isolated_fees_env(tmp_path, monkeypatch, qapp):
    database_path = tmp_path / "test_fees.db"
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DATABASE_PATH", database_path)
    db.initialize_database()
    settings_service.initialize_settings()

    original_manager = theme_module._theme_manager
    theme_module._theme_manager = ThemeManager()
    yield tmp_path
    theme_module._theme_manager = original_manager


def _seed_sample_fee_data():
    today_iso = date.today().isoformat()
    current_month = date.today().strftime("%Y-%m")

    s1 = student_service.register_student(
        "Aarav", "9", "DPS", ["Math"], "9000000101", 1500, today_iso
    )
    s2 = student_service.register_student(
        "Diya", "10", "KV", ["Science"], "9000000102", 2000, today_iso
    )
    s3 = student_service.register_student(
        "Kabir", "8", "CMS", ["English"], "9000000103", 1000, today_iso
    )
    student_service.set_student_active_status(s3, False)

    payment_service.generate_monthly_dues(current_month)
    # Aarav: 1500 due, 500 paid -> Partial (1000 outstanding)
    payment_service.record_payment(s1, 500, today_iso)
    # Diya: 2000 due, 2500 paid -> Paid with 500 advance
    payment_service.record_payment(s2, 2500, today_iso)
    # Kabir: inactive, 0 dues -> No dues
    return s1, s2, s3


def test_page_header_component_behavior_and_theme(isolated_fees_env, qapp):
    apply_theme("light", persist=False)
    clicks = []
    actions_triggered = []

    header = PageHeader(
        title="Fees",
        subtitle="Track student fee dues and payments.",
        actions=[
            ("Export", lambda: actions_triggered.append("export"), False),
            ("+ Record payment", lambda: actions_triggered.append("record"), True),
        ],
    )
    header.back_clicked.connect(lambda: clicks.append("back"))

    try:
        assert header.title_label.text() == "Fees"
        assert LIGHT_THEME.font_serif in header.title_label.styleSheet()
        assert LIGHT_THEME.text_primary in header.title_label.styleSheet()
        assert header.subtitle_label.text() == "Track student fee dues and payments."
        assert not header.subtitle_label.isHidden()

        assert header.back_button.text() == "Back"
        assert not header.back_button.icon().isNull()
        assert not header.back_button.isHidden()

        assert len(header.action_buttons) == 2
        assert header.action_buttons[0].objectName() == "secondaryButton"
        assert header.action_buttons[1].objectName() == "primaryButton"

        header.back_button.click()
        header.action_buttons[0].click()
        header.action_buttons[1].click()
        assert clicks == ["back"]
        assert actions_triggered == ["export", "record"]

        # Optional subtitle & back button visibility
        header.set_subtitle(None)
        assert header.subtitle_label.isHidden()
        header.set_subtitle("Updated subtitle")
        assert not header.subtitle_label.isHidden()
        header.set_back_visible(False)
        assert header.back_button.isHidden()

        # Theme switch updates typography color and icon
        apply_theme("dark", persist=False)
        assert DARK_THEME.text_primary in header.title_label.styleSheet()
        assert DARK_THEME.text_muted in header.subtitle_label.styleSheet()
        assert not header.back_button.icon().isNull()
    finally:
        header.close()
        header.deleteLater()
        qapp.processEvents()


def test_fees_page_is_fixed_themed_widget_with_accurate_data_and_filters(
    isolated_fees_env, monkeypatch, qapp
):
    s1, s2, _s3 = _seed_sample_fee_data()
    apply_theme("light", persist=False)

    page = PaymentDashboard()
    try:
        assert isinstance(page, QWidget)
        assert not isinstance(page, QDialog)

        # Fixed layout: no drag or interactive resize handles on table
        assert not page.payment_table.dragEnabled()
        header = page.payment_table.horizontalHeader()
        assert not header.sectionsMovable()
        for col in range(page.payment_table.columnCount()):
            assert header.sectionResizeMode(col) != QHeaderView.ResizeMode.Interactive

        # Calculations match payment_service.get_payment_dashboard_data()
        summaries = payment_service.get_payment_dashboard_data()
        expected_net = sum(item["net_dues"] for item in summaries)
        expected_collected = sum(item["total_received"] for item in summaries)
        expected_outstanding = sum(item["outstanding"] for item in summaries)
        expected_advance = sum(item["advance_balance"] for item in summaries)

        assert expected_net == 3500
        assert expected_collected == 3000
        assert expected_outstanding == 1000
        assert expected_advance == 500

        card_values = {
            title.text(): value.text()
            for _card, title, value, _token in page._summary_cards
        }
        assert card_values == {
            "Net Fees": format_inr(expected_net),
            "Collected": format_inr(expected_collected),
            "Outstanding": format_inr(expected_outstanding),
            "Advance": format_inr(expected_advance),
        }

        # Table rows and filters
        assert page.payment_table.rowCount() == 3
        assert page.count_label.text() == "3 of 3 students"

        page.status_filter.setCurrentText("Partial")
        assert page.payment_table.rowCount() == 1
        assert page.payment_table.item(0, 0).text() == "Aarav"
        assert page.payment_table.item(0, 0).data(Qt.ItemDataRole.UserRole) == s1

        page.status_filter.setCurrentText("All")
        page.search_input.setText("diya")
        assert page.payment_table.rowCount() == 1
        assert page.payment_table.item(0, 0).data(Qt.ItemDataRole.UserRole) == s2

        page.search_input.clear()
        assert page.payment_table.rowCount() == 3

        # No hard-coded colors outside active theme tokens
        for theme_mode, tokens in (("light", LIGHT_THEME), ("dark", DARK_THEME)):
            apply_theme(theme_mode, persist=False)
            allowed_hex = {
                value.upper()
                for value in tokens.to_dict().values()
                if isinstance(value, str) and value.startswith("#")
            }
            for card, _title, _value, _token in page._summary_cards:
                found = {c.upper() for c in HEX_RE.findall(card.styleSheet())}
                assert found <= allowed_hex
            table_hex = {
                c.upper() for c in HEX_RE.findall(page.payment_table.styleSheet())
            }
            assert table_hex <= allowed_hex

        # Double-clicking row opens StudentProfile and refreshes Fees
        opened_profiles = []

        class DummyProfile:
            def __init__(self, student_id, parent=None):
                opened_profiles.append(student_id)

            def exec(self):
                payment_service.record_payment(s1, 500, date.today().isoformat())
                return 1

        monkeypatch.setattr(
            "app.modules.tuition.payment_dashboard.StudentProfile",
            DummyProfile,
        )
        page.open_student_profile(0, 0)
        assert opened_profiles == [s1]
        assert page._summary_cards[1][2].text() == format_inr(3500)
        assert page._summary_cards[2][2].text() == format_inr(500)
    finally:
        page.close()
        page.deleteLater()
        qapp.processEvents()


def test_record_payment_dialog_uses_payment_service_and_refreshes_page(
    isolated_fees_env, monkeypatch, qapp
):
    s1, _s2, _s3 = _seed_sample_fee_data()
    apply_theme("light", persist=False)
    monkeypatch.setattr(QMessageBox, "information", lambda *args, **kwargs: None)

    page = PaymentDashboard()
    try:
        dialog = RecordPaymentDialog(page.summaries, selected_student_id=s1, parent=page)
        try:
            assert dialog.student_combo.currentData() == s1
            assert isinstance(dialog.amount_input, QLineEdit)
            assert dialog.amount_input.text() == ""
            assert dialog.amount_input.placeholderText() == "Amount in ₹"
            assert dialog.balance_hint.text() == "Outstanding: ₹1,000"
            dialog.amount_input.setFocus()
            QTest.keyClicks(dialog.amount_input, "1000")
            assert dialog.amount_input.text() == "1000"
            dialog.notes_input.setText("January installment")
            dialog.save_payment()
        finally:
            dialog.close()
            dialog.deleteLater()

        page.refresh()
        assert page._summary_cards[1][2].text() == format_inr(4000)
        assert page._summary_cards[2][2].text() == format_inr(0)
    finally:
        page.close()
        page.deleteLater()
        qapp.processEvents()


def test_router_navigation_history_sidebar_active_state_and_auto_refresh(
    isolated_fees_env, qapp
):
    settings_service.save_setting("appearance", "light")
    window = MyDesk()
    try:
        # Initial state: Home active, empty history
        assert window.current_page_index == 0
        assert window.navigation_history == []
        assert not window.can_go_back()
        assert window.nav_buttons[0].property("active") is True
        assert window.nav_buttons[window.fees_page_index].property("active") is False

        # Sidebar "Fees" button exists and goes to Fees page
        fees_nav_btn = window.nav_buttons[window.fees_page_index]
        assert fees_nav_btn.text() == "Fees"

        # Navigate Home -> Fees via sidebar
        fees_nav_btn.click()
        assert window.current_page_index == window.fees_page_index
        assert window.pages.currentIndex() == window.fees_page_index
        assert window.navigation_history == [0]
        assert fees_nav_btn.property("active") is True
        assert window.nav_buttons[0].property("active") is False

        # Clicking Fees again does not duplicate history
        fees_nav_btn.click()
        assert window.navigation_history == [0]

        # Back returns to Home and restores Home sidebar active state
        window.payment_dashboard.page_header.back_button.click()
        assert window.current_page_index == 0
        assert window.navigation_history == []
        assert window.nav_buttons[0].property("active") is True
        assert fees_nav_btn.property("active") is False

        # Seed a student while on Home, then navigate Home -> Tuition -> Fees -> Back -> Back
        today_iso = date.today().isoformat()
        sid = student_service.register_student(
            "Meera", "10", "DPS", ["Math"], "9000000201", 1200, today_iso
        )

        window.nav_buttons[1].click()  # Tuition Manager
        assert window.current_page_index == 1
        assert window.nav_buttons[1].property("active") is True

        window.open_payment_dashboard()  # From Tuition Manager card button
        assert window.current_page_index == window.fees_page_index
        assert window.navigation_history == [0, 1]
        assert fees_nav_btn.property("active") is True
        assert window.payment_dashboard._summary_cards[0][2].text() == format_inr(1200)

        # Record payment while on Fees, then Back -> Tuition, then Back -> Home (refreshes Home)
        payment_service.record_payment(sid, 1200, today_iso)
        window.payment_dashboard.page_header.back_button.click()
        assert window.current_page_index == 1
        assert window.nav_buttons[1].property("active") is True
        assert window.navigation_history == [0]

        assert window.go_back() is True
        assert window.current_page_index == 0
        assert window.nav_buttons[0].property("active") is True
        assert window.home_page.tuition_card.stat_cards[1].value_widget.text() == format_inr(1200)
        assert window.home_page.tuition_card.stat_cards[2].value_widget.text() == format_inr(0)
        assert window.go_back() is False
    finally:
        window.close()
        window.deleteLater()
        qapp.processEvents()


def test_fees_page_renders_without_clipping_in_light_and_dark(
    isolated_fees_env, qapp
):
    _seed_sample_fee_data()
    settings_service.save_setting("appearance", "light")
    window = MyDesk()
    try:
        window.show()
        window.home_page.quick_action_bar.buttons[1].click()
        assert window.pages.currentIndex() == window.fees_page_index

        fees_page = window.payment_dashboard
        header = fees_page.page_header

        for size in ((1280, 720), (1920, 1080)):
            window.resize(*size)
            for mode in ("light", "dark"):
                apply_theme(mode, persist=False)
                qapp.processEvents()

                # Header controls fit inside page without clipping or overlap
                assert header.width() <= fees_page.width()
                assert not header.back_button.isHidden()
                assert header.back_button.geometry().right() < header.title_label.geometry().left()
                assert header.action_buttons[0].geometry().right() <= header.width()

                # All 4 KPI cards sit on one row with non-overlapping positive geometry
                card_rects = [card.geometry() for card, _, _, _ in fees_page._summary_cards]
                assert all(rect.width() > 0 and rect.height() > 0 for rect in card_rects)
                assert len({rect.y() for rect in card_rects}) == 1

                # All 9 columns visible with positive width and zero horizontal overflow
                table = fees_page.payment_table
                table_header = table.horizontalHeader()
                total_col_width = sum(
                    table_header.sectionSize(col)
                    for col in range(table.columnCount())
                )
                assert all(
                    table_header.sectionSize(col) > 0
                    for col in range(table.columnCount())
                )
                assert total_col_width <= table.viewport().width() + 2
    finally:
        window.close()
        window.deleteLater()
        qapp.processEvents()
