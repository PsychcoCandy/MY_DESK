import pytest

from app.database import db
from app.modules.finance import reporting_service
from app.modules.finance import account_service
from app.modules.finance import transaction_service
from app.modules.finance import investment_service


@pytest.fixture
def finance_database(tmp_path, monkeypatch):
    database_path = tmp_path / "test_finance.db"

    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DATABASE_PATH", database_path)

    db.initialize_database()

def test_get_monthly_summary_returns_zero_for_empty_month(
    finance_database,
):
    result = reporting_service.get_monthly_summary(2026, 12)

    assert result == {
        "year": 2026,
        "month": 12,
        "income": 0,
        "expense": 0,
        "savings": 0,
        "income_count": 0,
        "expense_count": 0,
        "transaction_count": 0,
        "investment_profit_loss": 0,
        "investment_sale_count": 0,
    }

def test_get_monthly_summary_calculates_income_expense_and_savings(
    finance_database,
):
    account_id = account_service.create_account(
        "Test Bank", "bank", 100000
    )

    transaction_service.create_transaction(
        "income", 20000, "Tuition", account_id, "2026-12-05"
    )
    transaction_service.create_transaction(
        "income", 10000, "Job", account_id, "2026-12-15"
    )
    transaction_service.create_transaction(
        "expense", 5000, "Food", account_id, "2026-12-10"
    )

    result = reporting_service.get_monthly_summary(2026, 12)

    assert result == {
        "year": 2026,
        "month": 12,
        "income": 30000,
        "expense": 5000,
        "savings": 25000,
        "income_count": 2,
        "expense_count": 1,
        "transaction_count": 3,
        "investment_profit_loss": 0,
        "investment_sale_count": 0,
    }

def test_get_monthly_summary_excludes_other_months(
    finance_database,
):
    account_id = account_service.create_account(
        "Test Bank", "bank", 100000
    )

    transaction_service.create_transaction(
        "income", 10000, "Tuition", account_id, "2026-11-30"
    )
    transaction_service.create_transaction(
        "income", 20000, "Tuition", account_id, "2026-12-01"
    )
    transaction_service.create_transaction(
        "expense", 5000, "Food", account_id, "2027-01-01"
    )

    result = reporting_service.get_monthly_summary(2026, 12)

    assert result["income"] == 20000
    assert result["expense"] == 0
    assert result["savings"] == 20000
    assert result["income_count"] == 1
    assert result["expense_count"] == 0
    assert result["transaction_count"] == 1

def test_get_monthly_summary_excludes_deleted_transactions(
    finance_database,
):
    account_id = account_service.create_account(
        "Test Bank", "bank", 100000
    )

    transaction_id = transaction_service.create_transaction(
        "income", 20000, "Tuition", account_id, "2026-12-05"
    )

    transaction_service.create_transaction(
        "expense", 5000, "Food", account_id, "2026-12-10"
    )

    transaction_service.delete_transaction(transaction_id)

    result = reporting_service.get_monthly_summary(2026, 12)

    assert result["income"] == 0
    assert result["expense"] == 5000
    assert result["savings"] == -5000
    assert result["income_count"] == 0
    assert result["expense_count"] == 1
    assert result["transaction_count"] == 1

@pytest.mark.parametrize("month", [0, 13, -1, True, 1.5, "12"])
def test_get_monthly_summary_rejects_invalid_month(
    finance_database,
    month,
):
    with pytest.raises(
        ValueError,
        match="Month must be between 1 and 12.",
    ):
        reporting_service.get_monthly_summary(2026, month)

@pytest.mark.parametrize("year", [0, -1, 10000, True, 1.5, "2026"])
def test_get_monthly_summary_rejects_invalid_year(
    finance_database,
    year,
):
    with pytest.raises(
        ValueError,
        match="Year must be a valid integer.",
    ):
        reporting_service.get_monthly_summary(year, 12)

def test_get_monthly_summary_supports_year_9999(
    finance_database,
):
    result = reporting_service.get_monthly_summary(9999, 12)

    assert result["year"] == 9999
    assert result["month"] == 12
    assert result["income"] == 0
    assert result["expense"] == 0
    assert result["savings"] == 0

