import pytest

from app.database import db
from app.modules.finance import transaction_service


@pytest.fixture
def finance_database(tmp_path, monkeypatch):
    database_path = tmp_path / "test_finance.db"

    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DATABASE_PATH", database_path)

    db.initialize_database()

def test_create_income_transaction(finance_database):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    transaction_id = transaction_service.create_transaction(
        "income",
        2000,
        "Tuition",
        account_id,
        "2026-12-22",
        "December tuition fees",
    )

    assert transaction_id is not None

    with db.get_connection() as connection:
        transaction = connection.execute(
            """
            SELECT *
            FROM finance_transactions
            WHERE id = ?
            """,
            (transaction_id,),
        ).fetchone()

    assert transaction["transaction_type"] == "income"
    assert transaction["amount"] == 2000
    assert transaction["category"] == "Tuition"
    assert transaction["account_id"] == account_id
    assert transaction["description"] == "December tuition fees"
    assert transaction["is_deleted"] == 0

    assert account_service.get_account_balance(account_id) == 12000

def test_create_expense_transaction(finance_database):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Bank",
        "bank",
        20000,
    )

    transaction_id = transaction_service.create_transaction(
        "expense",
        3000,
        "Food",
        account_id,
        "2026-12-22",
        "Monthly groceries",
    )

    assert transaction_id is not None

    with db.get_connection() as connection:
        transaction = connection.execute(
            """
            SELECT *
            FROM finance_transactions
            WHERE id = ?
            """,
            (transaction_id,),
        ).fetchone()

    assert transaction["transaction_type"] == "expense"
    assert transaction["amount"] == 3000
    assert transaction["category"] == "Food"
    assert transaction["account_id"] == account_id
    assert transaction["description"] == "Monthly groceries"
    assert transaction["is_deleted"] == 0

    assert account_service.get_account_balance(account_id) == 17000

