import pytest

from app.database import db
from app.modules.finance import account_service


@pytest.fixture
def finance_database(tmp_path, monkeypatch):
    database_path = tmp_path / "test_finance.db"

    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DATABASE_PATH", database_path)

    db.initialize_database()


def test_create_cash_account(finance_database):
    account_id = account_service.create_account(
        "My Cash",
        "cash",
        5000,
    )

    assert account_id is not None

    accounts = account_service.get_accounts()

    assert len(accounts) == 1
    assert accounts[0]["account_name"] == "My Cash"
    assert accounts[0]["account_type"] == "cash"
    assert accounts[0]["opening_balance"] == 5000

def test_create_account_rejects_invalid_data(finance_database):
    with pytest.raises(ValueError):
        account_service.create_account(
            "",
            "cash",
            5000,
        )

    with pytest.raises(ValueError):
        account_service.create_account(
            "Invalid Account",
            "crypto",
            5000,
        )

    with pytest.raises(ValueError):
        account_service.create_account(
            "Invalid Balance",
            "cash",
            -100,
        )

    assert account_service.get_accounts() == []

def test_get_accounts_active_only(finance_database):
    cash_id = account_service.create_account(
        "My Cash",
        "cash",
        5000,
    )

    bank_id = account_service.create_account(
        "My Bank",
        "bank",
        10000,
    )

    account_service.set_account_active(cash_id, False)

    all_accounts = account_service.get_accounts()
    active_accounts = account_service.get_accounts(active_only=True)

    assert len(all_accounts) == 2
    assert len(active_accounts) == 1
    assert active_accounts[0]["id"] == bank_id

def test_update_account(finance_database):
    account_id = account_service.create_account(
        "Old Name",
        "cash",
        1000,
    )

    updated = account_service.update_account(
        account_id,
        "New Name",
        "bank",
        5000,
    )

    assert updated is True

    account = account_service.get_accounts()[0]

    assert account["account_name"] == "New Name"
    assert account["account_type"] == "bank"
    assert account["opening_balance"] == 5000

def test_set_account_active(finance_database):
    account_id = account_service.create_account(
        "My Cash",
        "cash",
        5000,
    )

    result = account_service.set_account_active(
        account_id,
        False,
    )

    assert result is True
    assert account_service.get_accounts(active_only=True) == []

    result = account_service.set_account_active(
        account_id,
        True,
    )

    assert result is True
    assert len(account_service.get_accounts(active_only=True)) == 1

def test_get_account_balance_returns_opening_balance(finance_database):
    account_id = account_service.create_account(
        "My Cash",
        "cash",
        7500,
    )

    balance = account_service.get_account_balance(account_id)

    assert balance == 7500

def test_get_account_balance_includes_income_and_expenses(finance_database):
    account_id = account_service.create_account(
        "My Cash",
        "cash",
        5000,
    )

    with db.get_connection() as connection:
        connection.execute(
            """
            INSERT INTO finance_transactions (
                transaction_type,
                amount,
                category,
                transaction_date,
                account_id
            )
            VALUES ('income', 2000, 'Job', '2026-12-22', ?)
            """,
            (account_id,),
        )

        connection.execute(
            """
            INSERT INTO finance_transactions (
                transaction_type,
                amount,
                category,
                transaction_date,
                account_id
            )
            VALUES ('expense', 500, 'Food', '2026-12-22', ?)
            """,
            (account_id,),
        )

    assert account_service.get_account_balance(account_id) == 6500

def test_get_account_balance_includes_transfers(finance_database):
    cash_id = account_service.create_account(
        "Cash",
        "cash",
        5000,
    )

    bank_id = account_service.create_account(
        "Bank",
        "bank",
        10000,
    )

    with db.get_connection() as connection:
        connection.execute(
            """
            INSERT INTO finance_account_transfers (
                from_account_id,
                to_account_id,
                amount,
                transfer_date
            )
            VALUES (?, ?, 3000, '2026-12-22')
            """,
            (cash_id, bank_id),
        )

    assert account_service.get_account_balance(cash_id) == 2000
    assert account_service.get_account_balance(bank_id) == 13000

