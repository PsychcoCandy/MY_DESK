"""Formatting helpers for Indian currency and dates."""

from __future__ import annotations

from datetime import date, datetime


def format_indian_number(value: int | float) -> str:
    """Format an integer or whole number using Indian digit grouping."""
    if isinstance(value, bool):
        raise TypeError("Amount cannot be a boolean.")

    numeric = float(value)
    negative = numeric < 0
    numeric = abs(numeric)

    if numeric.is_integer():
        integer_part = str(int(numeric))
        decimal_part = ""
    else:
        formatted = f"{numeric:.2f}"
        integer_part, decimal_suffix = formatted.split(".")
        decimal_part = f".{decimal_suffix}"

    if len(integer_part) > 3:
        last_three = integer_part[-3:]
        remaining = integer_part[:-3]
        groups = []
        while len(remaining) > 2:
            groups.append(remaining[-2:])
            remaining = remaining[:-2]
        if remaining:
            groups.append(remaining)
        grouped = ",".join(reversed(groups)) + "," + last_three
    else:
        grouped = integer_part

    prefix = "-" if negative else ""
    return f"{prefix}{grouped}{decimal_part}"


def format_inr(amount: int | float) -> str:
    """Format a rupee amount with the ₹ symbol and Indian grouping."""
    formatted = format_indian_number(amount)
    if formatted.startswith("-"):
        return f"-₹{formatted[1:]}"
    return f"₹{formatted}"


def format_time_greeting(now: datetime | None = None) -> str:
    """Return a time-of-day greeting for the Home header."""
    current = now or datetime.now()
    if current.hour < 12:
        return "Good morning"
    if current.hour < 17:
        return "Good afternoon"
    return "Good evening"


def format_full_date(target_date: date | None = None) -> str:
    """Return a clean readable date such as 'Saturday, 2 January 2027'."""
    current = target_date or date.today()
    return f"{current.strftime('%A')}, {current.day} {current.strftime('%B %Y')}"
