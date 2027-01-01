import math
from app.database import db
from app.modules.finance import account_service


INVESTMENT_TYPES = [
    "stocks",
    "mutual_funds",
    "fixed_deposit",
    "other",
]


def create_investment(investment_type, investment_name, description=None):
    if investment_type not in INVESTMENT_TYPES:
        raise ValueError("Invalid investment type.")

    if not isinstance(investment_name, str):
        raise ValueError("Investment name must be text.")

    investment_name = investment_name.strip()

    if not investment_name:
        raise ValueError("Investment name cannot be empty.")

    if description is not None and not isinstance(description, str):
        raise ValueError("Investment description must be text.")

    with db.get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO finance_investments (
                investment_type,
                investment_name,
                description
            )
            VALUES (?, ?, ?)
            """,
            (
                investment_type,
                investment_name,
                description,
            ),
        )

        return cursor.lastrowid

def get_investments(investment_type=None):
    with db.get_connection() as connection:
        if investment_type is None:
            investments = connection.execute(
                """
                SELECT *
                FROM finance_investments
                ORDER BY investment_type, investment_name, id
                """
            ).fetchall()
        else:
            if investment_type not in INVESTMENT_TYPES:
                raise ValueError("Invalid investment type.")

            investments = connection.execute(
                """
                SELECT *
                FROM finance_investments
                WHERE investment_type = ?
                ORDER BY investment_name, id
                """,
                (investment_type,),
            ).fetchall()

        return [dict(investment) for investment in investments]

def update_investment(
    investment_id,
    investment_type,
    investment_name,
    description=None,
):
    if investment_type not in INVESTMENT_TYPES:
        raise ValueError("Invalid investment type.")

    if not isinstance(investment_name, str):
        raise ValueError("Investment name must be text.")

    investment_name = investment_name.strip()

    if not investment_name:
        raise ValueError("Investment name cannot be empty.")

    if description is not None and not isinstance(description, str):
        raise ValueError("Investment description must be text.")

    with db.get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE finance_investments
            SET investment_type = ?,
                investment_name = ?,
                description = ?
            WHERE id = ?
            """,
            (
                investment_type,
                investment_name,
                description,
                investment_id,
            ),
        )

        return cursor.rowcount > 0

