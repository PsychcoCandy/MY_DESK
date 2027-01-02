"""Tests for AmountLineEdit typing, focus replacement, and validation across screens."""

from __future__ import annotations

from datetime import date

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QMessageBox, QSpinBox

from app.database import db
from app.modules.finance import account_service, transaction_service
from app.modules.finance.account_management_dialog import AccountManagementDialog
from app.modules.finance.transaction_dialog import TransactionDialog
from app.modules.settings import settings_service
from app.modules.tuition import payment_service, student_service
from app.modules.tuition.record_payment_dialog import RecordPaymentDialog
from app.modules.tuition.student_edit_form import StudentEditForm
from app.modules.tuition.student_form import StudentForm
from app.modules.tuition.student_profile import StudentProfile
from app.ui import theme as theme_module
from app.ui.components import AmountLineEdit, parse_amount_text
from app.ui.theme import ThemeManager, apply_theme


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture
def isolated_amount_env(tmp_path, monkeypatch, qapp):
    database_path = tmp_path / "test_amounts.db"
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DATABASE_PATH", database_path)
    db.initialize_database()
    settings_service.initialize_settings()

    original_manager = theme_module._theme_manager
    theme_module._theme_manager = ThemeManager()
    apply_theme("light", persist=False)
    yield tmp_path
    theme_module._theme_manager = original_manager


def _type_fresh(widget: QLineEdit, text: str) -> None:
    widget.clear()
    widget.setFocus()
    QTest.keyClicks(widget, text)


def test_amount_line_edit_typing_and_focus_replacement(isolated_amount_env, qapp):
    field = AmountLineEdit()
    field.show()
    qapp.processEvents()
    try:
        assert isinstance(field, QLineEdit)
        assert not isinstance(field, QSpinBox)
        assert field.text() == ""
        assert field.placeholderText() == "Amount in ₹"

        # Typing 0, 10, 100, 2050, and 99.50 works without stuck leading digits
        for sample in ("0", "10", "100", "2050", "99.50"):
            _type_fresh(field, sample)
            assert field.text() == sample

        # Deleting a leading digit and typing 0 or another value works
        _type_fresh(field, "1")
        QTest.keyClick(field, Qt.Key.Key_Backspace)
        assert field.text() == ""
        QTest.keyClicks(field, "0")
        assert field.text() == "0"

        # Validator rejects letters, negative sign, currency symbol, and >2 decimals
        _type_fresh(field, "abc-99.505")
        assert field.text() == "99.50"
        QApplication.sendEvent(
            field,
            QKeyEvent(
                QEvent.Type.KeyPress,
                0,
                Qt.KeyboardModifier.NoModifier,
                "₹",
            ),
        )
        assert field.text() == "99.50"

        # Focusing a pre-filled field selects all so typing replaces it cleanly
        field.clearFocus()
        field.setText("500")
        field.setFocus()
        QTest.keyClicks(field, "2050")
        assert field.text() == "2050"

        # Mouse click into unfocused field also selects all so typing replaces text
        field.clearFocus()
        field.setText("1500")
        QTest.mouseClick(field, Qt.MouseButton.LeftButton)
        QTest.keyClicks(field, "10")
        assert field.text() == "10"
    finally:
        field.close()
        field.deleteLater()
        qapp.processEvents()


def test_parse_amount_text_rules():
    assert parse_amount_text("10") == 10
    assert parse_amount_text("100") == 100
    assert parse_amount_text("2050") == 2050
    assert parse_amount_text("100.00") == 100

    assert parse_amount_text("0", allow_zero=True) == 0
    with pytest.raises(ValueError, match="greater than 0"):
        parse_amount_text("0", allow_zero=False)

    for bad_text in ("", "   ", ".", "abc", "-5", "-0.01", "99.50"):
        with pytest.raises(ValueError):
            parse_amount_text(bad_text, allow_zero=False)

    for bad_with_zero in ("", "   ", ".", "abc", "-5", "99.50"):
        with pytest.raises(ValueError):
            parse_amount_text(bad_with_zero, allow_zero=True)


