"""Shared reusable UI components for MY DESK."""

from app.ui.components.amount_input import AmountLineEdit, parse_amount_text
from app.ui.components.attention_row import AttentionRow
from app.ui.components.module_card import ModuleCard
from app.ui.components.page_header import PageHeader
from app.ui.components.quick_action_bar import FlowLayout, QuickActionBar
from app.ui.components.stat_card import StatCard
from app.ui.components.week_row import WeekRow

__all__ = [
    "AmountLineEdit",
    "AttentionRow",
    "FlowLayout",
    "ModuleCard",
    "PageHeader",
    "QuickActionBar",
    "StatCard",
    "WeekRow",
    "parse_amount_text",
]