def create_investment_transaction(
    investment_id,
    account_id,
    transaction_type,
    quantity,
    amount,
    transaction_date,
    realized_profit_loss=0,
    description=None,
):
    from datetime import date

    if transaction_type not in ("purchase", "sale"):
        raise ValueError("Invalid investment transaction type.")

    if (
        not isinstance(quantity, (int, float))
        or isinstance(quantity, bool)
        or not math.isfinite(quantity)
        or quantity <= 0
    ):
        raise ValueError("Quantity must be a positive number.")

    if (
        not isinstance(amount, int)
        or isinstance(amount, bool)
        or amount <= 0
    ):
        raise ValueError("Amount must be a positive integer.")

    if (
        not isinstance(realized_profit_loss, int)
        or isinstance(realized_profit_loss, bool)
    ):
        raise ValueError("Realized profit/loss must be an integer.")

    if transaction_type == "purchase" and realized_profit_loss != 0:
        raise ValueError("Purchase profit/loss must be zero.")

    if not isinstance(transaction_date, str):
        raise ValueError("Transaction date must be a valid YYYY-MM-DD date.")

    try:
        parsed_date = date.fromisoformat(transaction_date)
    except ValueError:
        raise ValueError(
            "Transaction date must be a valid YYYY-MM-DD date."
        )

    if parsed_date.isoformat() != transaction_date:
        raise ValueError(
            "Transaction date must be a valid YYYY-MM-DD date."
        )

    if description is not None and not isinstance(description, str):
        raise ValueError("Investment transaction description must be text.")

    with db.get_connection() as connection:
        investment = connection.execute(
            """
            SELECT id
            FROM finance_investments
            WHERE id = ?
            """,
            (investment_id,),
        ).fetchone()

        if investment is None:
            raise ValueError("Investment does not exist.")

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

        if transaction_type == "sale":
            holdings = connection.execute(
                """
                SELECT COALESCE(
                    SUM(
                        CASE
                            WHEN transaction_type = 'purchase'
                                THEN quantity
                            WHEN transaction_type = 'sale'
                                THEN -quantity
                            ELSE 0
                        END
                    ),
                    0
                ) AS available_quantity
                FROM finance_investment_transactions
                WHERE investment_id = ?
                AND is_deleted = 0
                """,
                (investment_id,),
            ).fetchone()

            if quantity > holdings["available_quantity"]:
                raise ValueError(
                    "Sale quantity exceeds available holdings."
                )

        if transaction_type == "purchase":
            account_service.ensure_sufficient_balance(
                connection, account_id, amount
            )

        cursor = connection.execute(
            """
            INSERT INTO finance_investment_transactions (
                investment_id,
                account_id,
                transaction_type,
                quantity,
                amount,
                realized_profit_loss,
                transaction_date,
                description
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                investment_id,
                account_id,
                transaction_type,
                quantity,
                amount,
                realized_profit_loss,
                transaction_date,
                description,
            ),
        )

        return cursor.lastrowid

def get_investment_transactions(
    investment_id=None,
    include_deleted=False,
):
    query = """
        SELECT *
        FROM finance_investment_transactions
    """
    conditions = []
    parameters = []

    if investment_id is not None:
        conditions.append("investment_id = ?")
        parameters.append(investment_id)

    if not include_deleted:
        conditions.append("is_deleted = 0")

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY transaction_date DESC, id DESC"

    with db.get_connection() as connection:
        rows = connection.execute(
            query,
            parameters,
        ).fetchall()

    return [dict(row) for row in rows]

def update_investment_transaction(
    transaction_id,
    investment_id,
    account_id,
    transaction_type,
    quantity,
    amount,
    transaction_date,
    realized_profit_loss=0,
    description=None,
):
    from datetime import date

    if transaction_type not in ("purchase", "sale"):
        raise ValueError("Invalid investment transaction type.")

    if (
        not isinstance(quantity, (int, float))
        or isinstance(quantity, bool)
        or not math.isfinite(quantity)
        or quantity <= 0
    ):
        raise ValueError("Quantity must be a positive number.")

    if (
        not isinstance(amount, int)
        or isinstance(amount, bool)
        or amount <= 0
    ):
        raise ValueError("Amount must be a positive integer.")

    if (
        not isinstance(realized_profit_loss, int)
        or isinstance(realized_profit_loss, bool)
    ):
        raise ValueError("Realized profit/loss must be an integer.")

    if transaction_type == "purchase" and realized_profit_loss != 0:
        raise ValueError("Purchase profit/loss must be zero.")

    if not isinstance(transaction_date, str):
        raise ValueError("Transaction date must be a valid YYYY-MM-DD date.")

    try:
        parsed_date = date.fromisoformat(transaction_date)
    except ValueError:
        raise ValueError(
            "Transaction date must be a valid YYYY-MM-DD date."
        )

    if parsed_date.isoformat() != transaction_date:
        raise ValueError(
            "Transaction date must be a valid YYYY-MM-DD date."
        )

    if description is not None and not isinstance(description, str):
        raise ValueError("Investment transaction description must be text.")

    with db.get_connection() as connection:
        investment = connection.execute(
            """
            SELECT id
            FROM finance_investments
            WHERE id = ?
            """,
            (investment_id,),
        ).fetchone()

        if investment is None:
            raise ValueError("Investment does not exist.")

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

        existing_transaction = connection.execute(
            """
            SELECT id, investment_id, account_id, transaction_type, quantity
            FROM finance_investment_transactions
            WHERE id = ?
              AND is_deleted = 0
            """,
            (transaction_id,),
        ).fetchone()

        if existing_transaction is None:
            return False

        original_investment_id = existing_transaction["investment_id"]
        original_transaction_type = existing_transaction["transaction_type"]

        # Validate the original investment when moving a purchase.
        if (
            original_transaction_type == "purchase"
            and original_investment_id != investment_id
        ):
            original_holdings = connection.execute(
                """
                SELECT COALESCE(
                    SUM(
                        CASE
                            WHEN transaction_type = 'purchase' THEN quantity
                            WHEN transaction_type = 'sale' THEN -quantity
                        END
                    ), 0
                ) AS available_quantity
                FROM finance_investment_transactions
                WHERE investment_id = ?
                  AND is_deleted = 0
                  AND id != ?
                """,
                (original_investment_id, transaction_id),
            ).fetchone()

            if original_holdings["available_quantity"] < 0:
                raise ValueError(
                    "Moving purchase would create negative holdings "
                    "in the original investment."
                )

        # Validate the target investment.
        holdings = connection.execute(
            """
            SELECT COALESCE(
                SUM(
                    CASE
                        WHEN transaction_type = 'purchase' THEN quantity
                        WHEN transaction_type = 'sale' THEN -quantity
                    END
                ), 0
            ) AS available_quantity
            FROM finance_investment_transactions
            WHERE investment_id = ?
              AND is_deleted = 0
              AND id != ?
            """,
            (investment_id, transaction_id),
        ).fetchone()

        available_quantity = holdings["available_quantity"]

        resulting_quantity = available_quantity

        if transaction_type == "purchase":
            resulting_quantity += quantity
        else:
            resulting_quantity -= quantity

        if resulting_quantity < 0:
            if transaction_type == "sale":
                raise ValueError(
                    "Sale quantity exceeds available holdings."
                )

            raise ValueError(
                "Purchase update would create negative holdings."
            )

        affected_accounts = {existing_transaction["account_id"], account_id}
        previous_balances = {
            acct_id: account_service.get_account_balance(
                acct_id, connection=connection
            )
            for acct_id in affected_accounts
        }

        cursor = connection.execute(
            """
            UPDATE finance_investment_transactions
            SET investment_id = ?,
                account_id = ?,
                transaction_type = ?,
                quantity = ?,
                amount = ?,
                realized_profit_loss = ?,
                transaction_date = ?,
                description = ?
            WHERE id = ?
              AND is_deleted = 0
            """,
            (
                investment_id,
                account_id,
                transaction_type,
                quantity,
                amount,
                realized_profit_loss,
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

def delete_investment_transaction(transaction_id):
    with db.get_connection() as connection:
        transaction = connection.execute(
            """
            SELECT investment_id, transaction_type, quantity
            FROM finance_investment_transactions
            WHERE id = ?
              AND is_deleted = 0
            """,
            (transaction_id,),
        ).fetchone()

        if transaction is None:
            return False

        if transaction["transaction_type"] == "purchase":
            holdings = connection.execute(
                """
                SELECT COALESCE(
                    SUM(
                        CASE
                            WHEN transaction_type = 'purchase' THEN quantity
                            WHEN transaction_type = 'sale' THEN -quantity
                        END
                    ), 0
                ) AS available_quantity
                FROM finance_investment_transactions
                WHERE investment_id = ?
                  AND is_deleted = 0
                  AND id != ?
                """,
                (transaction["investment_id"], transaction_id),
            ).fetchone()

            if holdings["available_quantity"] < 0:
                raise ValueError(
                    "Cannot delete purchase because existing sales "
                    "would exceed available holdings."
                )

        cursor = connection.execute(
            """
            UPDATE finance_investment_transactions
            SET is_deleted = 1
            WHERE id = ?
              AND is_deleted = 0
            """,
            (transaction_id,),
        )

        return cursor.rowcount > 0

def restore_investment_transaction(transaction_id):
    with db.get_connection() as connection:
        transaction = connection.execute(
            """
            SELECT investment_id, transaction_type, quantity
            FROM finance_investment_transactions
            WHERE id = ?
              AND is_deleted = 1
            """,
            (transaction_id,),
        ).fetchone()

        if transaction is None:
            return False

        if transaction["transaction_type"] == "sale":
            holdings = connection.execute(
                """
                SELECT COALESCE(
                    SUM(
                        CASE
                            WHEN transaction_type = 'purchase' THEN quantity
                            WHEN transaction_type = 'sale' THEN -quantity
                        END
                    ), 0
                ) AS available_quantity
                FROM finance_investment_transactions
                WHERE investment_id = ?
                  AND is_deleted = 0
                """,
                (transaction["investment_id"],),
            ).fetchone()

            if transaction["quantity"] > holdings["available_quantity"]:
                raise ValueError(
                    "Cannot restore sale because it exceeds available holdings."
                )

        cursor = connection.execute(
            """
            UPDATE finance_investment_transactions
            SET is_deleted = 0
            WHERE id = ?
              AND is_deleted = 1
            """,
            (transaction_id,),
        )

        return cursor.rowcount > 0

def create_investment_valuation(
    investment_id,
    current_value,
    valuation_date,
    notes=None,
):
    from datetime import date

    if (
        not isinstance(current_value, int)
        or isinstance(current_value, bool)
        or current_value < 0
    ):
        raise ValueError("Current value must be a non-negative integer.")

    if not isinstance(valuation_date, str):
        raise ValueError("Valuation date must be text.")

    try:
        parsed_date = date.fromisoformat(valuation_date)
    except ValueError:
        raise ValueError("Invalid valuation date.")

    if parsed_date.isoformat() != valuation_date:
        raise ValueError("Invalid valuation date.")

    if notes is not None and not isinstance(notes, str):
        raise ValueError("Valuation notes must be text.")

    with db.get_connection() as connection:
        investment = connection.execute(
            "SELECT id FROM finance_investments WHERE id = ?",
            (investment_id,),
        ).fetchone()

        if investment is None:
            raise ValueError("Investment does not exist.")

        cursor = connection.execute(
            """
            INSERT INTO finance_investment_valuations (
                investment_id,
                current_value,
                valuation_date,
                notes
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                investment_id,
                current_value,
                valuation_date,
                notes.strip() if notes else None,
            ),
        )

        return cursor.lastrowid