@pytest.mark.parametrize(
    "transaction_type",
    [
        "transfer",
        "investment",
        "deposit",
        "Income",
        "",
        None,
        123,
    ],
)
def test_create_transaction_rejects_invalid_type(
    finance_database,
    transaction_type,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    with pytest.raises(
        ValueError,
        match="Transaction type must be income or expense",
    ):
        transaction_service.create_transaction(
            transaction_type,
            1000,
            "Tuition",
            account_id,
            "2026-12-22",
        )

@pytest.mark.parametrize(
    "amount",
    [
        0,
        -100,
        1.5,
        True,
        False,
        None,
        "1000",
    ],
)
def test_create_transaction_rejects_invalid_amount(
    finance_database,
    amount,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    with pytest.raises(
        ValueError,
        match="Amount must be a positive integer",
    ):
        transaction_service.create_transaction(
            "income",
            amount,
            "Tuition",
            account_id,
            "2026-12-22",
        )

@pytest.mark.parametrize(
    "category",
    [
        "Invalid",
        "Food",  # Expense category used for income
        "Tuition ",  # Whitespace is trimmed, so this is actually valid
        "",
        None,
        123,
    ],
)
def test_create_income_rejects_invalid_category(
    finance_database,
    category,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    if category == "Tuition ":
        transaction_id = transaction_service.create_transaction(
            "income",
            1000,
            category,
            account_id,
            "2026-12-22",
        )
        assert transaction_id is not None
    else:
        with pytest.raises(ValueError, match="Invalid transaction category"):
            transaction_service.create_transaction(
                "income",
                1000,
                category,
                account_id,
                "2026-12-22",
            )

@pytest.mark.parametrize(
    "category",
    [
        "Invalid",
        "Tuition",  # Income category used for expense
        "",
        None,
        123,
    ],
)
def test_create_expense_rejects_invalid_category(
    finance_database,
    category,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    with pytest.raises(
        ValueError,
        match="Invalid transaction category",
    ):
        transaction_service.create_transaction(
            "expense",
            1000,
            category,
            account_id,
            "2026-12-22",
        )

def test_create_transaction_rejects_nonexistent_account(
    finance_database,
):
    with pytest.raises(ValueError, match="Account does not exist"):
        transaction_service.create_transaction(
            "income",
            1000,
            "Tuition",
            999,
            "2026-12-22",
        )

def test_create_transaction_rejects_inactive_account(
    finance_database,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    account_service.set_account_active(account_id, False)

    with pytest.raises(ValueError, match="inactive account"):
        transaction_service.create_transaction(
            "income",
            1000,
            "Tuition",
            account_id,
            "2026-12-22",
        )

@pytest.mark.parametrize(
    "transaction_date",
    [
        "2026-02-30",
        "2026-13-01",
        "2026-00-10",
        "not-a-date",
        "22-12-2026",
        "",
        "   ",
        None,
        123,
    ],
)
def test_create_transaction_rejects_invalid_date(
    finance_database,
    transaction_date,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    with pytest.raises(
        ValueError,
        match="valid YYYY-MM-DD date",
    ):
        transaction_service.create_transaction(
            "income",
            1000,
            "Tuition",
            account_id,
            transaction_date,
        )

@pytest.mark.parametrize(
    "description",
    [
        123,
        True,
        [],
        {},
    ],
)
def test_create_transaction_rejects_non_text_description(
    finance_database,
    description,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    with pytest.raises(
        ValueError,
        match="Transaction description must be text",
    ):
        transaction_service.create_transaction(
            "income",
            1000,
            "Tuition",
            account_id,
            "2026-12-22",
            description,
        )

def test_create_transaction_without_description(finance_database):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    transaction_id = transaction_service.create_transaction(
        "income",
        1000,
        "Tuition",
        account_id,
        "2026-12-22",
    )

    with db.get_connection() as connection:
        transaction = connection.execute(
            """
            SELECT description
            FROM finance_transactions
            WHERE id = ?
            """,
            (transaction_id,),
        ).fetchone()

    assert transaction["description"] is None

def test_get_transactions_returns_all_active_transactions(
    finance_database,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    first_id = transaction_service.create_transaction(
        "income", 1000, "Tuition", account_id, "2026-12-20"
    )

    second_id = transaction_service.create_transaction(
        "expense", 500, "Food", account_id, "2026-12-21"
    )

    transactions = transaction_service.get_transactions()

    assert len(transactions) == 2
    assert transactions[0]["id"] == second_id
    assert transactions[1]["id"] == first_id
    assert all(transaction["is_deleted"] == 0 for transaction in transactions)

def test_get_transactions_can_include_deleted_records(
    finance_database,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    transaction_id = transaction_service.create_transaction(
        "income",
        1000,
        "Tuition",
        account_id,
        "2026-12-22",
    )

    with db.get_connection() as connection:
        connection.execute(
            """
            UPDATE finance_transactions
            SET is_deleted = 1
            WHERE id = ?
            """,
            (transaction_id,),
        )

    assert transaction_service.get_transactions() == []

    deleted_transactions = transaction_service.get_transactions(
        include_deleted=True
    )

    assert len(deleted_transactions) == 1
    assert deleted_transactions[0]["id"] == transaction_id
    assert deleted_transactions[0]["is_deleted"] == 1

def test_update_transaction_updates_details_and_balance(
    finance_database,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    transaction_id = transaction_service.create_transaction(
        "income",
        2000,
        "Tuition",
        account_id,
        "2026-12-20",
        "Old description",
    )

    assert account_service.get_account_balance(account_id) == 12000

    result = transaction_service.update_transaction(
        transaction_id,
        "expense",
        3000,
        "Food",
        account_id,
        "2026-12-22",
        "Updated description",
    )

    assert result is True
    assert account_service.get_account_balance(account_id) == 7000

    transactions = transaction_service.get_transactions()

    assert len(transactions) == 1
    assert transactions[0]["transaction_type"] == "expense"
    assert transactions[0]["amount"] == 3000
    assert transactions[0]["category"] == "Food"
    assert transactions[0]["description"] == "Updated description"
    assert transactions[0]["transaction_date"] == "2026-12-22"

def test_update_transaction_changes_account_balance(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transaction_id = transaction_service.create_transaction(
        "income",
        2000,
        "Tuition",
        cash_id,
        "2026-12-22",
    )

    assert account_service.get_account_balance(cash_id) == 12000
    assert account_service.get_account_balance(bank_id) == 20000

    result = transaction_service.update_transaction(
        transaction_id,
        "income",
        2000,
        "Tuition",
        bank_id,
        "2026-12-22",
    )

    assert result is True
    assert account_service.get_account_balance(cash_id) == 10000
    assert account_service.get_account_balance(bank_id) == 22000

def test_update_nonexistent_transaction_returns_false(
    finance_database,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    result = transaction_service.update_transaction(
        999,
        "income",
        1000,
        "Tuition",
        account_id,
        "2026-12-22",
    )

    assert result is False

def test_update_deleted_transaction_returns_false(
    finance_database,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    transaction_id = transaction_service.create_transaction(
        "income",
        1000,
        "Tuition",
        account_id,
        "2026-12-22",
    )

    with db.get_connection() as connection:
        connection.execute(
            """
            UPDATE finance_transactions
            SET is_deleted = 1
            WHERE id = ?
            """,
            (transaction_id,),
        )

    result = transaction_service.update_transaction(
        transaction_id,
        "income",
        2000,
        "Tuition",
        account_id,
        "2026-12-22",
    )

    assert result is False
    assert account_service.get_account_balance(account_id) == 10000

@pytest.mark.parametrize(
    "transaction_type",
    [
        "transfer",
        "investment",
        "deposit",
        "Income",
        "",
        None,
        123,
    ],
)
def test_update_transaction_rejects_invalid_type(
    finance_database,
    transaction_type,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    transaction_id = transaction_service.create_transaction(
        "income",
        1000,
        "Tuition",
        account_id,
        "2026-12-22",
    )

    with pytest.raises(
        ValueError,
        match="Transaction type must be income or expense",
    ):
        transaction_service.update_transaction(
            transaction_id,
            transaction_type,
            1000,
            "Tuition",
            account_id,
            "2026-12-22",
        )

@pytest.mark.parametrize(
    "amount",
    [
        0,
        -100,
        1.5,
        True,
        False,
        None,
        "1000",
    ],
)
def test_update_transaction_rejects_invalid_amount(
    finance_database,
    amount,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    transaction_id = transaction_service.create_transaction(
        "income",
        1000,
        "Tuition",
        account_id,
        "2026-12-22",
    )

    with pytest.raises(
        ValueError,
        match="Amount must be a positive integer",
    ):
        transaction_service.update_transaction(
            transaction_id,
            "income",
            amount,
            "Tuition",
            account_id,
            "2026-12-22",
        )

@pytest.mark.parametrize(
    "category",
    [
        "Invalid",
        "Food",
        "",
        None,
        123,
    ],
)
def test_update_income_rejects_invalid_category(
    finance_database,
    category,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    transaction_id = transaction_service.create_transaction(
        "income",
        1000,
        "Tuition",
        account_id,
        "2026-12-22",
    )

    with pytest.raises(
        ValueError,
        match="Invalid transaction category",
    ):
        transaction_service.update_transaction(
            transaction_id,
            "income",
            1000,
            category,
            account_id,
            "2026-12-22",
        )

@pytest.mark.parametrize(
    "category",
    [
        "Invalid",
        "Tuition",
        "",
        None,
        123,
    ],
)
def test_update_expense_rejects_invalid_category(
    finance_database,
    category,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    transaction_id = transaction_service.create_transaction(
        "expense",
        1000,
        "Food",
        account_id,
        "2026-12-22",
    )

    with pytest.raises(
        ValueError,
        match="Invalid transaction category",
    ):
        transaction_service.update_transaction(
            transaction_id,
            "expense",
            1000,
            category,
            account_id,
            "2026-12-22",
        )

def test_update_transaction_rejects_nonexistent_account(
    finance_database,
):
    from app.modules.finance import account_service

    cash_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    transaction_id = transaction_service.create_transaction(
        "income",
        1000,
        "Tuition",
        cash_id,
        "2026-12-22",
    )

    with pytest.raises(ValueError, match="Account does not exist"):
        transaction_service.update_transaction(
            transaction_id,
            "income",
            1000,
            "Tuition",
            999,
            "2026-12-22",
        )

def test_update_transaction_rejects_inactive_account(
    finance_database,
):
    from app.modules.finance import account_service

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

    transaction_id = transaction_service.create_transaction(
        "income",
        1000,
        "Tuition",
        cash_id,
        "2026-12-22",
    )

    account_service.set_account_active(bank_id, False)

    with pytest.raises(ValueError, match="inactive account"):
        transaction_service.update_transaction(
            transaction_id,
            "income",
            1000,
            "Tuition",
            bank_id,
            "2026-12-22",
        )

    assert account_service.get_account_balance(cash_id) == 11000
    assert account_service.get_account_balance(bank_id) == 20000

@pytest.mark.parametrize(
    "transaction_date",
    [
        "2026-02-30",
        "2026-13-01",
        "2026-00-10",
        "not-a-date",
        "22-12-2026",
        "",
        "   ",
        None,
        123,
    ],
)
def test_update_transaction_rejects_invalid_date(
    finance_database,
    transaction_date,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    transaction_id = transaction_service.create_transaction(
        "income",
        1000,
        "Tuition",
        account_id,
        "2026-12-22",
    )

    with pytest.raises(
        ValueError,
        match="valid YYYY-MM-DD date",
    ):
        transaction_service.update_transaction(
            transaction_id,
            "income",
            1000,
            "Tuition",
            account_id,
            transaction_date,
        )

@pytest.mark.parametrize(
    "description",
    [123, True, [], {}],
)
def test_update_transaction_rejects_non_text_description(
    finance_database,
    description,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    transaction_id = transaction_service.create_transaction(
        "income",
        1000,
        "Tuition",
        account_id,
        "2026-12-22",
    )

    with pytest.raises(
        ValueError,
        match="description must be text",
    ):
        transaction_service.update_transaction(
            transaction_id,
            "income",
            1000,
            "Tuition",
            account_id,
            "2026-12-22",
            description,
        )

def test_delete_transaction_updates_balance_and_preserves_record(
    finance_database,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    transaction_id = transaction_service.create_transaction(
        "income",
        5000,
        "Tuition",
        account_id,
        "2026-12-22",
    )

    assert account_service.get_account_balance(account_id) == 15000

    result = transaction_service.delete_transaction(transaction_id)

    assert result is True
    assert account_service.get_account_balance(account_id) == 10000

    assert transaction_service.get_transactions() == []

    deleted_transactions = transaction_service.get_transactions(
        include_deleted=True
    )

    assert len(deleted_transactions) == 1
    assert deleted_transactions[0]["id"] == transaction_id
    assert deleted_transactions[0]["is_deleted"] == 1

def test_delete_transaction_returns_false_if_already_deleted(
    finance_database,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    transaction_id = transaction_service.create_transaction(
        "income",
        1000,
        "Tuition",
        account_id,
        "2026-12-22",
    )

    assert transaction_service.delete_transaction(transaction_id) is True
    assert transaction_service.delete_transaction(transaction_id) is False

    assert account_service.get_account_balance(account_id) == 10000

def test_delete_nonexistent_transaction_returns_false(
    finance_database,
):
    result = transaction_service.delete_transaction(9999)

    assert result is False

def test_restore_transaction_updates_balance_and_preserves_record(
    finance_database,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    transaction_id = transaction_service.create_transaction(
        "income",
        5000,
        "Tuition",
        account_id,
        "2026-12-22",
    )

    transaction_service.delete_transaction(transaction_id)

    assert account_service.get_account_balance(account_id) == 10000

    result = transaction_service.restore_transaction(transaction_id)

    assert result is True
    assert account_service.get_account_balance(account_id) == 15000

    transactions = transaction_service.get_transactions()

    assert len(transactions) == 1
    assert transactions[0]["id"] == transaction_id
    assert transactions[0]["is_deleted"] == 0

def test_restore_active_transaction_returns_false(
    finance_database,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    transaction_id = transaction_service.create_transaction(
        "income",
        1000,
        "Tuition",
        account_id,
        "2026-12-22",
    )

    result = transaction_service.restore_transaction(transaction_id)

    assert result is False
    assert account_service.get_account_balance(account_id) == 11000

def test_restore_nonexistent_transaction_returns_false(
    finance_database,
):
    result = transaction_service.restore_transaction(9999)

    assert result is False

def test_create_transaction_rejects_expense_exceeding_balance(
    finance_database,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    with pytest.raises(
        ValueError,
        match="Insufficient account balance",
    ):
        transaction_service.create_transaction(
            "expense",
            50000,
            "Expenses",
            account_id,
            "2026-12-22",
        )

    assert account_service.get_account_balance(account_id) == 10000
    assert transaction_service.get_transactions() == []

def test_update_transaction_allows_editing_without_double_counting(
    finance_database,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    transaction_id = transaction_service.create_transaction(
        "expense",
        4000,
        "Food",
        account_id,
        "2026-12-22",
    )

    updated = transaction_service.update_transaction(
        transaction_id,
        "expense",
        8000,
        "Food",
        account_id,
        "2026-12-22",
    )

    assert updated is True
    assert account_service.get_account_balance(account_id) == 2000

def test_update_transaction_rejects_change_making_balance_negative(
    finance_database,
):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 2000)

    transaction_id = transaction_service.create_transaction(
        "expense",
        4000,
        "Food",
        cash_id,
        "2026-12-22",
    )

    with pytest.raises(
        ValueError,
        match="Insufficient account balance",
    ):
        transaction_service.update_transaction(
            transaction_id,
            "expense",
            12000,
            "Food",
            cash_id,
            "2026-12-22",
        )

    assert account_service.get_account_balance(cash_id) == 6000

    with pytest.raises(
        ValueError,
        match="Insufficient account balance",
    ):
        transaction_service.update_transaction(
            transaction_id,
            "expense",
            4000,
            "Food",
            bank_id,
            "2026-12-22",
        )

    assert account_service.get_account_balance(cash_id) == 6000
    assert account_service.get_account_balance(bank_id) == 2000
