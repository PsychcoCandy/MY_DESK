import pytest

from app.database import db
from app.modules.finance import investment_service
from app.modules.finance import account_service


@pytest.fixture
def finance_database(tmp_path, monkeypatch):
    database_path = tmp_path / "test_finance.db"

    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DATABASE_PATH", database_path)

    db.initialize_database()


def test_create_stock_investment(finance_database):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance Industries",
        "Long-term investment",
    )

    assert investment_id is not None

    with db.get_connection() as connection:
        investment = connection.execute(
            """
            SELECT *
            FROM finance_investments
            WHERE id = ?
            """,
            (investment_id,),
        ).fetchone()

    assert investment["investment_type"] == "stocks"
    assert investment["investment_name"] == "Reliance Industries"
    assert investment["description"] == "Long-term investment"

@pytest.mark.parametrize(
    "investment_type",
    [
        "stocks",
        "mutual_funds",
        "fixed_deposit",
        "other",
    ],
)
def test_create_investment_supports_all_categories(
    finance_database,
    investment_type,
):
    investment_id = investment_service.create_investment(
        investment_type,
        "Test Investment",
    )

    with db.get_connection() as connection:
        investment = connection.execute(
            """
            SELECT *
            FROM finance_investments
            WHERE id = ?
            """,
            (investment_id,),
        ).fetchone()

    assert investment["investment_type"] == investment_type

@pytest.mark.parametrize(
    "investment_type",
    [
        "crypto",
        "bank",
        "deposit",
        "Stocks",
        "",
        None,
        123,
    ],
)
def test_create_investment_rejects_invalid_type(
    finance_database,
    investment_type,
):
    with pytest.raises(
        ValueError,
        match="Invalid investment type",
    ):
        investment_service.create_investment(
            investment_type,
            "Test Investment",
        )

@pytest.mark.parametrize(
    "investment_name",
    [
        "",
        "   ",
        None,
        123,
        True,
        [],
        {},
    ],
)
def test_create_investment_rejects_invalid_name(
    finance_database,
    investment_name,
):
    with pytest.raises(
        ValueError,
        match="Investment name",
    ):
        investment_service.create_investment(
            "stocks",
            investment_name,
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
def test_create_investment_rejects_non_text_description(
    finance_database,
    description,
):
    with pytest.raises(
        ValueError,
        match="Investment description must be text",
    ):
        investment_service.create_investment(
            "stocks",
            "Test Investment",
            description,
        )

def test_create_investment_without_description(finance_database):
    investment_id = investment_service.create_investment(
        "mutual_funds",
        "Index Fund",
    )

    with db.get_connection() as connection:
        investment = connection.execute(
            """
            SELECT *
            FROM finance_investments
            WHERE id = ?
            """,
            (investment_id,),
        ).fetchone()

    assert investment["description"] is None

def test_get_investments_returns_all_investments(finance_database):
    first_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    second_id = investment_service.create_investment(
        "mutual_funds",
        "Index Fund",
    )

    third_id = investment_service.create_investment(
        "fixed_deposit",
        "Bank FD",
    )

    investments = investment_service.get_investments()

    assert len(investments) == 3

    investment_ids = [investment["id"] for investment in investments]

    assert first_id in investment_ids
    assert second_id in investment_ids
    assert third_id in investment_ids

def test_get_investments_filters_by_category(finance_database):
    investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    investment_service.create_investment(
        "stocks",
        "TCS",
    )

    investment_service.create_investment(
        "mutual_funds",
        "Index Fund",
    )

    investments = investment_service.get_investments("stocks")

    assert len(investments) == 2

    assert all(
        investment["investment_type"] == "stocks"
        for investment in investments
    )

    assert [investment["investment_name"] for investment in investments] == [
        "Reliance",
        "TCS",
    ]

@pytest.mark.parametrize(
    "investment_type",
    [
        "crypto",
        "bank",
        "Stocks",
        "",
        123,
        True,
    ],
)
def test_get_investments_rejects_invalid_category(
    finance_database,
    investment_type,
):
    with pytest.raises(
        ValueError,
        match="Invalid investment type",
    ):
        investment_service.get_investments(investment_type)

def test_update_investment_updates_details(finance_database):
    investment_id = investment_service.create_investment(
        "stocks",
        "Old Name",
        "Old description",
    )

    result = investment_service.update_investment(
        investment_id,
        "mutual_funds",
        "New Name",
        "New description",
    )

    assert result is True

    investments = investment_service.get_investments()

    investment = next(
        item for item in investments
        if item["id"] == investment_id
    )

    assert investment["investment_type"] == "mutual_funds"
    assert investment["investment_name"] == "New Name"
    assert investment["description"] == "New description"

def test_update_nonexistent_investment_returns_false(finance_database):
    result = investment_service.update_investment(
        9999,
        "stocks",
        "Unknown Investment",
    )

    assert result is False

@pytest.mark.parametrize(
    "investment_type",
    [
        "crypto",
        "bank",
        "deposit",
        "Stocks",
        "",
        None,
        123,
    ],
)
def test_update_investment_rejects_invalid_type(
    finance_database,
    investment_type,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Test Investment",
    )

    with pytest.raises(
        ValueError,
        match="Invalid investment type",
    ):
        investment_service.update_investment(
            investment_id,
            investment_type,
            "Updated Investment",
        )

@pytest.mark.parametrize(
    "investment_name",
    [
        "",
        "   ",
        None,
        123,
        True,
        [],
        {},
    ],
)
def test_update_investment_rejects_invalid_name(
    finance_database,
    investment_name,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Original Investment",
    )

    with pytest.raises(
        ValueError,
        match="Investment name",
    ):
        investment_service.update_investment(
            investment_id,
            "stocks",
            investment_name,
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
def test_update_investment_rejects_non_text_description(
    finance_database,
    description,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Test Investment",
    )

    with pytest.raises(
        ValueError,
        match="Investment description must be text",
    ):
        investment_service.update_investment(
            investment_id,
            "stocks",
            "Updated Investment",
            description,
        )

def test_update_investment_without_description(finance_database):
    investment_id = investment_service.create_investment(
        "stocks",
        "Original Name",
        "Old description",
    )

    result = investment_service.update_investment(
        investment_id,
        "stocks",
        "Updated Name",
    )

    assert result is True

    investment = next(
        item
        for item in investment_service.get_investments()
        if item["id"] == investment_id
    )

    assert investment["investment_name"] == "Updated Name"
    assert investment["description"] is None

def test_create_investment_purchase(finance_database):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Bank",
        "bank",
        50000,
    )

    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        15000,
        "2026-12-22",
    )

    assert transaction_id is not None
    assert account_service.get_account_balance(account_id) == 35000

    with db.get_connection() as connection:
        transaction = connection.execute(
            """
            SELECT *
            FROM finance_investment_transactions
            WHERE id = ?
            """,
            (transaction_id,),
        ).fetchone()

    assert transaction["transaction_type"] == "purchase"
    assert transaction["quantity"] == 10
    assert transaction["amount"] == 15000
    assert transaction["realized_profit_loss"] == 0