def test_get_monthly_summary_includes_investment_profit_but_not_sale_proceeds(
    finance_database,
):
    account_id = account_service.create_account("Bank", "bank", 100000)

    investment_id = investment_service.create_investment(
        "stocks",
        "Test Stock",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-10",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        5,
        7000,
        "2026-12-20",
        realized_profit_loss=2000,
    )

    result = reporting_service.get_monthly_summary(2026, 12)

    assert result["income"] == 2000
    assert result["expense"] == 0
    assert result["investment_profit_loss"] == 2000
    assert result["investment_sale_count"] == 1
    assert result["savings"] == 2000
    assert result["income_count"] == 0
    assert result["expense_count"] == 0
    assert result["transaction_count"] == 0

def test_get_monthly_summary_subtracts_investment_loss(
    finance_database,
):
    account_id = account_service.create_account("Bank", "bank", 100000)

    investment_id = investment_service.create_investment(
        "stocks",
        "Test Stock",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-10",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        5,
        4000,
        "2026-12-20",
        realized_profit_loss=-1000,
    )

    result = reporting_service.get_monthly_summary(2026, 12)

    assert result["income"] == -1000
    assert result["investment_profit_loss"] == -1000
    assert result["investment_sale_count"] == 1
    assert result["savings"] == -1000

def test_get_monthly_summary_excludes_investment_sales_outside_month(
    finance_database,
):
    account_id = account_service.create_account("Bank", "bank", 100000)

    investment_id = investment_service.create_investment(
        "stocks",
        "Test Stock",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-10",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        5,
        7000,
        "2027-01-05",
        realized_profit_loss=2000,
    )

    result = reporting_service.get_monthly_summary(2026, 12)

    assert result["income"] == 0
    assert result["investment_profit_loss"] == 0
    assert result["investment_sale_count"] == 0
    assert result["savings"] == 0

def test_get_monthly_summary_excludes_deleted_investment_sales(
    finance_database,
):
    account_id = account_service.create_account("Bank", "bank", 100000)

    investment_id = investment_service.create_investment(
        "stocks",
        "Test Stock",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-10",
    )

    sale_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        5,
        7000,
        "2026-12-20",
        realized_profit_loss=2000,
    )

    investment_service.delete_investment_transaction(sale_id)

    result = reporting_service.get_monthly_summary(2026, 12)

    assert result["income"] == 0
    assert result["investment_profit_loss"] == 0
    assert result["investment_sale_count"] == 0
    assert result["savings"] == 0

def test_get_monthly_summary_counts_sale_with_zero_profit_loss(
    finance_database,
):
    account_id = account_service.create_account("Bank", "bank", 100000)

    investment_id = investment_service.create_investment(
        "stocks",
        "Test Stock",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-12-10",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        5,
        5000,
        "2026-12-20",
        realized_profit_loss=0,
    )

    result = reporting_service.get_monthly_summary(2026, 12)

    assert result["income"] == 0
    assert result["investment_profit_loss"] == 0
    assert result["investment_sale_count"] == 1
    assert result["savings"] == 0

def test_get_yearly_summary_returns_zero_for_empty_year(
    finance_database,
):
    result = reporting_service.get_yearly_summary(2026)

    assert result == {
        "year": 2026,
        "months": [
            {
                "year": 2026,
                "month": month,
                "income": 0,
                "expense": 0,
                "investment_profit_loss": 0,
                "investment_sale_count": 0,
                "savings": 0,
                "income_count": 0,
                "expense_count": 0,
                "transaction_count": 0,
            }
            for month in range(1, 13)
        ],
        "income": 0,
        "expense": 0,
        "investment_profit_loss": 0,
        "savings": 0,
        "average_income": 0,
        "average_expense": 0,
        "average_savings": 0,
    }

def test_get_yearly_summary_calculates_totals_and_averages(
    finance_database,
):
    account_id = account_service.create_account("Bank", "bank", 100000)

    transaction_service.create_transaction(
        "income",
        20000,
        "Tuition",
        account_id,
        "2026-12-10",
        "December tuition",
    )

    transaction_service.create_transaction(
        "income",
        10000,
        "Job",
        account_id,
        "2026-06-10",
        "Monthly salary",
    )

    transaction_service.create_transaction(
        "expense",
        5000,
        "Food",
        account_id,
        "2026-12-15",
        "Groceries",
    )

    result = reporting_service.get_yearly_summary(2026)

    assert result["income"] == 30000
    assert result["expense"] == 5000
    assert result["investment_profit_loss"] == 0
    assert result["savings"] == 25000
    assert result["average_income"] == 2500
    assert result["average_expense"] == 5000 / 12
    assert result["average_savings"] == 25000 / 12

