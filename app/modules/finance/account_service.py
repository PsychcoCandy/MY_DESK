from app.database import db


def create_account(account_name, account_type, opening_balance=0):
    """Create a new cash or bank account."""

    if not isinstance(account_name, str):
        raise ValueError("Account name must be text.")

    account_name = account_name.strip()

    if not account_name:
        raise ValueError("Account name cannot be empty.")

    if account_type not in ("cash", "bank"):
        raise ValueError("Account type must be cash or bank.")

    if (
        not isinstance(opening_balance, int)
        or isinstance(opening_balance, bool)
        or opening_balance < 0
    ):
        raise ValueError("Opening balance must be a non-negative integer.")

    with db.get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO finance_accounts (
                account_name,
                account_type,
                opening_balance
            )
            VALUES (?, ?, ?)
            """,
            (account_name, account_type, opening_balance),
        )

        return cursor.lastrowid

def get_accounts(active_only=False):
    """Return financial accounts."""

    query = """
        SELECT *
        FROM finance_accounts
    """

    if active_only:
        query += " WHERE is_active = 1"

    query += " ORDER BY account_name COLLATE NOCASE"

    with db.get_connection() as connection:
        return connection.execute(query).fetchall()

def update_account(account_id, account_name, account_type, opening_balance):
    """Update an existing financial account."""

    if not isinstance(account_name, str):
        raise ValueError("Account name must be text.")

    account_name = account_name.strip()

    if not account_name:
        raise ValueError("Account name cannot be empty.")

    if account_type not in ("cash", "bank"):
        raise ValueError("Account type must be cash or bank.")

    if (
        not isinstance(opening_balance, int)
        or isinstance(opening_balance, bool)
        or opening_balance < 0
    ):
        raise ValueError("Opening balance must be a non-negative integer.")

    with db.get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE finance_accounts
            SET
                account_name = ?,
                account_type = ?,
                opening_balance = ?
            WHERE id = ?
            """,
            (account_name, account_type, opening_balance, account_id),
        )

        return cursor.rowcount > 0

def set_account_active(account_id, is_active):
    """Activate or deactivate a financial account."""

    if not isinstance(is_active, bool):
        raise ValueError("is_active must be True or False.")

    with db.get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE finance_accounts
            SET is_active = ?
            WHERE id = ?
            """,
            (int(is_active), account_id),
        )

        return cursor.rowcount > 0

def _calculate_account_balance(connection, account_id):
    """Calculate an account balance using an existing database connection."""

    account = connection.execute(
        """
        SELECT opening_balance
        FROM finance_accounts
        WHERE id = ?
        """,
        (account_id,),
    ).fetchone()

    if account is None:
        return None

    balance = account["opening_balance"]

    transaction_totals = connection.execute(
        """
        SELECT
            COALESCE(
                SUM(
                    CASE
                        WHEN transaction_type = 'income'
                            THEN amount
                        WHEN transaction_type = 'expense'
                            THEN -amount
                        ELSE 0
                    END
                ),
                0
            ) AS total
        FROM finance_transactions
        WHERE account_id = ?
            AND is_deleted = 0
        """,
        (account_id,),
    ).fetchone()

    transfer_totals = connection.execute(
        """
        SELECT
            COALESCE(SUM(
                CASE
                    WHEN to_account_id = ? THEN amount
                    WHEN from_account_id = ? THEN -amount
                    ELSE 0
                END
            ), 0) AS total
        FROM finance_account_transfers
        WHERE (
            to_account_id = ?
            OR from_account_id = ?
        )
            AND is_deleted = 0
        """,
        (account_id, account_id, account_id, account_id),
    ).fetchone()

    investment_totals = connection.execute(
        """
        SELECT
            COALESCE(SUM(
                CASE
                    WHEN transaction_type = 'sale' THEN amount
                    WHEN transaction_type = 'purchase' THEN -amount
                    ELSE 0
                END
            ), 0) AS total
        FROM finance_investment_transactions
        WHERE account_id = ?
            AND is_deleted = 0
        """,
        (account_id,),
    ).fetchone()

    balance += transaction_totals["total"]
    balance += transfer_totals["total"]
    balance += investment_totals["total"]

    return balance


def get_account_balance(account_id, connection=None):
    """Calculate the current balance of a financial account."""

    if connection is not None:
        return _calculate_account_balance(connection, account_id)

    with db.get_connection() as new_connection:
        return _calculate_account_balance(new_connection, account_id)


def ensure_sufficient_balance(connection, account_id, amount):
    """Raise ValueError if spending amount would make the account balance negative."""

    balance = _calculate_account_balance(connection, account_id)
    if balance is not None and amount > balance:
        raise ValueError(
            f"Insufficient account balance (available: ₹{balance:,})."
        )


def ensure_non_negative_balances(
    connection,
    account_ids,
    previous_balances=None,
):
    """Raise ValueError if an update makes or worsens a negative account balance."""

    for account_id in dict.fromkeys(account_ids):
        balance = _calculate_account_balance(connection, account_id)
        if balance is None:
            continue

        previous = (
            previous_balances.get(account_id, balance)
            if previous_balances is not None
            else 0
        )

        if balance < 0 and (previous_balances is None or balance < previous):
            raise ValueError(
                "Insufficient account balance: this update would make "
                "the account balance negative."
            )

def get_total_available_balance():
    """Calculate the combined balance of all financial accounts."""

    accounts = get_accounts()

    total_balance = sum(
        get_account_balance(account["id"])
        for account in accounts
    )

    return total_balance