def test_create_investment_sale(finance_database):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Bank",
        "bank",
        50000,
    )

    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        15000,
        "2026-12-10",
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        10,
        18000,
        "2026-12-22",
        realized_profit_loss=3000,
    )

    assert transaction_id is not None
    assert account_service.get_account_balance(account_id) == 53000

    with db.get_connection() as connection:
        transaction = connection.execute(
            """
            SELECT *
            FROM finance_investment_transactions
            WHERE id = ?
            """,
            (transaction_id,),
        ).fetchone()

    assert transaction["transaction_type"] == "sale"
    assert transaction["quantity"] == 10
    assert transaction["amount"] == 18000
    assert transaction["realized_profit_loss"] == 3000

@pytest.mark.parametrize(
    "transaction_type",
    [
        "income",
        "expense",
        "transfer",
        "deposit",
        "Purchase",
        "",
        None,
        123,
    ],
)
def test_create_investment_transaction_rejects_invalid_type(
    finance_database,
    transaction_type,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Bank",
        "bank",
        50000,
    )

    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    with pytest.raises(
        ValueError,
        match="Invalid investment transaction type",
    ):
        investment_service.create_investment_transaction(
            investment_id,
            account_id,
            transaction_type,
            10,
            15000,
            "2026-12-22",
        )

@pytest.mark.parametrize(
    "quantity",
    [
        0,
        -1,
        -10,
        True,
        False,
        None,
        "10",
        [],
        {},
    ],
)
def test_create_investment_transaction_rejects_invalid_quantity(
    finance_database,
    quantity,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Bank",
        "bank",
        50000,
    )

    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    with pytest.raises(
        ValueError,
        match="Quantity must be a positive number",
    ):
        investment_service.create_investment_transaction(
            investment_id,
            account_id,
            "purchase",
            quantity,
            15000,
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
        "15000",
        [],
        {},
    ],
)
def test_create_investment_transaction_rejects_invalid_amount(
    finance_database,
    amount,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Bank",
        "bank",
        50000,
    )

    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    with pytest.raises(
        ValueError,
        match="Amount must be a positive integer",
    ):
        investment_service.create_investment_transaction(
            investment_id,
            account_id,
            "purchase",
            10,
            amount,
            "2026-12-22",
        )

@pytest.mark.parametrize(
    "realized_profit_loss",
    [
        1.5,
        True,
        False,
        None,
        "3000",
        [],
        {},
    ],
)
def test_create_investment_transaction_rejects_invalid_profit_loss(
    finance_database,
    realized_profit_loss,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Bank",
        "bank",
        50000,
    )

    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    with pytest.raises(
        ValueError,
        match="Realized profit/loss must be an integer",
    ):
        investment_service.create_investment_transaction(
            investment_id,
            account_id,
            "sale",
            10,
            18000,
            "2026-12-22",
            realized_profit_loss=realized_profit_loss,
        )

def test_investment_purchase_rejects_nonzero_profit_loss(
    finance_database,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Bank",
        "bank",
        50000,
    )

    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    with pytest.raises(
        ValueError,
        match="Purchase profit/loss must be zero",
    ):
        investment_service.create_investment_transaction(
            investment_id,
            account_id,
            "purchase",
            10,
            15000,
            "2026-12-22",
            realized_profit_loss=1000,
        )

def test_create_investment_transaction_rejects_nonexistent_investment(
    finance_database,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Bank",
        "bank",
        50000,
    )

    with pytest.raises(
        ValueError,
        match="Investment does not exist",
    ):
        investment_service.create_investment_transaction(
            9999,
            account_id,
            "purchase",
            10,
            15000,
            "2026-12-22",
        )

