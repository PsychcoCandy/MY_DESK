import pytest

from app.database import db
from app.modules.finance import transfer_service


@pytest.fixture
def finance_database(tmp_path, monkeypatch):
    database_path = tmp_path / "test_finance.db"

    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DATABASE_PATH", database_path)

    db.initialize_database()

def test_create_transfer(finance_database):
    from_account_id = 1
    to_account_id = 2

    with db.get_connection() as connection:
        connection.executemany(
            """
            INSERT INTO finance_accounts (
                account_name,
                account_type,
                opening_balance
            )
            VALUES (?, ?, ?)
            """,
            [
                ("Cash", "cash", 10000),
                ("Bank", "bank", 20000),
            ],
        )

    transfer_id = transfer_service.create_transfer(
        from_account_id,
        to_account_id,
        3000,
        "2026-12-22",
        "Cash deposit",
    )

    assert transfer_id is not None

    with db.get_connection() as connection:
        transfer = connection.execute(
            """
            SELECT *
            FROM finance_account_transfers
            WHERE id = ?
            """,
            (transfer_id,),
        ).fetchone()

    assert transfer["from_account_id"] == from_account_id
    assert transfer["to_account_id"] == to_account_id
    assert transfer["amount"] == 3000
    assert transfer["transfer_date"] == "2026-12-22"
    assert transfer["description"] == "Cash deposit"
    assert transfer["is_deleted"] == 0