def test_record_payment_dialog_and_student_profile_amount_typing(
    isolated_amount_env, monkeypatch, qapp
):
    today_iso = date.today().isoformat()
    sid = student_service.register_student(
        "Aarav", "9", "DPS", ["Math"], "9000000301", 1500, today_iso
    )
    payment_service.generate_monthly_dues(date.today().strftime("%Y-%m"))
    summaries = payment_service.get_payment_dashboard_data()

    warnings = []
    infos = []
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        lambda _p, title, msg: warnings.append((title, msg)),
    )
    monkeypatch.setattr(
        QMessageBox,
        "information",
        lambda _p, title, msg: infos.append((title, msg)),
    )

    dialog = RecordPaymentDialog(summaries, selected_student_id=sid)
    dialog.show()
    qapp.processEvents()
    try:
        assert isinstance(dialog.amount_input, AmountLineEdit)
        assert dialog.amount_input.text() == ""
        assert dialog.amount_input.placeholderText() == "Amount in ₹"

        # Typing test samples
        for sample in ("0", "10", "100", "2050", "99.50"):
            _type_fresh(dialog.amount_input, sample)
            assert dialog.amount_input.text() == sample

        # Invalid save cases never persist
        for invalid in ("", "0", "99.50"):
            _type_fresh(dialog.amount_input, invalid)
            dialog.save_payment()
        dialog.amount_input.setText("-50")
        dialog.save_payment()
        dialog.amount_input.setText("abc")
        dialog.save_payment()

        assert len(warnings) == 5
        assert payment_service.list_student_payment_history(sid) == []

        # Valid amounts save cleanly
        for valid in ("10", "100", "2050"):
            _type_fresh(dialog.amount_input, valid)
            dialog.save_payment()

        history = payment_service.list_student_payment_history(sid)
        assert [row["amount"] for row in history] == [2050, 100, 10]
        assert len(infos) == 3
    finally:
        dialog.close()
        dialog.deleteLater()
        qapp.processEvents()

    # StudentProfile.open_payment_dialog also uses RecordPaymentDialog (no QSpinBox)
    profile = StudentProfile(sid)
    opened = []

    class CapturingRecordDialog(RecordPaymentDialog):
        def exec(self):
            opened.append(
                (
                    self.student_combo.isEnabled(),
                    self.amount_input.text(),
                    self.amount_input.placeholderText(),
                )
            )
            _type_fresh(self.amount_input, "500")
            self.save_payment()
            return 1

    monkeypatch.setattr(
        "app.modules.tuition.student_profile.RecordPaymentDialog",
        CapturingRecordDialog,
    )
    try:
        profile.open_payment_dialog()
        assert opened == [(False, "", "Amount in ₹")]
        assert len(payment_service.list_student_payment_history(sid)) == 4
    finally:
        profile.close()
        profile.deleteLater()
        qapp.processEvents()


def test_student_form_and_edit_form_fee_typing_and_validation(
    isolated_amount_env, monkeypatch, qapp
):
    warnings = []
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        lambda _p, title, msg: warnings.append((title, msg)),
    )
    monkeypatch.setattr(QMessageBox, "information", lambda *args, **kwargs: None)

    form = StudentForm()
    form.show()
    qapp.processEvents()
    try:
        assert isinstance(form.fee_input, AmountLineEdit)
        assert form.fee_input.text() == ""
        assert form.fee_input.placeholderText() == "Amount in ₹"

        form.name_input.setText("Riya")
        form.subjects_input.setText("Math")

        for sample in ("0", "10", "100", "2050", "99.50"):
            _type_fresh(form.fee_input, sample)
            assert form.fee_input.text() == sample

        # Empty, decimal, negative, and non-numeric fail without saving
        _type_fresh(form.fee_input, "")
        form.save_student()
        _type_fresh(form.fee_input, "99.50")
        form.save_student()
        form.fee_input.setText("-100")
        form.save_student()
        form.fee_input.setText("xyz")
        form.save_student()
        assert len(warnings) == 4
        assert student_service.list_students() == []

        # 0 fee is allowed in StudentForm just like before
        _type_fresh(form.fee_input, "0")
        form.save_student()
        students = student_service.list_students()
        assert len(students) == 1
        assert students[0]["monthly_fee"] == 0
        sid = students[0]["id"]
    finally:
        form.close()
        form.deleteLater()
        qapp.processEvents()

    # StudentEditForm: typing replaces pre-filled value and enforces >= 0 integer rule
    warnings.clear()
    edit_form = StudentEditForm(sid)
    edit_form.show()
    qapp.processEvents()
    try:
        assert isinstance(edit_form.fee_input, AmountLineEdit)
        assert edit_form.fee_input.text() == "0"

        for sample in ("10", "100", "2050", "99.50", "0"):
            edit_form.fee_input.clearFocus()
            edit_form.fee_input.setFocus()
            QTest.keyClicks(edit_form.fee_input, sample)
            assert edit_form.fee_input.text() == sample

        _type_fresh(edit_form.fee_input, "99.50")
        edit_form.save_changes()
        _type_fresh(edit_form.fee_input, "")
        edit_form.save_changes()
        assert len(warnings) == 2

        _type_fresh(edit_form.fee_input, "2050")
        edit_form.save_changes()
        assert student_service.get_student(sid)["monthly_fee"] == 2050
    finally:
        edit_form.close()
        edit_form.deleteLater()
        qapp.processEvents()