def test_create_investment_transaction_rejects_nonexistent_account(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    with pytest.raises(
        ValueError,
        match="Account does not exist",
    ):
        investment_service.create_investment_transaction(
            investment_id,
            9999,
            "purchase",
            10,
            15000,
            "2026-12-22",
        )

def test_create_investment_transaction_rejects_inactive_account(
    finance_database,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Bank",
        "bank",
        50000,
    )

    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    account_service.set_account_active(account_id, False)

    with pytest.raises(
        ValueError,
        match="inactive account",
    ):
        investment_service.create_investment_transaction(
            investment_id,
            account_id,
            "purchase",
            10,
            15000,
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
        "20261222",
    ],
)
def test_create_investment_transaction_rejects_invalid_date(
    finance_database,
    transaction_date,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Bank",
        "bank",
        50000,
    )

    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    with pytest.raises(
        ValueError,
        match="valid YYYY-MM-DD date",
    ):
        investment_service.create_investment_transaction(
            investment_id,
            account_id,
            "purchase",
            10,
            15000,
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
def test_create_investment_transaction_rejects_non_text_description(
    finance_database,
    description,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Bank",
        "bank",
        50000,
    )

    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    with pytest.raises(
        ValueError,
        match="Investment transaction description must be text",
    ):
        investment_service.create_investment_transaction(
            investment_id,
            account_id,
            "purchase",
            10,
            15000,
            "2026-12-22",
            description=description,
        )

def test_create_investment_transaction_without_description(finance_database):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id=investment_id,
        account_id=account_id,
        transaction_type="purchase",
        quantity=2,
        amount=5000,
        transaction_date="2026-12-22",
    )

    with db.get_connection() as connection:
        transaction = connection.execute(
            """
            SELECT description
            FROM finance_investment_transactions
            WHERE id = ?
            """,
            (transaction_id,),
        ).fetchone()

    assert transaction["description"] is None

def test_get_investment_transactions_returns_all_transactions(finance_database):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    purchase_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    sale_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        1,
        3000,
        "2026-12-22",
        500,
    )

    transactions = investment_service.get_investment_transactions()

    assert len(transactions) == 2
    assert transactions[0]["id"] == sale_id
    assert transactions[1]["id"] == purchase_id

def test_get_investment_transactions_filters_by_investment(finance_database):
    first_investment = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    second_investment = investment_service.create_investment(
        "stocks",
        "TCS",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    first_transaction = investment_service.create_investment_transaction(
        first_investment,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    investment_service.create_investment_transaction(
        second_investment,
        account_id,
        "purchase",
        3,
        6000,
        "2026-12-21",
    )

    transactions = investment_service.get_investment_transactions(
        investment_id=first_investment,
    )

    assert len(transactions) == 1
    assert transactions[0]["id"] == first_transaction
    assert transactions[0]["investment_id"] == first_investment

def test_get_investment_transactions_returns_newest_first(finance_database):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    first_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        1,
        2000,
        "2026-12-18",
    )

    second_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        1,
        2500,
        "2026-12-22",
    )

    third_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        1,
        2200,
        "2026-12-20",
    )

    transactions = investment_service.get_investment_transactions()

    assert [transaction["id"] for transaction in transactions] == [
        second_id,
        third_id,
        first_id,
    ]

def test_get_investment_transactions_excludes_deleted_by_default(finance_database):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    active_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    deleted_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        1,
        3000,
        "2026-12-21",
    )

    with db.get_connection() as connection:
        connection.execute(
            """
            UPDATE finance_investment_transactions
            SET is_deleted = 1
            WHERE id = ?
            """,
            (deleted_id,),
        )

    transactions = investment_service.get_investment_transactions()

    assert len(transactions) == 1
    assert transactions[0]["id"] == active_id

def test_get_investment_transactions_includes_deleted_when_requested(finance_database):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    active_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    deleted_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        1,
        3000,
        "2026-12-21",
    )

    with db.get_connection() as connection:
        connection.execute(
            """
            UPDATE finance_investment_transactions
            SET is_deleted = 1
            WHERE id = ?
            """,
            (deleted_id,),
        )

    transactions = investment_service.get_investment_transactions(
        include_deleted=True,
    )

    assert len(transactions) == 2
    assert {transaction["id"] for transaction in transactions} == {
        active_id,
        deleted_id,
    }

def test_update_investment_transaction_updates_purchase(finance_database):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    result = investment_service.update_investment_transaction(
        transaction_id,
        investment_id,
        account_id,
        "purchase",
        3,
        7500,
        "2026-12-22",
        description="Updated purchase",
    )

    assert result is True

    transactions = investment_service.get_investment_transactions()

    assert len(transactions) == 1
    assert transactions[0]["quantity"] == 3
    assert transactions[0]["amount"] == 7500
    assert transactions[0]["transaction_date"] == "2026-12-22"
    assert transactions[0]["description"] == "Updated purchase"

def test_update_investment_transaction_updates_sale(finance_database):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        20000,
        "2026-12-19",
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        2,
        5000,
        "2026-12-20",
        500,
    )

    result = investment_service.update_investment_transaction(
        transaction_id,
        investment_id,
        account_id,
        "sale",
        3,
        7500,
        "2026-12-22",
        1200,
        "Updated sale",
    )

    assert result is True

    transactions = investment_service.get_investment_transactions()

    assert len(transactions) == 2
    sale = next(
        transaction
        for transaction in transactions
        if transaction["transaction_type"] == "sale"
    )

    assert sale["quantity"] == 3
    assert sale["amount"] == 7500
    assert sale["realized_profit_loss"] == 1200
    assert sale["transaction_date"] == "2026-12-22"
    assert sale["description"] == "Updated sale"
    assert transactions[0]["amount"] == 7500
    assert transactions[0]["realized_profit_loss"] == 1200
    assert transactions[0]["transaction_date"] == "2026-12-22"
    assert transactions[0]["description"] == "Updated sale"