def test_get_account_balance_includes_investments(finance_database):
    account_id = account_service.create_account(
        "My Bank",
        "bank",
        20000,
    )

    with db.get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO finance_investments (
                investment_type,
                investment_name
            )
            VALUES ('stocks', 'Test Stock')
            """
        )

        investment_id = cursor.lastrowid

        connection.execute(
            """
            INSERT INTO finance_investment_transactions (
                investment_id,
                account_id,
                transaction_type,
                quantity,
                amount,
                transaction_date
            )
            VALUES (?, ?, 'purchase', 10, 5000, '2026-12-22')
            """,
            (investment_id, account_id),
        )

        connection.execute(
            """
            INSERT INTO finance_investment_transactions (
                investment_id,
                account_id,
                transaction_type,
                quantity,
                amount,
                realized_profit_loss,
                transaction_date
            )
            VALUES (?, ?, 'sale', 5, 3000, 500, '2026-12-22')
            """,
            (investment_id, account_id),
        )

    assert account_service.get_account_balance(account_id) == 18000

def test_get_account_balance_ignores_deleted_transactions(finance_database):
    account_id = account_service.create_account(
        "My Cash",
        "cash",
        5000,
    )

    with db.get_connection() as connection:
        connection.execute(
            """
            INSERT INTO finance_transactions (
                transaction_type,
                amount,
                category,
                transaction_date,
                account_id,
                is_deleted
            )
            VALUES ('income', 2000, 'Job', '2026-12-22', ?, 1)
            """,
            (account_id,),
        )

    assert account_service.get_account_balance(account_id) == 5000

def test_get_account_balance_ignores_deleted_transfers(finance_database):
    cash_id = account_service.create_account(
        "Cash",
        "cash",
        5000,
    )

    bank_id = account_service.create_account(
        "Bank",
        "bank",
        10000,
    )

    with db.get_connection() as connection:
        connection.execute(
            """
            INSERT INTO finance_account_transfers (
                from_account_id,
                to_account_id,
                amount,
                transfer_date,
                is_deleted
            )
            VALUES (?, ?, 3000, '2026-12-22', 1)
            """,
            (cash_id, bank_id),
        )

    assert account_service.get_account_balance(cash_id) == 5000
    assert account_service.get_account_balance(bank_id) == 10000

def test_get_account_balance_ignores_deleted_investments(finance_database):
    account_id = account_service.create_account(
        "My Bank",
        "bank",
        20000,
    )

    with db.get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO finance_investments (
                investment_type,
                investment_name
            )
            VALUES ('stocks', 'Test Stock')
            """
        )

        investment_id = cursor.lastrowid

        connection.execute(
            """
            INSERT INTO finance_investment_transactions (
                investment_id,
                account_id,
                transaction_type,
                quantity,
                amount,
                transaction_date,
                is_deleted
            )
            VALUES (?, ?, 'purchase', 10, 5000, '2026-12-22', 1)
            """,
            (investment_id, account_id),
        )

    assert account_service.get_account_balance(account_id) == 20000

def test_get_account_balance_returns_none_for_missing_account(finance_database):
    balance = account_service.get_account_balance(9999)

    assert balance is None

def test_get_account_balance_includes_inactive_account(finance_database):
    account_id = account_service.create_account(
        "Old Bank",
        "bank",
        12000,
    )

    account_service.set_account_active(account_id, False)

    assert account_service.get_account_balance(account_id) == 12000

def test_get_total_available_balance(finance_database):
    cash_id = account_service.create_account(
        "Cash",
        "cash",
        5000,
    )

    bank_id = account_service.create_account(
        "Bank",
        "bank",
        15000,
    )

    account_service.set_account_active(cash_id, False)

    assert account_service.get_total_available_balance() == 20000

def test_get_total_available_balance_returns_zero_without_accounts(
    finance_database,
):
    assert account_service.get_total_available_balance() == 0

def test_update_account_rejects_invalid_data(finance_database):
    account_id = account_service.create_account(
        "My Cash",
        "cash",
        5000,
    )

    with pytest.raises(ValueError):
        account_service.update_account(
            account_id,
            "",
            "cash",
            5000,
        )

    with pytest.raises(ValueError):
        account_service.update_account(
            account_id,
            "My Cash",
            "crypto",
            5000,
        )

    with pytest.raises(ValueError):
        account_service.update_account(
            account_id,
            "My Cash",
            "cash",
            -100,
        )

    account = account_service.get_accounts()[0]

    assert account["account_name"] == "My Cash"
    assert account["account_type"] == "cash"
    assert account["opening_balance"] == 5000

def test_set_account_active_rejects_invalid_value(finance_database):
    account_id = account_service.create_account(
        "My Cash",
        "cash",
        5000,
    )

    with pytest.raises(ValueError):
        account_service.set_account_active(account_id, 1)

    with pytest.raises(ValueError):
        account_service.set_account_active(account_id, "yes")

    assert account_service.get_accounts()[0]["is_active"] == 1

def test_update_account_returns_false_for_missing_account(finance_database):
    result = account_service.update_account(
        9999,
        "Unknown Account",
        "cash",
        5000,
    )

    assert result is False

def test_set_account_active_returns_false_for_missing_account(
    finance_database,
):
    result = account_service.set_account_active(9999, False)

    assert result is False