def test_transaction_and_account_dialogs_amount_typing_and_validation(
    isolated_amount_env, monkeypatch, qapp
):
    warnings = []
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        lambda _p, title, msg: warnings.append((title, msg)),
    )
    monkeypatch.setattr(QMessageBox, "information", lambda *args, **kwargs: None)

    # AccountManagementDialog: opening balance allows 0, rejects empty/decimal/negative
    acc_dialog = AccountManagementDialog()
    acc_dialog.show()
    qapp.processEvents()
    try:
        assert isinstance(acc_dialog.opening_balance_input, AmountLineEdit)
        assert acc_dialog.opening_balance_input.text() == ""
        assert acc_dialog.opening_balance_input.placeholderText() == "Amount in ₹"

        acc_dialog.account_name_input.setText("Cash Wallet")
        for sample in ("0", "10", "100", "2050", "99.50"):
            _type_fresh(acc_dialog.opening_balance_input, sample)
            assert acc_dialog.opening_balance_input.text() == sample

        _type_fresh(acc_dialog.opening_balance_input, "")
        acc_dialog.create_account()
        _type_fresh(acc_dialog.opening_balance_input, "99.50")
        acc_dialog.create_account()
        acc_dialog.opening_balance_input.setText("-5")
        acc_dialog.create_account()
        assert len(warnings) == 3
        assert account_service.get_accounts() == []

        # 0 opening balance succeeds
        _type_fresh(acc_dialog.opening_balance_input, "0")
        acc_dialog.create_account()
        accounts = account_service.get_accounts()
        assert len(accounts) == 1
        assert accounts[0]["opening_balance"] == 0

        # Edit existing account and replace opening balance by typing
        acc_dialog.accounts_table.selectRow(0)
        acc_dialog.edit_account()
        acc_dialog.opening_balance_input.clearFocus()
        acc_dialog.opening_balance_input.setFocus()
        QTest.keyClicks(acc_dialog.opening_balance_input, "2050")
        assert acc_dialog.opening_balance_input.text() == "2050"
        acc_dialog.update_account()
        assert account_service.get_accounts()[0]["opening_balance"] == 2050
    finally:
        acc_dialog.close()
        acc_dialog.deleteLater()
        qapp.processEvents()

    # TransactionDialog: rejects 0, empty, decimal, negative; accepts positive integers
    warnings.clear()
    txn_dialog = TransactionDialog()
    txn_dialog.show()
    qapp.processEvents()
    try:
        assert isinstance(txn_dialog.amount_input, AmountLineEdit)
        assert txn_dialog.amount_input.text() == ""
        assert txn_dialog.amount_input.placeholderText() == "Amount in ₹"

        for sample in ("0", "10", "100", "2050", "99.50"):
            _type_fresh(txn_dialog.amount_input, sample)
            assert txn_dialog.amount_input.text() == sample

        for invalid in ("", "0", "99.50"):
            _type_fresh(txn_dialog.amount_input, invalid)
            txn_dialog.save_transaction()
        txn_dialog.amount_input.setText("-10")
        txn_dialog.save_transaction()
        txn_dialog.amount_input.setText("bad")
        txn_dialog.save_transaction()
        assert len(warnings) == 5
        assert transaction_service.get_transactions() == []

        _type_fresh(txn_dialog.amount_input, "2050")
        txn_dialog.save_transaction()
        txns = transaction_service.get_transactions()
        assert len(txns) == 1
        assert txns[0]["amount"] == 2050
    finally:
        txn_dialog.close()
        txn_dialog.deleteLater()
        qapp.processEvents()