def test_get_yearly_summary_includes_investment_profit_and_loss(
    finance_database,
):
    account_id = account_service.create_account("Bank", "bank", 100000)

    investment_id = investment_service.create_investment(
        "stocks",
        "Test Stock",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        20,
        20000,
        "2026-03-10",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        5,
        7000,
        "2026-06-10",
        realized_profit_loss=2000,
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        5,
        4000,
        "2026-09-10",
        realized_profit_loss=-1000,
    )

    result = reporting_service.get_yearly_summary(2026)

    assert result["income"] == 1000
    assert result["investment_profit_loss"] == 1000
    assert result["expense"] == 0
    assert result["savings"] == 1000
    assert result["average_income"] == 1000 / 12
    assert result["average_savings"] == 1000 / 12

def test_get_yearly_summary_excludes_deleted_records(
    finance_database,
):
    account_id = account_service.create_account("Bank", "bank", 100000)

    transaction_id = transaction_service.create_transaction(
        "income",
        20000,
        "Tuition",
        account_id,
        "2026-06-10",
        "Deleted tuition",
    )

    transaction_service.delete_transaction(transaction_id)

    investment_id = investment_service.create_investment(
        "stocks",
        "Test Stock",
    )

    investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "purchase",
        10,
        10000,
        "2026-06-10",
    )

    sale_id = investment_service.create_investment_transaction(
        investment_id,
        account_id,
        "sale",
        5,
        7000,
        "2026-06-20",
        realized_profit_loss=2000,
    )

    investment_service.delete_investment_transaction(sale_id)

    result = reporting_service.get_yearly_summary(2026)

    assert result["income"] == 0
    assert result["expense"] == 0
    assert result["investment_profit_loss"] == 0
    assert result["savings"] == 0
    assert result["average_income"] == 0
    assert result["average_expense"] == 0
    assert result["average_savings"] == 0

@pytest.mark.parametrize(
    "year",
    [0, -1, 10000, True, 1.5, "2026"],
)
def test_get_yearly_summary_rejects_invalid_year(
    finance_database,
    year,
):
    with pytest.raises(ValueError):
        reporting_service.get_yearly_summary(year)

def test_get_yearly_summary_returns_all_12_months(
    finance_database,
):
    result = reporting_service.get_yearly_summary(2026)

    assert len(result["months"]) == 12
    assert result["months"][0]["month"] == 1
    assert result["months"][11]["month"] == 12

def test_get_yearly_summary_months_contain_correct_values(
    finance_database,
):
    account_id = account_service.create_account("Bank", "bank", 100000)

    transaction_service.create_transaction(
        "income",
        20000,
        "Tuition",
        account_id,
        "2026-03-15",
        "March tuition",
    )

    transaction_service.create_transaction(
        "expense",
        5000,
        "Food",
        account_id,
        "2026-03-20",
        "Groceries",
    )

    result = reporting_service.get_yearly_summary(2026)

    march = result["months"][2]

    assert march["month"] == 3
    assert march["income"] == 20000
    assert march["expense"] == 5000
    assert march["savings"] == 15000

    assert result["months"][0]["income"] == 0
    assert result["months"][11]["income"] == 0

def test_get_yearly_summary_totals_match_monthly_breakdown(
    finance_database,
):
    account_id = account_service.create_account("Bank", "bank", 100000)

    transaction_service.create_transaction(
        "income",
        10000,
        "Tuition",
        account_id,
        "2026-02-10",
        "February tuition",
    )

    transaction_service.create_transaction(
        "income",
        20000,
        "Job",
        account_id,
        "2026-08-10",
        "August salary",
    )

    transaction_service.create_transaction(
        "expense",
        3000,
        "Food",
        account_id,
        "2026-08-15",
        "Groceries",
    )

    result = reporting_service.get_yearly_summary(2026)

    assert result["income"] == sum(
        month["income"] for month in result["months"]
    )

    assert result["expense"] == sum(
        month["expense"] for month in result["months"]
    )

    assert result["investment_profit_loss"] == sum(
        month["investment_profit_loss"] for month in result["months"]
    )

    assert result["savings"] == sum(
        month["savings"] for month in result["months"]
    )

def test_get_yearly_summary_supports_year_9999(
    finance_database,
):
    result = reporting_service.get_yearly_summary(9999)

    assert result["year"] == 9999
    assert len(result["months"]) == 12
    assert result["income"] == 0
    assert result["expense"] == 0
    assert result["savings"] == 0

