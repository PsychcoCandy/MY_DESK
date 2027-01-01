import pytest

from app.database import db
from app.modules.finance import dashboard_service


@pytest.fixture
def finance_database(tmp_path, monkeypatch):
    database_path = tmp_path / "test_finance.db"

    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DATABASE_PATH", database_path)

    db.initialize_database()


def test_get_dashboard_summary_returns_zero_for_empty_database(
    finance_database,
):
    result = dashboard_service.get_dashboard_summary(2026, 12)

    assert result == {
        "available_balance": 0,
        "investment_value": 0,
        "financial_position": 0,
        "monthly_summary": {
            "year": 2026,
            "month": 12,
            "income": 0,
            "expense": 0,
            "investment_profit_loss": 0,
            "investment_sale_count": 0,
            "savings": 0,
            "income_count": 0,
            "expense_count": 0,
            "transaction_count": 0,
        },
        "recent_transactions": [],
    }

def test_get_dashboard_summary_calculates_financial_position(
    finance_database,
):
    from app.modules.finance import account_service, investment_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        7000,
    )

    investment_id = investment_service.create_investment(
        "stocks",
        "Test Stock",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        2000,
        "2026-12-20",
    )

    investment_service.create_investment_valuation(
        investment_id,
        3000,
        "2026-12-23",
    )

    result = dashboard_service.get_dashboard_summary(2026, 12)

    assert result["available_balance"] == 5000
    assert result["investment_value"] == 3000
    assert result["financial_position"] == 8000

def test_get_dashboard_summary_excludes_deleted_transactions(
    finance_database,
):
    from app.modules.finance import account_service, transaction_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        5000,
    )

    transaction_id = transaction_service.create_transaction(
        "expense",
        500,
        "Food",
        account_id,
        "2026-12-23",
        "Lunch",
    )

    transaction_service.delete_transaction(transaction_id)

    result = dashboard_service.get_dashboard_summary(2026, 12)

    assert result["recent_transactions"] == []

def test_get_dashboard_summary_returns_only_five_recent_transactions(
    finance_database,
):
    from app.modules.finance import account_service, transaction_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    for day in range(1, 8):
        transaction_service.create_transaction(
            "expense",
            100,
            "Food",
            account_id,
            f"2026-12-{day:02d}",
            f"Expense {day}",
        )

    result = dashboard_service.get_dashboard_summary(2026, 12)

    assert len(result["recent_transactions"]) == 5
    assert result["recent_transactions"][0]["description"] == "Expense 7"
    assert result["recent_transactions"][-1]["description"] == "Expense 3"

def test_get_dashboard_summary_rejects_invalid_month(
    finance_database,
):
    with pytest.raises(ValueError):
        dashboard_service.get_dashboard_summary(2026, 13)

def test_get_dashboard_summary_rejects_invalid_year(
    finance_database,
):
    with pytest.raises(ValueError):
        dashboard_service.get_dashboard_summary(0, 12)

def test_get_dashboard_summary_includes_monthly_income_and_expense(
    finance_database,
):
    from app.modules.finance import account_service, transaction_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        5000,
    )

    transaction_service.create_transaction(
        "income",
        3000,
        "Tuition",
        account_id,
        "2026-12-10",
        "Tuition fees",
    )

    transaction_service.create_transaction(
        "expense",
        1000,
        "Food",
        account_id,
        "2026-12-15",
        "Groceries",
    )

    result = dashboard_service.get_dashboard_summary(2026, 12)

    assert result["monthly_summary"]["income"] == 3000
    assert result["monthly_summary"]["expense"] == 1000
    assert result["monthly_summary"]["savings"] == 2000

def test_get_dashboard_summary_excludes_other_month_transactions(
    finance_database,
):
    from app.modules.finance import account_service, transaction_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        5000,
    )

    transaction_service.create_transaction(
        "income",
        2000,
        "Tuition",
        account_id,
        "2026-12-10",
        "December tuition",
    )

    transaction_service.create_transaction(
        "income",
        4000,
        "Tuition",
        account_id,
        "2026-11-10",
        "November tuition",
    )

    result = dashboard_service.get_dashboard_summary(2026, 12)

    assert result["monthly_summary"]["income"] == 2000
    assert result["monthly_summary"]["income_count"] == 1

def test_get_dashboard_summary_excludes_investment_sale_principal_from_income(
    finance_database,
):
    from app.modules.finance import (
        account_service,
        investment_service,
    )

    account_id = account_service.create_account(
        "Cash",
        "cash",
        5000,
    )

    investment_id = investment_service.create_investment(
        "stocks",
        "Test Stock",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        2000,
        "2026-12-01",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        5,
        1500,
        "2026-12-20",
        500,
    )

    result = dashboard_service.get_dashboard_summary(2026, 12)

    assert result["monthly_summary"]["income"] == 500
    assert result["monthly_summary"]["investment_profit_loss"] == 500

def test_get_dashboard_summary_excludes_deleted_income_from_monthly_summary(
    finance_database,
):
    from app.modules.finance import account_service, transaction_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        5000,
    )

    transaction_id = transaction_service.create_transaction(
        "income",
        2000,
        "Tuition",
        account_id,
        "2026-12-10",
        "Tuition fees",
    )

    transaction_service.delete_transaction(transaction_id)

    result = dashboard_service.get_dashboard_summary(2026, 12)

    assert result["monthly_summary"]["income"] == 0
    assert result["monthly_summary"]["income_count"] == 0
    assert result["monthly_summary"]["transaction_count"] == 0

