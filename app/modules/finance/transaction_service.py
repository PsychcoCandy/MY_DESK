from app.database import db
from app.modules.finance import account_service


INCOME_CATEGORIES = [
    "Job",
    "Tuition",
    "Stock Profits",
    "Mutual Fund Profits",
    "Other Income",
]

EXPENSE_CATEGORIES = [
    "Food",
    "Travel",
    "Shopping / Purchases",
    "Expenses",
    "Other",
]

def create_transaction(
    transaction_type,
    amount,
    category,
    account_id,
    transaction_date,
    description=None,
):
    if transaction_type not in ("income", "expense"):
        raise ValueError("Transaction type must be income or expense.")

    if (
        not isinstance(amount, int)
        or isinstance(amount, bool)
        or amount <= 0
    ):
        raise ValueError("Amount must be a positive integer.")

    if not isinstance(category, str):
        raise ValueError("Invalid transaction category.")

    category = category.strip()

    allowed_categories = (
        INCOME_CATEGORIES
        if transaction_type == "income"
        else EXPENSE_CATEGORIES
    )

    if category not in allowed_categories:
        raise ValueError("Invalid transaction category.")

    if not isinstance(transaction_date, str):
        raise ValueError("Transaction date must be a valid YYYY-MM-DD date.")

    from datetime import date

    try:
        date.fromisoformat(transaction_date)
    except ValueError:
        raise ValueError(
            "Transaction date must be a valid YYYY-MM-DD date."
        )

    if description is not None and not isinstance(description, str):
        raise ValueError("Transaction description must be text.")

    with db.get_connection() as connection:
        account = connection.execute(
            """
            SELECT id, is_active
            FROM finance_accounts
            WHERE id = ?
            """,
            (account_id,),
        ).fetchone()

        if account is None:
            raise ValueError("Account does not exist.")

        if not account["is_active"]:
            raise ValueError("Cannot use an inactive account.")

        if transaction_type == "expense":
            account_service.ensure_sufficient_balance(
                connection, account_id, amount
            )

        cursor = connection.execute(
            """
            INSERT INTO finance_transactions (
                transaction_type,
                amount,
                category,
                description,
                transaction_date,
                account_id
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                transaction_type,
                amount,
                category,
                description,
                transaction_date,
                account_id,
            ),
        )

        return cursor.lastrowid

def get_transactions(include_deleted=False):
    with db.get_connection() as connection:
        if include_deleted:
            transactions = connection.execute(
                """
                SELECT *
                FROM finance_transactions
                ORDER BY transaction_date DESC, id DESC
                """
            ).fetchall()
        else:
            transactions = connection.execute(
                """
                SELECT *
                FROM finance_transactions
                WHERE is_deleted = 0
                ORDER BY transaction_date DESC, id DESC
                """
            ).fetchall()

        return [dict(transaction) for transaction in transactions]

def get_deleted_transactions():
    with db.get_connection() as connection:
        transactions = connection.execute(
            """
            SELECT *
            FROM finance_transactions
            WHERE is_deleted = 1
            ORDER BY transaction_date DESC, id DESC
            """
        ).fetchall()

        return [dict(transaction) for transaction in transactions]

def update_transaction(
    transaction_id,
    transaction_type,
    amount,
    category,
    account_id,
    transaction_date,
    description=None,
):
    from datetime import date

    if transaction_type not in ("income", "expense"):
        raise ValueError("Transaction type must be income or expense.")

    if (
        not isinstance(amount, int)
        or isinstance(amount, bool)
        or amount <= 0
    ):
        raise ValueError("Amount must be a positive integer.")

    if not isinstance(category, str):
        raise ValueError("Invalid transaction category.")

    category = category.strip()

    allowed_categories = (
        INCOME_CATEGORIES
        if transaction_type == "income"
        else EXPENSE_CATEGORIES
    )

    if category not in allowed_categories:
        raise ValueError("Invalid transaction category.")

    try:
        date.fromisoformat(transaction_date)
    except (ValueError, TypeError):
        raise ValueError(
            "Transaction date must be a valid YYYY-MM-DD date."
        )

    if description is not None and not isinstance(description, str):
        raise ValueError("Transaction description must be text.")

    with db.get_connection() as connection:
        account = connection.execute(
            """
            SELECT id, is_active
            FROM finance_accounts
            WHERE id = ?
            """,
            (account_id,),
        ).fetchone()

        if account is None:
            raise ValueError("Account does not exist.")

        if not account["is_active"]:
            raise ValueError("Cannot use an inactive account.")

        existing = connection.execute(
            """
            SELECT account_id
            FROM finance_transactions
            WHERE id = ?
            AND is_deleted = 0
            """,
            (transaction_id,),
        ).fetchone()

        if existing is None:
            return False

        affected_accounts = {existing["account_id"], account_id}
        previous_balances = {
            acct_id: account_service.get_account_balance(
                acct_id, connection=connection
            )
            for acct_id in affected_accounts
        }

        cursor = connection.execute(
            """
            UPDATE finance_transactions
            SET
                transaction_type = ?,
                amount = ?,
                category = ?,
                account_id = ?,
                transaction_date = ?,
                description = ?
            WHERE id = ?
            AND is_deleted = 0
            """,
            (
                transaction_type,
                amount,
                category,
                account_id,
                transaction_date,
                description,
                transaction_id,
            ),
        )

        if cursor.rowcount > 0:
            account_service.ensure_non_negative_balances(
                connection, affected_accounts, previous_balances
            )

        return cursor.rowcount > 0

def delete_transaction(transaction_id):
    with db.get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE finance_transactions
            SET is_deleted = 1
            WHERE id = ?
            AND is_deleted = 0
            """,
            (transaction_id,),
        )

        return cursor.rowcount > 0

def restore_transaction(transaction_id):
    with db.get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE finance_transactions
            SET is_deleted = 0
            WHERE id = ?
            AND is_deleted = 1
            """,
            (transaction_id,),
        )

        return cursor.rowcount > 0

def permanently_delete_transaction(transaction_id):
    with db.get_connection() as connection:
        cursor = connection.execute(
            """
            DELETE FROM finance_transactions
            WHERE id = ?
            AND is_deleted = 1
            """,
            (transaction_id,),
        )

        return cursor.rowcount > 0
