"""Tests for Indian currency formatting and greeting date helpers."""

from datetime import date, datetime

import pytest

from app.ui.formatting import (
    format_full_date,
    format_indian_number,
    format_inr,
    format_time_greeting,
)


def test_format_indian_number_grouping():
    assert format_indian_number(0) == "0"
    assert format_indian_number(500) == "500"
    assert format_indian_number(1200) == "1,200"
    assert format_indian_number(246300) == "2,46,300"
    assert format_indian_number(12345678) == "1,23,45,678"
    assert format_indian_number(-246300) == "-2,46,300"
    assert format_indian_number(246300.0) == "2,46,300"
    assert format_indian_number(1250.5) == "1,250.50"

    with pytest.raises(TypeError):
        format_indian_number(True)


def test_format_inr():
    assert format_inr(0) == "₹0"
    assert format_inr(246300) == "₹2,46,300"
    assert format_inr(-5400) == "-₹5,400"


def test_format_time_greeting_boundaries():
    assert format_time_greeting(datetime(2027, 1, 2, 8, 0)) == "Good morning"
    assert format_time_greeting(datetime(2027, 1, 2, 11, 59)) == "Good morning"
    assert format_time_greeting(datetime(2027, 1, 2, 12, 0)) == "Good afternoon"
    assert format_time_greeting(datetime(2027, 1, 2, 16, 59)) == "Good afternoon"
    assert format_time_greeting(datetime(2027, 1, 2, 17, 0)) == "Good evening"
    assert format_time_greeting(datetime(2027, 1, 2, 22, 30)) == "Good evening"


def test_format_full_date():
    assert format_full_date(date(2027, 1, 2)) == "Saturday, 2 January 2027"