def test_get_dashboard_summary_uses_latest_investment_valuation(
    finance_database,
):
    from app.modules.finance import account_service, investment_service

    account_id = account_service.create_account(
        "Bank",
        "bank",
        2000,
    )

    investment_id = investment_service.create_investment(
        "stocks",
        "Test Stock",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        2000,
        "2026-12-01",
    )

    investment_service.create_investment_valuation(
        investment_id,
        3000,
        "2026-12-10",
    )

    investment_service.create_investment_valuation(
        investment_id,
        4500,
        "2026-12-20",
    )

    result = dashboard_service.get_dashboard_summary(2026, 12)

    assert result["investment_value"] == 4500
    assert result["financial_position"] == 4500

def test_get_dashboard_summary_includes_inactive_account_balance(
    finance_database,
):
    from app.modules.finance import account_service

    account_id = account_service.create_account(
        "Old Bank",
        "bank",
        7000,
    )

    account_service.set_account_active(account_id, False)

    result = dashboard_service.get_dashboard_summary(2026, 12)

    assert result["available_balance"] == 7000
    assert result["financial_position"] == 7000

def test_get_dashboard_summary_sums_multiple_investment_values(
    finance_database,
):
    from app.modules.finance import account_service, investment_service

    account_id = account_service.create_account(
        "Bank",
        "bank",
        7000,
    )

    stock_id = investment_service.create_investment(
        "stocks",
        "Test Stock",
    )

    mutual_fund_id = investment_service.create_investment(
        "mutual_funds",
        "Test Mutual Fund",
    )

    investment_service.create_investment_transaction(
        stock_id,
        account_id,
        "purchase",
        10,
        3000,
        "2026-12-01",
    )

    investment_service.create_investment_transaction(
        mutual_fund_id,
        account_id,
        "purchase",
        10,
        4000,
        "2026-12-01",
    )

    investment_service.create_investment_valuation(
        stock_id,
        4000,
        "2026-12-20",
    )

    investment_service.create_investment_valuation(
        mutual_fund_id,
        6000,
        "2026-12-21",
    )

    result = dashboard_service.get_dashboard_summary(2026, 12)

    assert result["investment_value"] == 10000
    assert result["financial_position"] == 10000

def test_get_dashboard_summary_separates_financial_position_from_monthly_activity(
    finance_database,
):
    from app.modules.finance import account_service, transaction_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        5000,
    )

    transaction_service.create_transaction(
        "income",
        2000,
        "Tuition",
        account_id,
        "2026-11-10",
        "November tuition",
    )

    result = dashboard_service.get_dashboard_summary(2026, 12)

    assert result["available_balance"] == 7000
    assert result["monthly_summary"]["income"] == 0
    assert result["monthly_summary"]["transaction_count"] == 0

def test_get_dashboard_summary_excludes_deleted_investment_profit_loss(
    finance_database,
):
    from app.modules.finance import account_service, investment_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        5000,
    )

    investment_id = investment_service.create_investment(
        "stocks",
        "Test Stock",
    )

    transaction_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        2000,
        "2026-12-01",
    )

    sale_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        5,
        1500,
        "2026-12-20",
        500,
    )

    investment_service.delete_investment_transaction(sale_id)

    result = dashboard_service.get_dashboard_summary(2026, 12)

    assert result["monthly_summary"]["investment_profit_loss"] == 0
    assert result["monthly_summary"]["investment_sale_count"] == 0

def test_get_dashboard_summary_buy_only_uses_cost_without_valuation(
    finance_database,
):
    from app.modules.finance import account_service, investment_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    investment_id = investment_service.create_investment(
        "stocks",
        "Test Stock",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        4000,
        "2026-12-01",
    )

    result = dashboard_service.get_dashboard_summary(2026, 12)

    assert result["available_balance"] == 6000
    assert result["investment_value"] == 4000
    assert result["financial_position"] == 10000

def test_get_dashboard_summary_full_sale_zeroes_old_valuation(
    finance_database,
):
    from app.modules.finance import account_service, investment_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    investment_id = investment_service.create_investment(
        "stocks",
        "Test Stock",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        4000,
        "2026-12-01",
    )

    investment_service.create_investment_valuation(
        investment_id,
        6000,
        "2026-12-10",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        10,
        6000,
        "2026-12-20",
        2000,
    )

    result = dashboard_service.get_dashboard_summary(2026, 12)

    assert result["available_balance"] == 12000
    assert result["investment_value"] == 0
    assert result["financial_position"] == 12000

def test_get_dashboard_summary_partial_sale_reduces_valuation_proportionally(
    finance_database,
):
    from app.modules.finance import account_service, investment_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    investment_id = investment_service.create_investment(
        "stocks",
        "Test Stock",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        4000,
        "2026-12-01",
    )

    investment_service.create_investment_valuation(
        investment_id,
        6000,
        "2026-12-10",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        5,
        3000,
        "2026-12-20",
        1000,
    )

    result = dashboard_service.get_dashboard_summary(2026, 12)

    assert result["available_balance"] == 9000
    assert result["investment_value"] == 3000
    assert result["financial_position"] == 12000

def test_get_dashboard_summary_uses_entered_valuation_over_cost(
    finance_database,
):
    from app.modules.finance import account_service, investment_service

    account_id = account_service.create_account(
        "Cash",
        "cash",
        10000,
    )

    investment_id = investment_service.create_investment(
        "stocks",
        "Test Stock",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        4000,
        "2026-12-01",
    )

    investment_service.create_investment_valuation(
        investment_id,
        5500,
        "2026-12-10",
    )

    result = dashboard_service.get_dashboard_summary(2026, 12)

    assert result["available_balance"] == 6000
    assert result["investment_value"] == 5500
    assert result["financial_position"] == 11500
