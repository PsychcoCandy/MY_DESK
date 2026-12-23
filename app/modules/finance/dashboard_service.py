from app.modules.finance import (
    account_service,
    investment_service,
    reporting_service,
    transaction_service,
)


def get_dashboard_summary(year, month):
    available_balance = account_service.get_total_available_balance()

    investments = investment_service.get_investments()

    investment_value = sum(
        investment_service.get_investment_summary(
            investment["id"]
        )["current_value"]
        for investment in investments
    )

    monthly_summary = reporting_service.get_monthly_summary(
        year,
        month,
    )

    recent_transactions = transaction_service.get_transactions()[:5]

    return {
        "available_balance": available_balance,
        "investment_value": investment_value,
        "financial_position": available_balance + investment_value,
        "monthly_summary": monthly_summary,
        "recent_transactions": recent_transactions,
    }