def test_get_yearly_category_breakdown_maps_investment_sales(
    finance_database,
):
    account_id = account_service.create_account("Bank", "bank", 100000)

    stock_id = investment_service.create_investment("stocks", "Test Stock")
    mf_id = investment_service.create_investment("mutual_funds", "Test MF")
    fd_id = investment_service.create_investment("fixed_deposit", "Test FD")
    other_id = investment_service.create_investment("other", "Test Gold")

    for inv_id in (stock_id, mf_id, fd_id, other_id):
        investment_service.create_investment_transaction(
            inv_id, account_id, "purchase", 10, 10000, "2026-01-10"
        )

    investment_service.create_investment_transaction(
        stock_id, account_id, "sale", 5, 7000, "2026-03-15",
        realized_profit_loss=2000,
    )
    investment_service.create_investment_transaction(
        mf_id, account_id, "sale", 5, 6500, "2026-06-15",
        realized_profit_loss=1500,
    )
    investment_service.create_investment_transaction(
        fd_id, account_id, "sale", 5, 5500, "2026-09-15",
        realized_profit_loss=500,
    )
    investment_service.create_investment_transaction(
        other_id, account_id, "sale", 5, 5300, "2026-09-20",
        realized_profit_loss=300,
    )

    # Deleted sales and other-year sales must not appear.
    deleted_sale_id = investment_service.create_investment_transaction(
        stock_id, account_id, "sale", 2, 3000, "2026-04-01",
        realized_profit_loss=1000,
    )
    investment_service.delete_investment_transaction(deleted_sale_id)

    investment_service.create_investment_transaction(
        stock_id, account_id, "sale", 2, 3000, "2027-01-05",
        realized_profit_loss=1000,
    )

    breakdown = reporting_service.get_yearly_category_breakdown(2026)

    assert breakdown["income"]["Stock Profits"][3] == 2000
    assert breakdown["income"]["Stock Profits"][4] == 0
    assert breakdown["income"]["Mutual Fund Profits"][6] == 1500
    assert breakdown["income"]["Other Income"][9] == 800

def test_get_yearly_category_breakdown_totals_match_income_cards(
    finance_database,
):
    account_id = account_service.create_account("Bank", "bank", 100000)

    transaction_service.create_transaction(
        "income", 20000, "Tuition", account_id, "2026-02-10"
    )
    transaction_service.create_transaction(
        "income", 15000, "Job", account_id, "2026-06-05"
    )
    transaction_service.create_transaction(
        "income", 1000, "Other Income", account_id, "2026-06-20"
    )
    transaction_service.create_transaction(
        "expense", 4000, "Food", account_id, "2026-06-25"
    )

    stock_id = investment_service.create_investment("stocks", "Reliance")
    mf_id = investment_service.create_investment("mutual_funds", "Nifty 50")
    other_id = investment_service.create_investment("other", "Gold")

    for inv_id in (stock_id, mf_id, other_id):
        investment_service.create_investment_transaction(
            inv_id, account_id, "purchase", 20, 20000, "2026-01-05"
        )

    investment_service.create_investment_transaction(
        stock_id, account_id, "sale", 5, 7500, "2026-03-10",
        realized_profit_loss=2500,
    )
    investment_service.create_investment_transaction(
        stock_id, account_id, "sale", 5, 4200, "2026-08-12",
        realized_profit_loss=-800,
    )
    investment_service.create_investment_transaction(
        mf_id, account_id, "sale", 5, 6200, "2026-06-18",
        realized_profit_loss=1200,
    )
    investment_service.create_investment_transaction(
        other_id, account_id, "sale", 5, 5400, "2026-06-28",
        realized_profit_loss=400,
    )

    breakdown = reporting_service.get_yearly_category_breakdown(2026)
    yearly = reporting_service.get_yearly_summary(2026)

    for month in range(1, 13):
        monthly_card = reporting_service.get_monthly_summary(2026, month)
        table_month_total = sum(
            breakdown["income"][category][month]
            for category in reporting_service.INCOME_CATEGORIES
        )
        assert table_month_total == monthly_card["income"]

    table_yearly_income_total = sum(
        breakdown["income"][category][month]
        for category in reporting_service.INCOME_CATEGORIES
        for month in range(1, 13)
    )
    assert table_yearly_income_total == yearly["income"]
