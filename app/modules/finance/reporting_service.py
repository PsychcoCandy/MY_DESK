
from datetime import date

from app.database import db

from app.modules.finance.transaction_service import (
    INCOME_CATEGORIES,
    EXPENSE_CATEGORIES,
)


def get_monthly_summary(year, month):
    if (
        not isinstance(year, int)
        or isinstance(year, bool)
        or year < 1
        or year > 9999
    ):
        raise ValueError("Year must be a valid integer.")

    if (
        not isinstance(month, int)
        or isinstance(month, bool)
        or month < 1
        or month > 12
    ):
        raise ValueError("Month must be between 1 and 12.")

    start_date = date(year, month, 1)

    if month == 12 and year == 9999:
        end_date = "10000-01-01"
    elif month == 12:
        end_date = date(year + 1, 1, 1).isoformat()
    else:
        end_date = date(year, month + 1, 1).isoformat()

    with db.get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                transaction_type,
                COUNT(*) AS transaction_count,
                COALESCE(SUM(amount), 0) AS total_amount
            FROM finance_transactions
            WHERE is_deleted = 0
              AND transaction_date >= ?
              AND transaction_date < ?
            GROUP BY transaction_type
            """,
            (
                start_date.isoformat(),
                end_date,
            ),
        ).fetchall()

        investment_summary = connection.execute(
            """
            SELECT
                COALESCE(SUM(realized_profit_loss), 0) AS investment_profit_loss,
                COUNT(*) AS investment_sale_count
            FROM finance_investment_transactions
            WHERE transaction_type = 'sale'
            AND is_deleted = 0
            AND transaction_date >= ?
            AND transaction_date < ?
            """,
            (
                start_date.isoformat(),
                end_date,
            ),
        ).fetchone()

    income = 0
    expense = 0
    income_count = 0
    expense_count = 0

    for row in rows:
        if row["transaction_type"] == "income":
            income = row["total_amount"]
            income_count = row["transaction_count"]

        elif row["transaction_type"] == "expense":
            expense = row["total_amount"]
            expense_count = row["transaction_count"]

    investment_profit_loss = investment_summary["investment_profit_loss"]
    investment_sale_count = investment_summary["investment_sale_count"]

    income += investment_profit_loss

    return {
        "year": year,
        "month": month,
        "income": income,
        "expense": expense,
        "investment_profit_loss": investment_profit_loss,
        "investment_sale_count": investment_sale_count,
        "savings": income - expense,
        "income_count": income_count,
        "expense_count": expense_count,
        "transaction_count": income_count + expense_count,
    }

def get_yearly_summary(year):
    if (
        not isinstance(year, int)
        or isinstance(year, bool)
        or year < 1
        or year > 9999
    ):
        raise ValueError("Year must be a valid integer.")

    monthly_summaries = [
        get_monthly_summary(year, month)
        for month in range(1, 13)
    ]

    income = sum(
        summary["income"]
        for summary in monthly_summaries
    )

    expense = sum(
        summary["expense"]
        for summary in monthly_summaries
    )

    investment_profit_loss = sum(
        summary["investment_profit_loss"]
        for summary in monthly_summaries
    )

    savings = income - expense

    return {
        "year": year,
        "months": monthly_summaries,
        "income": income,
        "expense": expense,
        "investment_profit_loss": investment_profit_loss,
        "savings": savings,
        "average_income": income / 12,
        "average_expense": expense / 12,
        "average_savings": savings / 12,
    }

def get_yearly_category_breakdown(year):
    if (
        not isinstance(year, int)
        or isinstance(year, bool)
        or year < 1
        or year > 9999
    ):
        raise ValueError("Year must be a valid integer.")

    start_date = date(year, 1, 1).isoformat()

    if year == 9999:
        end_date = "10000-01-01"
    else:
        end_date = date(year + 1, 1, 1).isoformat()

    result = {
        "income": {
            category: {month: 0 for month in range(1, 13)}
            for category in INCOME_CATEGORIES
        },
        "expense": {
            category: {month: 0 for month in range(1, 13)}
            for category in EXPENSE_CATEGORIES
        },
    }

    with db.get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                transaction_type,
                category,
                CAST(strftime('%m', transaction_date) AS INTEGER) AS month,
                SUM(amount) AS total_amount
            FROM finance_transactions
            WHERE is_deleted = 0
              AND transaction_date >= ?
              AND transaction_date < ?
            GROUP BY
                transaction_type,
                category,
                strftime('%m', transaction_date)
            """,
            (start_date, end_date),
        ).fetchall()

        investment_rows = connection.execute(
            """
            SELECT
                fi.investment_type,
                CAST(strftime('%m', fit.transaction_date) AS INTEGER)
                    AS month,
                COALESCE(SUM(fit.realized_profit_loss), 0)
                    AS total_profit_loss
            FROM finance_investment_transactions fit
            JOIN finance_investments fi
              ON fi.id = fit.investment_id
            WHERE fit.transaction_type = 'sale'
              AND fit.is_deleted = 0
              AND fit.transaction_date >= ?
              AND fit.transaction_date < ?
            GROUP BY
                fi.investment_type,
                strftime('%m', fit.transaction_date)
            """,
            (start_date, end_date),
        ).fetchall()

    for row in rows:
        transaction_type = row["transaction_type"]
        category = row["category"]
        month = row["month"]

        if category in result.get(transaction_type, {}):
            result[transaction_type][category][month] = (
                row["total_amount"]
            )

    investment_category_map = {
        "stocks": "Stock Profits",
        "mutual_funds": "Mutual Fund Profits",
    }

    for row in investment_rows:
        category = investment_category_map.get(
            row["investment_type"],
            "Other Income",
        )
        month = row["month"]
        result["income"][category][month] += row["total_profit_loss"]

    return result