def test_update_investment_transaction_recalculates_account_balance(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    assert account_service.get_account_balance(account_id) == 95000

    investment_service.update_investment_transaction(
        transaction_id,
        investment_id,
        account_id,
        "purchase",
        2,
        7000,
        "2026-12-20",
    )

    assert account_service.get_account_balance(account_id) == 93000

def test_update_investment_transaction_moves_to_another_account(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    first_account = account_service.create_account(
        "Bank 1",
        "bank",
        100000,
    )
    second_account = account_service.create_account(
        "Bank 2",
        "bank",
        50000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        first_account,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    investment_service.update_investment_transaction(
        transaction_id,
        investment_id,
        second_account,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    assert account_service.get_account_balance(first_account) == 100000
    assert account_service.get_account_balance(second_account) == 45000

@pytest.mark.parametrize(
    "transaction_type",
    [
        "income",
        "expense",
        "transfer",
        "deposit",
        "Purchase",
        "",
        None,
        123,
    ],
)
def test_update_investment_transaction_rejects_invalid_type(
    finance_database,
    transaction_type,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    with pytest.raises(ValueError, match="Invalid investment transaction type"):
        investment_service.update_investment_transaction(
            transaction_id,
            investment_id,
            account_id,
            transaction_type,
            2,
            5000,
            "2026-12-22",
        )

@pytest.mark.parametrize(
    "quantity",
    [
        0,
        -1,
        -10,
        True,
        False,
        None,
        "10",
        [],
        {},
    ],
)
def test_update_investment_transaction_rejects_invalid_quantity(
    finance_database,
    quantity,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    with pytest.raises(ValueError, match="Quantity must be a positive number"):
        investment_service.update_investment_transaction(
            transaction_id,
            investment_id,
            account_id,
            "purchase",
            quantity,
            5000,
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
        "5000",
        [],
        {},
    ],
)
def test_update_investment_transaction_rejects_invalid_amount(
    finance_database,
    amount,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    with pytest.raises(ValueError, match="Amount must be a positive integer"):
        investment_service.update_investment_transaction(
            transaction_id,
            investment_id,
            account_id,
            "purchase",
            2,
            amount,
            "2026-12-22",
        )

@pytest.mark.parametrize(
    "realized_profit_loss",
    [
        1.5,
        True,
        False,
        None,
        "500",
        [],
        {},
    ],
)
def test_update_investment_transaction_rejects_invalid_profit_loss(
    finance_database,
    realized_profit_loss,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        20000,
        "2026-12-19",
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        2,
        5000,
        "2026-12-20",
        500,
    )

    with pytest.raises(
        ValueError,
        match="Realized profit/loss must be an integer",
    ):
        investment_service.update_investment_transaction(
            transaction_id,
            investment_id,
            account_id,
            "sale",
            2,
            5000,
            "2026-12-22",
            realized_profit_loss,
        )

def test_update_investment_purchase_rejects_nonzero_profit_loss(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    with pytest.raises(
        ValueError,
        match="Purchase profit/loss must be zero",
    ):
        investment_service.update_investment_transaction(
            transaction_id,
            investment_id,
            account_id,
            "purchase",
            2,
            5000,
            "2026-12-22",
            500,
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
        "20261222",
    ],
)
def test_update_investment_transaction_rejects_invalid_date(
    finance_database,
    transaction_date,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    with pytest.raises(
        ValueError,
        match="Transaction date must be a valid YYYY-MM-DD date",
    ):
        investment_service.update_investment_transaction(
            transaction_id,
            investment_id,
            account_id,
            "purchase",
            2,
            5000,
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
def test_update_investment_transaction_rejects_non_text_description(
    finance_database,
    description,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    with pytest.raises(
        ValueError,
        match="Investment transaction description must be text",
    ):
        investment_service.update_investment_transaction(
            transaction_id,
            investment_id,
            account_id,
            "purchase",
            2,
            5000,
            "2026-12-22",
            description=description,
        )

def test_update_investment_transaction_rejects_nonexistent_investment(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    with pytest.raises(ValueError, match="Investment does not exist"):
        investment_service.update_investment_transaction(
            transaction_id,
            9999,
            account_id,
            "purchase",
            2,
            5000,
            "2026-12-22",
        )

def test_update_investment_transaction_rejects_nonexistent_account(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    with pytest.raises(ValueError, match="Account does not exist"):
        investment_service.update_investment_transaction(
            transaction_id,
            investment_id,
            9999,
            "purchase",
            2,
            5000,
            "2026-12-22",
        )

def test_update_investment_transaction_rejects_inactive_account(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    first_account = account_service.create_account(
        "Bank 1",
        "bank",
        100000,
    )
    inactive_account = account_service.create_account(
        "Bank 2",
        "bank",
        50000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        first_account,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    account_service.set_account_active(inactive_account, False)

    with pytest.raises(ValueError, match="Cannot use an inactive account"):
        investment_service.update_investment_transaction(
            transaction_id,
            investment_id,
            inactive_account,
            "purchase",
            2,
            5000,
            "2026-12-22",
        )

def test_update_deleted_investment_transaction_returns_false(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    with db.get_connection() as connection:
        connection.execute(
            """
            UPDATE finance_investment_transactions
            SET is_deleted = 1
            WHERE id = ?
            """,
            (transaction_id,),
        )

    result = investment_service.update_investment_transaction(
        transaction_id,
        investment_id,
        account_id,
        "purchase",
        3,
        7500,
        "2026-12-22",
    )

    assert result is False

def test_update_nonexistent_investment_transaction_returns_false(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    result = investment_service.update_investment_transaction(
        9999,
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-22",
    )

    assert result is False

def test_delete_investment_transaction_soft_deletes_record(finance_database):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    result = investment_service.delete_investment_transaction(
        transaction_id,
    )

    assert result is True

    with db.get_connection() as connection:
        transaction = connection.execute(
            """
            SELECT is_deleted
            FROM finance_investment_transactions
            WHERE id = ?
            """,
            (transaction_id,),
        ).fetchone()

    assert transaction["is_deleted"] == 1

def test_delete_investment_transaction_recalculates_account_balance(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    assert account_service.get_account_balance(account_id) == 95000

    investment_service.delete_investment_transaction(transaction_id)

    assert account_service.get_account_balance(account_id) == 100000

def test_restore_investment_transaction(finance_database):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    investment_service.delete_investment_transaction(transaction_id)

    result = investment_service.restore_investment_transaction(
        transaction_id,
    )

    assert result is True

    transactions = investment_service.get_investment_transactions(
        investment_id,
    )

    assert len(transactions) == 1
    assert transactions[0]["is_deleted"] == 0

def test_restore_investment_transaction_recalculates_account_balance(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    investment_service.delete_investment_transaction(transaction_id)

    assert account_service.get_account_balance(account_id) == 100000

    investment_service.restore_investment_transaction(transaction_id)

    assert account_service.get_account_balance(account_id) == 95000

def test_delete_already_deleted_investment_transaction_returns_false(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    assert investment_service.delete_investment_transaction(
        transaction_id,
    ) is True

    assert investment_service.delete_investment_transaction(
        transaction_id,
    ) is False

def test_restore_active_investment_transaction_returns_false(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        2,
        5000,
        "2026-12-20",
    )

    result = investment_service.restore_investment_transaction(
        transaction_id,
    )

    assert result is False

def test_restore_nonexistent_investment_transaction_returns_false(
    finance_database,
):
    result = investment_service.restore_investment_transaction(99999)

    assert result is False

def test_create_investment_valuation(finance_database):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    valuation_id = investment_service.create_investment_valuation(
        investment_id,
        15000,
        "2026-12-22",
    )

    assert isinstance(valuation_id, int)

    with db.get_connection() as connection:
        valuation = connection.execute(
            """
            SELECT *
            FROM finance_investment_valuations
            WHERE id = ?
            """,
            (valuation_id,),
        ).fetchone()

    assert valuation["investment_id"] == investment_id
    assert valuation["current_value"] == 15000
    assert valuation["valuation_date"] == "2026-12-22"
    assert valuation["notes"] is None

def test_create_investment_valuation_with_notes(finance_database):
    investment_id = investment_service.create_investment(
        "mutual_funds",
        "SBI Bluechip",
    )

    valuation_id = investment_service.create_investment_valuation(
        investment_id,
        25000,
        "2026-12-22",
        "December portfolio valuation",
    )

    with db.get_connection() as connection:
        valuation = connection.execute(
            """
            SELECT notes
            FROM finance_investment_valuations
            WHERE id = ?
            """,
            (valuation_id,),
        ).fetchone()

    assert valuation["notes"] == "December portfolio valuation"

def test_create_investment_valuation_rejects_nonexistent_investment(
    finance_database,
):
    with pytest.raises(
        ValueError,
        match="Investment does not exist.",
    ):
        investment_service.create_investment_valuation(
            99999,
            15000,
            "2026-12-22",
        )

def test_create_investment_valuation_rejects_negative_value(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    with pytest.raises(
        ValueError,
        match="Current value must be a non-negative integer.",
    ):
        investment_service.create_investment_valuation(
            investment_id,
            -100,
            "2026-12-22",
        )

def test_create_investment_valuation_rejects_non_integer_value(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    with pytest.raises(
        ValueError,
        match="Current value must be a non-negative integer.",
    ):
        investment_service.create_investment_valuation(
            investment_id,
            15000.50,
            "2026-12-22",
        )

def test_create_investment_valuation_rejects_boolean_value(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    with pytest.raises(
        ValueError,
        match="Current value must be a non-negative integer.",
    ):
        investment_service.create_investment_valuation(
            investment_id,
            True,
            "2026-12-22",
        )

def test_create_investment_valuation_rejects_invalid_date(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    with pytest.raises(
        ValueError,
        match="Invalid valuation date.",
    ):
        investment_service.create_investment_valuation(
            investment_id,
            15000,
            "2026-02-30",
        )

def test_create_investment_valuation_rejects_incorrect_date_format(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    with pytest.raises(
        ValueError,
        match="Invalid valuation date.",
    ):
        investment_service.create_investment_valuation(
            investment_id,
            15000,
            "22-12-2026",
        )

def test_create_investment_valuation_rejects_non_text_date(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    with pytest.raises(
        ValueError,
        match="Valuation date must be text.",
    ):
        investment_service.create_investment_valuation(
            investment_id,
            15000,
            20261222,
        )

def test_create_investment_valuation_rejects_non_text_notes(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    with pytest.raises(
        ValueError,
        match="Valuation notes must be text.",
    ):
        investment_service.create_investment_valuation(
            investment_id,
            15000,
            "2026-12-22",
            12345,
        )

def test_create_investment_valuation_strips_notes(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    valuation_id = investment_service.create_investment_valuation(
        investment_id,
        15000,
        "2026-12-22",
        "  December valuation  ",
    )

    with db.get_connection() as connection:
        valuation = connection.execute(
            """
            SELECT notes
            FROM finance_investment_valuations
            WHERE id = ?
            """,
            (valuation_id,),
        ).fetchone()

    assert valuation["notes"] == "December valuation"

def test_get_investment_valuations(finance_database):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    investment_service.create_investment_valuation(
        investment_id,
        15000,
        "2026-12-20",
    )

    investment_service.create_investment_valuation(
        investment_id,
        16500,
        "2026-12-22",
    )

    valuations = investment_service.get_investment_valuations(
        investment_id,
    )

    assert len(valuations) == 2
    assert valuations[0]["current_value"] == 16500
    assert valuations[1]["current_value"] == 15000

def test_get_investment_valuations_filters_by_investment(
    finance_database,
):
    first_investment = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    second_investment = investment_service.create_investment(
        "mutual_funds",
        "SBI Bluechip",
    )

    investment_service.create_investment_valuation(
        first_investment,
        15000,
        "2026-12-20",
    )
    investment_service.create_investment_valuation(
        second_investment,
        25000,
        "2026-12-22",
    )

    valuations = investment_service.get_investment_valuations(
        first_investment,
    )

    assert len(valuations) == 1
    assert valuations[0]["investment_id"] == first_investment
    assert valuations[0]["current_value"] == 15000

def test_get_investment_valuations_orders_same_date_by_id_descending(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    investment_service.create_investment_valuation(
        investment_id,
        15000,
        "2026-12-22",
    )

    investment_service.create_investment_valuation(
        investment_id,
        16000,
        "2026-12-22",
    )

    valuations = investment_service.get_investment_valuations(
        investment_id,
    )

    assert valuations[0]["current_value"] == 16000
    assert valuations[1]["current_value"] == 15000

def test_get_investment_valuations_rejects_nonexistent_investment(
    finance_database,
):
    with pytest.raises(
        ValueError,
        match="Investment does not exist.",
    ):
        investment_service.get_investment_valuations(99999)

def test_create_investment_valuation_does_not_change_account_balance(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_valuation(
        investment_id,
        15000,
        "2026-12-22",
    )

    assert account_service.get_account_balance(account_id) == 100000

def test_create_investment_valuation_does_not_create_transaction(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    investment_service.create_investment_valuation(
        investment_id,
        15000,
        "2026-12-22",
    )

    transactions = investment_service.get_investment_transactions(
        investment_id,
    )

    assert transactions == []

def test_get_investment_summary_for_new_investment(finance_database):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["investment_id"] == investment_id
    assert summary["total_purchased_quantity"] == 0
    assert summary["total_sold_quantity"] == 0
    assert summary["remaining_quantity"] == 0
    assert summary["total_purchase_amount"] == 0
    assert summary["average_purchase_cost"] == 0
    assert summary["current_value"] == 0
    assert summary["realized_profit_loss"] == 0

def test_get_investment_summary_calculates_holdings(finance_database):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        2,
        3000,
        "2026-12-21",
        realized_profit_loss=500,
    )

    investment_service.create_investment_valuation(
        investment_id,
        11000,
        "2026-12-22",
    )

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["total_purchased_quantity"] == 10
    assert summary["total_sold_quantity"] == 2
    assert summary["remaining_quantity"] == 8
    assert summary["total_purchase_amount"] == 10000
    assert summary["average_purchase_cost"] == 1000
    assert summary["current_value"] == 11000
    assert summary["realized_profit_loss"] == 500

def test_get_investment_summary_excludes_deleted_transactions(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    investment_service.delete_investment_transaction(transaction_id)

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["total_purchased_quantity"] == 0
    assert summary["remaining_quantity"] == 0
    assert summary["total_purchase_amount"] == 0

def test_get_investment_summary_updates_after_restoring_transaction(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    investment_service.delete_investment_transaction(transaction_id)

    deleted_summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert deleted_summary["remaining_quantity"] == 0

    investment_service.restore_investment_transaction(transaction_id)

    restored_summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert restored_summary["total_purchased_quantity"] == 10
    assert restored_summary["remaining_quantity"] == 10
    assert restored_summary["total_purchase_amount"] == 10000

def test_get_investment_summary_average_cost_multiple_purchases(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        12000,
        "2026-12-21",
    )

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["total_purchased_quantity"] == 20
    assert summary["total_purchase_amount"] == 22000
    assert summary["average_purchase_cost"] == 1100
    assert summary["remaining_quantity"] == 20

def test_get_investment_summary_average_cost_after_partial_sale(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        20,
        22000,
        "2026-12-20",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        5,
        6500,
        "2026-12-21",
        realized_profit_loss=1000,
    )

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["total_purchased_quantity"] == 20
    assert summary["total_sold_quantity"] == 5
    assert summary["remaining_quantity"] == 15
    assert summary["average_purchase_cost"] == 1100
    assert summary["realized_profit_loss"] == 1000

def test_get_investment_summary_includes_realized_loss(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        5,
        4500,
        "2026-12-21",
        realized_profit_loss=-500,
    )

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["realized_profit_loss"] == -500
    assert summary["remaining_quantity"] == 5

def test_get_investment_summary_combines_realized_profits_and_losses(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        20,
        20000,
        "2026-12-20",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        5,
        6000,
        "2026-12-21",
        realized_profit_loss=1000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        5,
        4000,
        "2026-12-22",
        realized_profit_loss=-1000,
    )

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["realized_profit_loss"] == 0
    assert summary["total_sold_quantity"] == 10
    assert summary["remaining_quantity"] == 10

def test_get_investment_summary_rejects_nonexistent_investment(
    finance_database,
):
    with pytest.raises(
        ValueError,
        match="Investment does not exist.",
    ):
        investment_service.get_investment_summary(99999)

def test_get_investment_summary_uses_latest_valuation(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        12000,
        "2026-12-19",
    )

    investment_service.create_investment_valuation(
        investment_id,
        15000,
        "2026-12-20",
    )

    investment_service.create_investment_valuation(
        investment_id,
        18000,
        "2026-12-22",
    )

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["current_value"] == 18000

def test_get_investment_summary_uses_latest_valuation_date(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        12000,
        "2026-12-19",
    )

    investment_service.create_investment_valuation(
        investment_id,
        18000,
        "2026-12-22",
    )

    investment_service.create_investment_valuation(
        investment_id,
        15000,
        "2026-12-20",
    )

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["current_value"] == 18000

def test_get_investment_summary_excludes_deleted_sales(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    sale_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        4,
        5000,
        "2026-12-21",
        realized_profit_loss=1000,
    )

    investment_service.delete_investment_transaction(sale_id)

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["total_purchased_quantity"] == 10
    assert summary["total_sold_quantity"] == 0
    assert summary["remaining_quantity"] == 10
    assert summary["realized_profit_loss"] == 0

def test_get_investment_summary_excludes_deleted_purchase(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    purchase_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        5,
        6000,
        "2026-12-21",
    )

    investment_service.delete_investment_transaction(purchase_id)

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["total_purchased_quantity"] == 5
    assert summary["remaining_quantity"] == 5
    assert summary["total_purchase_amount"] == 6000
    assert summary["average_purchase_cost"] == 1200

def test_get_investment_summary_does_not_treat_sale_amount_as_profit(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        5,
        7000,
        "2026-12-21",
    )

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["total_sold_quantity"] == 5
    assert summary["realized_profit_loss"] == 0

def test_get_investment_summary_updates_after_transaction_edit(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    investment_service.update_investment_transaction(
        transaction_id,
        investment_id,
        account_id,
        "purchase",
        20,
        24000,
        "2026-12-20",
    )

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["total_purchased_quantity"] == 20
    assert summary["total_purchase_amount"] == 24000
    assert summary["average_purchase_cost"] == 1200
    assert summary["remaining_quantity"] == 20

def test_get_investment_summary_updates_after_sale_edit(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        20,
        20000,
        "2026-12-20",
    )

    sale_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        5,
        6000,
        "2026-12-21",
        realized_profit_loss=1000,
    )

    investment_service.update_investment_transaction(
        sale_id,
        investment_id,
        account_id,
        "sale",
        8,
        9000,
        "2026-12-21",
        realized_profit_loss=1500,
    )

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["total_sold_quantity"] == 8
    assert summary["remaining_quantity"] == 12
    assert summary["realized_profit_loss"] == 1500

def test_editing_sale_updates_account_balance(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    sale_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        2,
        3000,
        "2026-12-21",
        realized_profit_loss=500,
    )

    investment_service.update_investment_transaction(
        sale_id,
        investment_id,
        account_id,
        "sale",
        3,
        4500,
        "2026-12-21",
        realized_profit_loss=800,
    )

    assert account_service.get_account_balance(account_id) == 94500

def test_deleted_sale_is_excluded_from_investment_summary(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    sale_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        2,
        3000,
        "2026-12-21",
        realized_profit_loss=500,
    )

    investment_service.delete_investment_transaction(sale_id)

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["total_sold_quantity"] == 0
    assert summary["remaining_quantity"] == 10
    assert summary["realized_profit_loss"] == 0

def test_restoring_deleted_sale_restores_investment_summary(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    sale_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        2,
        3000,
        "2026-12-21",
        realized_profit_loss=500,
    )

    investment_service.delete_investment_transaction(sale_id)
    investment_service.restore_investment_transaction(sale_id)

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["total_sold_quantity"] == 2
    assert summary["remaining_quantity"] == 8
    assert summary["realized_profit_loss"] == 500

def test_deleted_purchase_is_excluded_from_investment_summary(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    purchase_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    investment_service.delete_investment_transaction(purchase_id)

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["total_purchased_quantity"] == 0
    assert summary["total_purchase_amount"] == 0
    assert summary["remaining_quantity"] == 0
    assert summary["average_purchase_cost"] == 0

def test_delete_purchase_rejects_if_sales_exceed_remaining_holdings(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks", "Test Stock"
    )
    account_id = account_service.create_account(
        "Test Bank", "bank", 100000
    )

    first_purchase_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        5,
        5000,
        "2026-12-21",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        12,
        12000,
        "2026-12-22",
        realized_profit_loss=2000,
    )

    with pytest.raises(
        ValueError,
        match="Cannot delete purchase because existing sales would exceed available holdings.",
    ):
        investment_service.delete_investment_transaction(
            first_purchase_id
        )

def test_restoring_deleted_purchase_restores_investment_summary(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    purchase_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    investment_service.delete_investment_transaction(purchase_id)
    investment_service.restore_investment_transaction(purchase_id)

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["total_purchased_quantity"] == 10
    assert summary["total_purchase_amount"] == 10000
    assert summary["remaining_quantity"] == 10
    assert summary["average_purchase_cost"] == 1000

def test_restore_sale_rejects_if_quantity_exceeds_available_holdings(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks", "Test Stock"
    )
    account_id = account_service.create_account(
        "Test Bank", "bank", 100000
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    sale_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        8,
        8000,
        "2026-12-21",
        realized_profit_loss=1000,
    )

    investment_service.delete_investment_transaction(sale_id)

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        7,
        7000,
        "2026-12-22",
        realized_profit_loss=500,
    )

    with pytest.raises(
        ValueError,
        match="Cannot restore sale because it exceeds available holdings.",
    ):
        investment_service.restore_investment_transaction(sale_id)

@pytest.mark.parametrize(
    "quantity",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)

def test_create_investment_transaction_rejects_non_finite_quantity(
    finance_database,
    quantity,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    with pytest.raises(
        ValueError,
        match="Quantity must be a positive number.",
    ):
        investment_service.create_investment_transaction(
            investment_id,
            account_id,
            "purchase",
            quantity,
            10000,
            "2026-12-20",
        )

@pytest.mark.parametrize(
    "quantity",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)

def test_update_investment_transaction_rejects_non_finite_quantity(
    finance_database,
    quantity,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    with pytest.raises(
        ValueError,
        match="Quantity must be a positive number.",
    ):
        investment_service.update_investment_transaction(
            transaction_id,
            investment_id,
            account_id,
            "purchase",
            quantity,
            10000,
            "2026-12-20",
        )

def test_update_investment_transaction_rejects_sale_exceeding_holdings(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks", "Test Stock"
    )
    account_id = account_service.create_account(
        "Test Bank", "bank", 100000
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    sale_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        3,
        3000,
        "2026-12-21",
        realized_profit_loss=500,
    )

    with pytest.raises(
        ValueError,
        match="Sale quantity exceeds available holdings.",
    ):
        investment_service.update_investment_transaction(
            sale_id,
            investment_id,
            account_id,
            "sale",
            11,
            11000,
            "2026-12-22",
            realized_profit_loss=1000,
        )

def test_update_purchase_rejects_quantity_that_causes_negative_holdings(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks", "Test Stock"
    )
    account_id = account_service.create_account(
        "Test Bank", "bank", 100000
    )

    purchase_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        7,
        7000,
        "2026-12-21",
        realized_profit_loss=1000,
    )

    with pytest.raises(
        ValueError,
        match="Purchase update would create negative holdings.",
    ):
        investment_service.update_investment_transaction(
            purchase_id,
            investment_id,
            account_id,
            "purchase",
            5,
            5000,
            "2026-12-20",
        )

def test_create_sale_rejects_quantity_exceeding_holdings(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    with pytest.raises(
        ValueError,
        match="Sale quantity exceeds available holdings.",
    ):
        investment_service.create_investment_transaction(
            investment_id,
            account_id,
            "sale",
            11,
            12000,
            "2026-12-21",
            realized_profit_loss=2000,
        )

def test_update_purchase_rejects_moving_purchase_that_leaves_original_negative(
    finance_database,
):
    original_investment_id = investment_service.create_investment(
        "stocks", "Original Stock"
    )
    target_investment_id = investment_service.create_investment(
        "stocks", "Target Stock"
    )
    account_id = account_service.create_account(
        "Test Bank", "bank", 100000
    )

    purchase_id = investment_service.create_investment_transaction(
        original_investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    investment_service.create_investment_transaction(
        original_investment_id,
        account_id,
        "sale",
        7,
        7000,
        "2026-12-21",
        realized_profit_loss=1000,
    )

    with pytest.raises(
        ValueError,
        match="Moving purchase would create negative holdings in the original investment.",
    ):
        investment_service.update_investment_transaction(
            purchase_id,
            target_investment_id,
            account_id,
            "purchase",
            10,
            10000,
            "2026-12-20",
        )

def test_get_investment_summary_buy_only_uses_cost_when_no_valuation(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["remaining_quantity"] == 10
    assert summary["average_purchase_cost"] == 1000
    assert summary["current_value"] == 10000

def test_get_investment_summary_buy_then_full_sale_is_zero(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    investment_service.create_investment_valuation(
        investment_id,
        15000,
        "2026-12-21",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        10,
        15000,
        "2026-12-22",
        realized_profit_loss=5000,
    )

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["remaining_quantity"] == 0
    assert summary["current_value"] == 0

def test_get_investment_summary_buy_then_partial_sale_without_valuation(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        4,
        4500,
        "2026-12-21",
        realized_profit_loss=500,
    )

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["remaining_quantity"] == 6
    assert summary["average_purchase_cost"] == 1000
    assert summary["current_value"] == 6000

def test_get_investment_summary_buy_then_partial_sale_after_valuation(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    investment_service.create_investment_valuation(
        investment_id,
        15000,
        "2026-12-21",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        4,
        6000,
        "2026-12-22",
        realized_profit_loss=2000,
    )

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["remaining_quantity"] == 6
    assert summary["current_value"] == 9000

def test_get_investment_summary_uses_valuation_when_entered(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        100000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-20",
    )

    investment_service.create_investment_valuation(
        investment_id,
        14000,
        "2026-12-21",
    )

    summary = investment_service.get_investment_summary(
        investment_id,
    )

    assert summary["remaining_quantity"] == 10
    assert summary["current_value"] == 14000

def test_create_investment_purchase_rejects_amount_exceeding_balance(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        10000,
    )

    with pytest.raises(
        ValueError,
        match="Insufficient account balance",
    ):
        investment_service.create_investment_transaction(
            investment_id,
            account_id,
            "purchase",
            10,
            15000,
            "2026-12-20",
        )

    assert account_service.get_account_balance(account_id) == 10000
    assert investment_service.get_investment_transactions(investment_id) == []

def test_update_investment_purchase_allows_editing_without_double_counting(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    account_id = account_service.create_account(
        "Bank",
        "bank",
        10000,
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        4000,
        "2026-12-20",
    )

    updated = investment_service.update_investment_transaction(
        transaction_id,
        investment_id,
        account_id,
        "purchase",
        10,
        8000,
        "2026-12-20",
    )

    assert updated is True
    assert account_service.get_account_balance(account_id) == 2000

def test_update_investment_purchase_rejects_change_making_balance_negative(
    finance_database,
):
    investment_id = investment_service.create_investment(
        "stocks",
        "Reliance",
    )
    bank_id = account_service.create_account("Bank", "bank", 10000)
    cash_id = account_service.create_account("Cash", "cash", 2000)

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        bank_id,
        "purchase",
        10,
        4000,
        "2026-12-20",
    )

    with pytest.raises(
        ValueError,
        match="Insufficient account balance",
    ):
        investment_service.update_investment_transaction(
            transaction_id,
            investment_id,
            bank_id,
            "purchase",
            10,
            12000,
            "2026-12-20",
        )

    assert account_service.get_account_balance(bank_id) == 6000

    with pytest.raises(
        ValueError,
        match="Insufficient account balance",
    ):
        investment_service.update_investment_transaction(
            transaction_id,
            investment_id,
            cash_id,
            "purchase",
            10,
            4000,
            "2026-12-20",
        )

    assert account_service.get_account_balance(bank_id) == 6000
    assert account_service.get_account_balance(cash_id) == 2000