def get_investment_valuations(investment_id):
    with db.get_connection() as connection:
        investment = connection.execute(
            "SELECT id FROM finance_investments WHERE id = ?",
            (investment_id,),
        ).fetchone()

        if investment is None:
            raise ValueError("Investment does not exist.")

        rows = connection.execute(
            """
            SELECT *
            FROM finance_investment_valuations
            WHERE investment_id = ?
            ORDER BY valuation_date DESC, id DESC
            """,
            (investment_id,),
        ).fetchall()

        return [dict(row) for row in rows]

def get_investment_summary(investment_id):
    with db.get_connection() as connection:
        investment = connection.execute(
            "SELECT id FROM finance_investments WHERE id = ?",
            (investment_id,),
        ).fetchone()

        if investment is None:
            raise ValueError("Investment does not exist.")

        transactions = connection.execute(
            """
            SELECT
                COALESCE(SUM(
                    CASE WHEN transaction_type = 'purchase'
                    THEN quantity ELSE 0 END
                ), 0) AS total_purchased_quantity,

                COALESCE(SUM(
                    CASE WHEN transaction_type = 'sale'
                    THEN quantity ELSE 0 END
                ), 0) AS total_sold_quantity,

                COALESCE(SUM(
                    CASE WHEN transaction_type = 'purchase'
                    THEN amount ELSE 0 END
                ), 0) AS total_purchase_amount,

                COALESCE(SUM(
                    CASE WHEN transaction_type = 'sale'
                    THEN realized_profit_loss ELSE 0 END
                ), 0) AS realized_profit_loss

            FROM finance_investment_transactions
            WHERE investment_id = ?
              AND is_deleted = 0
            """,
            (investment_id,),
        ).fetchone()

        valuation = connection.execute(
            """
            SELECT current_value, valuation_date
            FROM finance_investment_valuations
            WHERE investment_id = ?
            ORDER BY valuation_date DESC, id DESC
            LIMIT 1
            """,
            (investment_id,),
        ).fetchone()

        purchased = transactions["total_purchased_quantity"]
        sold = transactions["total_sold_quantity"]
        remaining_quantity = purchased - sold
        purchase_amount = transactions["total_purchase_amount"]

        average_cost = (
            purchase_amount / purchased if purchased > 0 else 0
        )

        if remaining_quantity <= 0:
            current_value = 0
        elif valuation is None:
            current_value = average_cost * remaining_quantity
        else:
            sold_after = connection.execute(
                """
                SELECT COALESCE(SUM(quantity), 0) AS sold_after
                FROM finance_investment_transactions
                WHERE investment_id = ?
                  AND transaction_type = 'sale'
                  AND is_deleted = 0
                  AND transaction_date > ?
                """,
                (investment_id, valuation["valuation_date"]),
            ).fetchone()["sold_after"]

            if sold_after > 0:
                current_value = (
                    valuation["current_value"]
                    * (
                        remaining_quantity
                        / (remaining_quantity + sold_after)
                    )
                )
            else:
                current_value = valuation["current_value"]

        return {
            "investment_id": investment_id,
            "total_purchased_quantity": purchased,
            "total_sold_quantity": sold,
            "remaining_quantity": remaining_quantity,
            "total_purchase_amount": purchase_amount,
            "average_purchase_cost": average_cost,
            "current_value": current_value,
            "realized_profit_loss": transactions["realized_profit_loss"],
        }