def test_get_account_balance_updates_after_opening_balance_edit(
    finance_database,
):
    account_id = account_service.create_account(
        "My Cash",
        "cash",
        5000,
    )

    account_service.update_account(
        account_id,
        "My Cash",
        "cash",
        8000,
    )

    assert account_service.get_account_balance(account_id) == 8000

def test_total_available_balance_unchanged_after_transfer(finance_database):
    cash_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    bank_id = account_service.create_account(
        "Bank",
        "bank",
        20000,
    )

    with db.get_connection() as connection:
        connection.execute(
            """
            INSERT INTO finance_account_transfers (
                from_account_id,
                to_account_id,
                amount,
                transfer_date
            )
            VALUES (?, ?, 5000, '2026-12-22')
            """,
            (cash_id, bank_id),
        )

    assert account_service.get_total_available_balance() == 30000

def test_total_available_balance_decreases_after_investment_purchase(
    finance_database,
):
    account_id = account_service.create_account(
        "My Bank",
        "bank",
        20000,
    )

    with db.get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO finance_investments (
                investment_type,
                investment_name
            )
            VALUES ('stocks', 'Test Stock')
            """
        )

        investment_id = cursor.lastrowid

        connection.execute(
            """
            INSERT INTO finance_investment_transactions (
                investment_id,
                account_id,
                transaction_type,
                quantity,
                amount,
                transaction_date
            )
            VALUES (?, ?, 'purchase', 10, 5000, '2026-12-22')
            """,
            (investment_id, account_id),
        )

    assert account_service.get_total_available_balance() == 15000

def test_total_available_balance_increases_after_investment_sale(
    finance_database,
):
    account_id = account_service.create_account(
        "My Bank",
        "bank",
        15000,
    )

    with db.get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO finance_investments (
                investment_type,
                investment_name
            )
            VALUES ('stocks', 'Test Stock')
            """
        )

        investment_id = cursor.lastrowid

        connection.execute(
            """
            INSERT INTO finance_investment_transactions (
                investment_id,
                account_id,
                transaction_type,
                quantity,
                amount,
                realized_profit_loss,
                transaction_date
            )
            VALUES (?, ?, 'sale', 5, 6000, 1000, '2026-12-22')
            """,
            (investment_id, account_id),
        )

    assert account_service.get_total_available_balance() == 21000

def test_create_account_rejects_non_string_name(finance_database):
    with pytest.raises(ValueError):
        account_service.create_account(
            None,
            "cash",
            5000,
        )

    with pytest.raises(ValueError):
        account_service.create_account(
            123,
            "cash",
            5000,
        )

    assert account_service.get_accounts() == []

def test_update_account_rejects_non_string_name(finance_database):
    account_id = account_service.create_account(
        "My Cash",
        "cash",
        5000,
    )

    with pytest.raises(ValueError):
        account_service.update_account(
            account_id,
            None,
            "cash",
            5000,
        )

    with pytest.raises(ValueError):
        account_service.update_account(
            account_id,
            123,
            "cash",
            5000,
        )

    account = account_service.get_accounts()[0]

    assert account["account_name"] == "My Cash"

def test_create_account_rejects_invalid_balance_types(finance_database):
    with pytest.raises(ValueError):
        account_service.create_account(
            "Decimal Account",
            "cash",
            500.50,
        )

    with pytest.raises(ValueError):
        account_service.create_account(
            "Boolean Account",
            "cash",
            True,
        )

    assert account_service.get_accounts() == []

def test_update_account_rejects_invalid_balance_types(finance_database):
    account_id = account_service.create_account(
        "My Cash",
        "cash",
        5000,
    )

    with pytest.raises(ValueError):
        account_service.update_account(
            account_id,
            "My Cash",
            "cash",
            500.50,
        )

    with pytest.raises(ValueError):
        account_service.update_account(
            account_id,
            "My Cash",
            "cash",
            True,
        )

    assert account_service.get_account_balance(account_id) == 5000

def test_create_account_trims_account_name(finance_database):
    account_id = account_service.create_account(
        "  My Cash  ",
        "cash",
        5000,
    )

    account = account_service.get_accounts()[0]

    assert account["id"] == account_id
    assert account["account_name"] == "My Cash"

def test_update_account_trims_account_name(finance_database):
    account_id = account_service.create_account(
        "My Cash",
        "cash",
        5000,
    )

    account_service.update_account(
        account_id,
        "  Updated Cash  ",
        "cash",
        5000,
    )

    account = account_service.get_accounts()[0]

    assert account["account_name"] == "Updated Cash"

