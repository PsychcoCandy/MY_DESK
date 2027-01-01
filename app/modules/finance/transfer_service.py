from datetime import date

from app.database import db
from app.modules.finance import account_service


def create_transfer(
    from_account_id,
    to_account_id,
    amount,
    transfer_date,
    description=None,
):
    """Create a transfer between two financial accounts."""

    if from_account_id == to_account_id:
        raise ValueError("Source and destination accounts must be different.")

    if (
        not isinstance(amount, int)
        or isinstance(amount, bool)
        or amount <= 0
    ):
        raise ValueError("Transfer amount must be a positive integer.")

    try:
         date.fromisoformat(transfer_date)
    except (ValueError, TypeError):
         raise ValueError("Transfer date must be a valid YYYY-MM-DD date.")

    if description is not None and not isinstance(description, str):
        raise ValueError("Transfer description must be text.")

    with db.get_connection() as connection:
        accounts = connection.execute(
            """
            SELECT id, is_active
            FROM finance_accounts
            WHERE id IN (?, ?)
            """,
            (from_account_id, to_account_id),
        ).fetchall()

        if len(accounts) != 2:
            raise ValueError("Both accounts must exist.")

        if any(not account["is_active"] for account in accounts):
            raise ValueError("Both accounts must be active.")

        account_service.ensure_sufficient_balance(
            connection, from_account_id, amount
        )

        cursor = connection.execute(
            """
            INSERT INTO finance_account_transfers (
                from_account_id,
                to_account_id,
                amount,
                transfer_date,
                description
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                from_account_id,
                to_account_id,
                amount,
                transfer_date.strip(),
                description,
            ),
        )

        return cursor.lastrowid

def get_transfers(include_deleted=False):
    """Return transfer history."""

    query = """
        SELECT *
        FROM finance_account_transfers
    """

    if not include_deleted:
        query += " WHERE is_deleted = 0"

    query += " ORDER BY transfer_date DESC, id DESC"

    with db.get_connection() as connection:
        return connection.execute(query).fetchall()

def update_transfer(
    transfer_id,
    from_account_id,
    to_account_id,
    amount,
    transfer_date,
    description=None,
):
    """Update an existing transfer."""

    if from_account_id == to_account_id:
        raise ValueError("Source and destination accounts must be different.")

    if (
        not isinstance(amount, int)
        or isinstance(amount, bool)
        or amount <= 0
    ):
        raise ValueError("Transfer amount must be a positive integer.")

    try:
        date.fromisoformat(transfer_date)
    except (ValueError, TypeError):
        raise ValueError("Transfer date must be a valid YYYY-MM-DD date.")

    if description is not None and not isinstance(description, str):
        raise ValueError("Transfer description must be text.")

    with db.get_connection() as connection:
        accounts = connection.execute(
            """
            SELECT id, is_active
            FROM finance_accounts
            WHERE id IN (?, ?)
            """,
            (from_account_id, to_account_id),
        ).fetchall()

        if len(accounts) != 2:
            raise ValueError("Both accounts must exist.")

        if any(not account["is_active"] for account in accounts):
            raise ValueError("Both accounts must be active.")

        existing = connection.execute(
            """
            SELECT from_account_id, to_account_id
            FROM finance_account_transfers
            WHERE id = ?
                AND is_deleted = 0
            """,
            (transfer_id,),
        ).fetchone()

        if existing is None:
            return False

        affected_accounts = {
            existing["from_account_id"],
            existing["to_account_id"],
            from_account_id,
            to_account_id,
        }
        previous_balances = {
            acct_id: account_service.get_account_balance(
                acct_id, connection=connection
            )
            for acct_id in affected_accounts
        }

        cursor = connection.execute(
            """
            UPDATE finance_account_transfers
            SET
                from_account_id = ?,
                to_account_id = ?,
                amount = ?,
                transfer_date = ?,
                description = ?
            WHERE id = ?
                AND is_deleted = 0
            """,
            (
                from_account_id,
                to_account_id,
                amount,
                transfer_date.strip(),
                description,
                transfer_id,
            ),
        )

        if cursor.rowcount > 0:
            account_service.ensure_non_negative_balances(
                connection, affected_accounts, previous_balances
            )

        return cursor.rowcount > 0

def delete_transfer(transfer_id):
    """Soft-delete an existing transfer."""

    with db.get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE finance_account_transfers
            SET is_deleted = 1
            WHERE id = ?
                AND is_deleted = 0
            """,
            (transfer_id,),
        )

        return cursor.rowcount > 0

def restore_transfer(transfer_id):
    """Restore a soft-deleted transfer."""

    with db.get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE finance_account_transfers
            SET is_deleted = 0
            WHERE id = ?
                AND is_deleted = 1
            """,
            (transfer_id,),
        )

        return cursor.rowcount > 0