def test_create_transfer_updates_account_balances(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_service.create_transfer(
        cash_id,
        bank_id,
        3000,
        "2026-12-22",
    )

    assert account_service.get_account_balance(cash_id) == 7000
    assert account_service.get_account_balance(bank_id) == 23000
    assert account_service.get_total_available_balance() == 30000

def test_create_transfer_rejects_same_account(finance_database):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    with pytest.raises(ValueError, match="different"):
        transfer_service.create_transfer(
            account_id,
            account_id,
            3000,
            "2026-12-22",
        )

@pytest.mark.parametrize(
    "amount",
    [0, -100, 1.5, True, None, "1000"],
)
def test_create_transfer_rejects_invalid_amount(
    finance_database,
    amount,
):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    with pytest.raises(ValueError, match="positive integer"):
        transfer_service.create_transfer(
            cash_id,
            bank_id,
            amount,
            "2026-12-22",
        )

def test_create_transfer_rejects_missing_account(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)

    with pytest.raises(ValueError, match="Both accounts must exist"):
        transfer_service.create_transfer(
            cash_id,
            999,
            3000,
            "2026-12-22",
        )

def test_create_transfer_rejects_inactive_account(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    account_service.set_account_active(bank_id, False)

    with pytest.raises(ValueError, match="Both accounts must be active"):
        transfer_service.create_transfer(
            cash_id,
            bank_id,
            3000,
            "2026-12-22",
        )

@pytest.mark.parametrize(
    "transfer_date",
    ["", "   ", None, 123],
)
def test_create_transfer_rejects_invalid_date(
    finance_database,
    transfer_date,
):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    with pytest.raises(ValueError, match="valid YYYY-MM-DD date"):
        transfer_service.create_transfer(
            cash_id,
            bank_id,
            3000,
            transfer_date,
        )

def test_create_transfer_without_description(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        3000,
        "2026-12-22",
    )

    with db.get_connection() as connection:
        transfer = connection.execute(
            """
            SELECT description
            FROM finance_account_transfers
            WHERE id = ?
            """,
            (transfer_id,),
        ).fetchone()

    assert transfer["description"] is None

def test_create_transfer_preserves_description(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    description = "Monthly cash deposit for December"

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        3000,
        "2026-12-22",
        description,
    )

    with db.get_connection() as connection:
        transfer = connection.execute(
            """
            SELECT description
            FROM finance_account_transfers
            WHERE id = ?
            """,
            (transfer_id,),
        ).fetchone()

    assert transfer["description"] == description

def test_get_transfers(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    first_id = transfer_service.create_transfer(
        cash_id, bank_id, 1000, "2026-12-20"
    )
    second_id = transfer_service.create_transfer(
        bank_id, cash_id, 2000, "2026-12-21"
    )

    transfers = transfer_service.get_transfers()

    assert len(transfers) == 2
    assert {transfer["id"] for transfer in transfers} == {
        first_id,
        second_id,
    }

def test_get_transfers_returns_newest_first(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    older_id = transfer_service.create_transfer(
        cash_id, bank_id, 1000, "2026-12-20"
    )
    newer_id = transfer_service.create_transfer(
        cash_id, bank_id, 2000, "2026-12-22"
    )

    transfers = transfer_service.get_transfers()

    assert transfers[0]["id"] == newer_id
    assert transfers[1]["id"] == older_id

def test_get_transfers_excludes_deleted_transfers(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    active_id = transfer_service.create_transfer(
        cash_id, bank_id, 1000, "2026-12-20"
    )
    deleted_id = transfer_service.create_transfer(
        cash_id, bank_id, 2000, "2026-12-21"
    )

    with db.get_connection() as connection:
        connection.execute(
            """
            UPDATE finance_account_transfers
            SET is_deleted = 1
            WHERE id = ?
            """,
            (deleted_id,),
        )

    transfers = transfer_service.get_transfers()

    assert len(transfers) == 1
    assert transfers[0]["id"] == active_id

def test_get_transfers_includes_deleted_when_requested(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        3000,
        "2026-12-22",
    )

    with db.get_connection() as connection:
        connection.execute(
            """
            UPDATE finance_account_transfers
            SET is_deleted = 1
            WHERE id = ?
            """,
            (transfer_id,),
        )

    transfers = transfer_service.get_transfers(include_deleted=True)

    assert len(transfers) == 1
    assert transfers[0]["id"] == transfer_id
    assert transfers[0]["is_deleted"] == 1

def test_update_transfer(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        1000,
        "2026-12-20",
        "Old description",
    )

    result = transfer_service.update_transfer(
        transfer_id,
        bank_id,
        cash_id,
        5000,
        "2026-12-22",
        "Updated description",
    )

    assert result is True

    with db.get_connection() as connection:
        transfer = connection.execute(
            """
            SELECT *
            FROM finance_account_transfers
            WHERE id = ?
            """,
            (transfer_id,),
        ).fetchone()

    assert transfer["from_account_id"] == bank_id
    assert transfer["to_account_id"] == cash_id
    assert transfer["amount"] == 5000
    assert transfer["transfer_date"] == "2026-12-22"
    assert transfer["description"] == "Updated description"

def test_update_transfer_recalculates_account_balances(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        3000,
        "2026-12-22",
    )

    transfer_service.update_transfer(
        transfer_id,
        bank_id,
        cash_id,
        5000,
        "2026-12-22",
    )

    assert account_service.get_account_balance(cash_id) == 15000
    assert account_service.get_account_balance(bank_id) == 15000
    assert account_service.get_total_available_balance() == 30000

def test_update_transfer_rejects_same_account(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        1000,
        "2026-12-20",
    )

    with pytest.raises(ValueError, match="different"):
        transfer_service.update_transfer(
            transfer_id,
            cash_id,
            cash_id,
            2000,
            "2026-12-22",
        )

@pytest.mark.parametrize(
    "amount",
    [0, -100, 1.5, True, None, "1000"],
)
def test_update_transfer_rejects_invalid_amount(
    finance_database,
    amount,
):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        1000,
        "2026-12-20",
    )

    with pytest.raises(ValueError, match="positive integer"):
        transfer_service.update_transfer(
            transfer_id,
            cash_id,
            bank_id,
            amount,
            "2026-12-22",
        )

def test_update_transfer_rejects_missing_account(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        1000,
        "2026-12-20",
    )

    with pytest.raises(ValueError, match="Both accounts must exist"):
        transfer_service.update_transfer(
            transfer_id,
            cash_id,
            999,
            2000,
            "2026-12-22",
        )

def test_update_transfer_rejects_inactive_account(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        1000,
        "2026-12-20",
    )

    account_service.set_account_active(bank_id, False)

    with pytest.raises(ValueError, match="Both accounts must be active"):
        transfer_service.update_transfer(
            transfer_id,
            cash_id,
            bank_id,
            2000,
            "2026-12-22",
        )

@pytest.mark.parametrize(
    "transfer_date",
    ["", "   ", None, 123],
)
def test_update_transfer_rejects_invalid_date(
    finance_database,
    transfer_date,
):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        1000,
        "2026-12-20",
    )

    with pytest.raises(ValueError, match="valid YYYY-MM-DD date"):
        transfer_service.update_transfer(
            transfer_id,
            cash_id,
            bank_id,
            2000,
            transfer_date,
        )

def test_update_transfer_returns_false_for_missing_transfer(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    result = transfer_service.update_transfer(
        999,
        cash_id,
        bank_id,
        2000,
        "2026-12-22",
    )

    assert result is False

def test_update_transfer_returns_false_for_deleted_transfer(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        1000,
        "2026-12-20",
    )

    with db.get_connection() as connection:
        connection.execute(
            """
            UPDATE finance_account_transfers
            SET is_deleted = 1
            WHERE id = ?
            """,
            (transfer_id,),
        )

    result = transfer_service.update_transfer(
        transfer_id,
        bank_id,
        cash_id,
        5000,
        "2026-12-22",
    )

    assert result is False

def test_delete_transfer(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        3000,
        "2026-12-22",
    )

    result = transfer_service.delete_transfer(transfer_id)

    assert result is True

    with db.get_connection() as connection:
        transfer = connection.execute(
            """
            SELECT *
            FROM finance_account_transfers
            WHERE id = ?
            """,
            (transfer_id,),
        ).fetchone()

    assert transfer is not None
    assert transfer["is_deleted"] == 1

def test_delete_transfer_recalculates_account_balances(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        3000,
        "2026-12-22",
    )

    transfer_service.delete_transfer(transfer_id)

    assert account_service.get_account_balance(cash_id) == 10000
    assert account_service.get_account_balance(bank_id) == 20000
    assert account_service.get_total_available_balance() == 30000

def test_delete_transfer_returns_false_when_already_deleted(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        3000,
        "2026-12-22",
    )

    assert transfer_service.delete_transfer(transfer_id) is True
    assert transfer_service.delete_transfer(transfer_id) is False

def test_delete_transfer_updates_transfer_history(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        3000,
        "2026-12-22",
    )

    transfer_service.delete_transfer(transfer_id)

    active_transfers = transfer_service.get_transfers()
    all_transfers = transfer_service.get_transfers(include_deleted=True)

    assert len(active_transfers) == 0
    assert len(all_transfers) == 1
    assert all_transfers[0]["id"] == transfer_id
    assert all_transfers[0]["is_deleted"] == 1

def test_restore_transfer(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        3000,
        "2026-12-22",
    )

    transfer_service.delete_transfer(transfer_id)

    result = transfer_service.restore_transfer(transfer_id)

    assert result is True

    with db.get_connection() as connection:
        transfer = connection.execute(
            """
            SELECT *
            FROM finance_account_transfers
            WHERE id = ?
            """,
            (transfer_id,),
        ).fetchone()

    assert transfer["is_deleted"] == 0

def test_restore_transfer_recalculates_account_balances(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        3000,
        "2026-12-22",
    )

    transfer_service.delete_transfer(transfer_id)

    assert account_service.get_account_balance(cash_id) == 10000
    assert account_service.get_account_balance(bank_id) == 20000

    transfer_service.restore_transfer(transfer_id)

    assert account_service.get_account_balance(cash_id) == 7000
    assert account_service.get_account_balance(bank_id) == 23000
    assert account_service.get_total_available_balance() == 30000

def test_restore_transfer_returns_false_when_already_active(finance_database):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        3000,
        "2026-12-22",
    )

    result = transfer_service.restore_transfer(transfer_id)

    assert result is False

def test_restore_transfer_returns_false_for_missing_transfer(finance_database):
    result = transfer_service.restore_transfer(999)

    assert result is False

@pytest.mark.parametrize(
    "transfer_date",
    [
        "2026-02-30",
        "2026-13-01",
        "2026-00-10",
        "not-a-date",
        "22-12-2026",
    ],
)
def test_create_transfer_rejects_invalid_date_format(
    finance_database,
    transfer_date,
):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    with pytest.raises(ValueError, match="valid YYYY-MM-DD date"):
        transfer_service.create_transfer(
            cash_id,
            bank_id,
            1000,
            transfer_date,
        )

@pytest.mark.parametrize(
    "transfer_date",
    [
        "2026-02-30",
        "2026-13-01",
        "2026-00-10",
        "not-a-date",
        "22-12-2026",
    ],
)
def test_update_transfer_rejects_invalid_date_format(
    finance_database,
    transfer_date,
):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        1000,
        "2026-12-22",
    )

    with pytest.raises(ValueError, match="valid YYYY-MM-DD date"):
        transfer_service.update_transfer(
            transfer_id,
            cash_id,
            bank_id,
            1000,
            transfer_date,
        )

@pytest.mark.parametrize(
    "description",
    [123, True, [], {}],
)
def test_create_transfer_rejects_non_text_description(
    finance_database,
    description,
):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    with pytest.raises(
        ValueError,
        match="Transfer description must be text",
    ):
        transfer_service.create_transfer(
            cash_id,
            bank_id,
            1000,
            "2026-12-22",
            description,
        )

@pytest.mark.parametrize(
    "description",
    [123, True, [], {}],
)
def test_update_transfer_rejects_non_text_description(
    finance_database,
    description,
):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        1000,
        "2026-12-22",
    )

    with pytest.raises(
        ValueError,
        match="Transfer description must be text",
    ):
        transfer_service.update_transfer(
            transfer_id,
            cash_id,
            bank_id,
            1000,
            "2026-12-22",
            description,
        )

def test_create_transfer_rejects_amount_exceeding_balance(
    finance_database,
):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    with pytest.raises(
        ValueError,
        match="Insufficient account balance",
    ):
        transfer_service.create_transfer(
            cash_id,
            bank_id,
            15000,
            "2026-12-22",
        )

    assert account_service.get_account_balance(cash_id) == 10000
    assert account_service.get_account_balance(bank_id) == 20000
    assert transfer_service.get_transfers() == []

def test_update_transfer_allows_editing_without_double_counting(
    finance_database,
):
    from app.modules.finance import account_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 20000)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        4000,
        "2026-12-22",
    )

    updated = transfer_service.update_transfer(
        transfer_id,
        cash_id,
        bank_id,
        8000,
        "2026-12-22",
    )

    assert updated is True
    assert account_service.get_account_balance(cash_id) == 2000
    assert account_service.get_account_balance(bank_id) == 28000

def test_update_transfer_rejects_change_making_balance_negative(
    finance_database,
):
    from app.modules.finance import account_service, transaction_service

    cash_id = account_service.create_account("Cash", "cash", 10000)
    bank_id = account_service.create_account("Bank", "bank", 0)

    transfer_id = transfer_service.create_transfer(
        cash_id,
        bank_id,
        5000,
        "2026-12-22",
    )

    transaction_service.create_transaction(
        "expense",
        4000,
        "Expenses",
        bank_id,
        "2026-12-23",
    )

    with pytest.raises(
        ValueError,
        match="Insufficient account balance",
    ):
        transfer_service.update_transfer(
            transfer_id,
            cash_id,
            bank_id,
            11000,
            "2026-12-22",
        )

    assert account_service.get_account_balance(cash_id) == 5000
    assert account_service.get_account_balance(bank_id) == 1000

    with pytest.raises(
        ValueError,
        match="Insufficient account balance",
    ):
        transfer_service.update_transfer(
            transfer_id,
            cash_id,
            bank_id,
            2000,
            "2026-12-22",
        )

    assert account_service.get_account_balance(cash_id) == 5000
    assert account_service.get_account_balance(bank_id) == 1000