def test_account_balance_unchanged_after_reactivation(finance_database):
    account_id = account_service.create_account(
        "My Bank",
        "bank",
        12000,
    )

    account_service.set_account_active(account_id, False)

    inactive_balance = account_service.get_account_balance(account_id)

    account_service.set_account_active(account_id, True)

    active_balance = account_service.get_account_balance(account_id)

    assert inactive_balance == 12000
    assert active_balance == 12000

def test_get_total_available_balance_includes_cash_and_bank(
    finance_database,
):
    account_service.create_account(
        "Wallet",
        "cash",
        3000,
    )

    account_service.create_account(
        "Savings Bank",
        "bank",
        25000,
    )

    account_service.create_account(
        "Emergency Cash",
        "cash",
        2000,
    )

    assert account_service.get_total_available_balance() == 30000

def test_update_account_preserves_balance_when_details_change(
    finance_database,
):
    account_id = account_service.create_account(
        "Old Cash",
        "cash",
        8000,
    )

    account_service.update_account(
        account_id,
        "New Bank",
        "bank",
        8000,
    )

    assert account_service.get_account_balance(account_id) == 8000

def test_get_account_balance_ignores_deleted_investment_sales(
    finance_database,
):
    account_id = account_service.create_account(
        "My Bank",
        "bank",
        10000,
    )

    with db.get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO finance_investments (
                investment_type,
                investment_name
            )
            VALUES ('stocks', 'Test Stock')
            """
        )

        investment_id = cursor.lastrowid

        connection.execute(
            """
            INSERT INTO finance_investment_transactions (
                investment_id,
                account_id,
                transaction_type,
                quantity,
                amount,
                transaction_date,
                is_deleted
            )
            VALUES (?, ?, 'sale', 5, 3000, '2026-12-22', 1)
            """,
            (investment_id, account_id),
        )

    assert account_service.get_account_balance(account_id) == 10000

def test_get_account_balance_ignores_deleted_income_and_expense(
    finance_database,
):
    account_id = account_service.create_account(
        "My Cash",
        "cash",
        10000,
    )

    with db.get_connection() as connection:
        connection.execute(
            """
            INSERT INTO finance_transactions (
                transaction_type,
                amount,
                category,
                transaction_date,
                account_id,
                is_deleted
            )
            VALUES
                ('income', 5000, 'Job', '2026-12-22', ?, 1),
                ('expense', 2000, 'Food', '2026-12-22', ?, 1)
            """,
            (account_id, account_id),
        )

    assert account_service.get_account_balance(account_id) == 10000

def test_get_account_balance_handles_multiple_transactions(finance_database):
    account_id = account_service.create_account(
        "My Cash",
        "cash",
        10000,
    )

    with db.get_connection() as connection:
        connection.executemany(
            """
            INSERT INTO finance_transactions (
                transaction_type,
                amount,
                category,
                transaction_date,
                account_id
            )
            VALUES (?, ?, ?, '2026-12-22', ?)
            """,
            [
                ("income", 5000, "Job", account_id),
                ("income", 2000, "Tuition", account_id),
                ("expense", 1500, "Food", account_id),
                ("expense", 500, "Travel", account_id),
            ],
        )

    assert account_service.get_account_balance(account_id) == 15000

def test_get_account_balance_handles_multiple_transfers(finance_database):
    cash_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    bank_id = account_service.create_account(
        "Bank",
        "bank",
        20000,
    )

    with db.get_connection() as connection:
        connection.executemany(
            """
            INSERT INTO finance_account_transfers (
                from_account_id,
                to_account_id,
                amount,
                transfer_date
            )
            VALUES (?, ?, ?, '2026-12-22')
            """,
            [
                (cash_id, bank_id, 3000),
                (cash_id, bank_id, 2000),
                (bank_id, cash_id, 4000),
            ],
        )

    assert account_service.get_account_balance(cash_id) == 9000
    assert account_service.get_account_balance(bank_id) == 21000
    assert account_service.get_total_available_balance() == 30000

def test_get_account_balance_handles_multiple_investment_transactions(
    finance_database,
):
    account_id = account_service.create_account(
        "My Bank",
        "bank",
        30000,
    )

    with db.get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO finance_investments (
                investment_type,
                investment_name
            )
            VALUES ('stocks', 'Test Stock')
            """
        )

        investment_id = cursor.lastrowid

        connection.executemany(
            """
            INSERT INTO finance_investment_transactions (
                investment_id,
                account_id,
                transaction_type,
                quantity,
                amount,
                transaction_date
            )
            VALUES (?, ?, ?, ?, ?, '2026-12-22')
            """,
            [
                (investment_id, account_id, "purchase", 10, 5000),
                (investment_id, account_id, "purchase", 5, 3000),
                (investment_id, account_id, "sale", 5, 4000),
            ],
        )

    assert account_service.get_account_balance(account_id) == 26000
