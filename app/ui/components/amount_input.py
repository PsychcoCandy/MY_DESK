"""Reusable rupee amount QLineEdit and parser helpers for MY DESK forms."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re

from PySide6.QtCore import QRegularExpression, Qt
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtWidgets import QLineEdit, QWidget

_AMOUNT_INPUT_REGEX = QRegularExpression(r"^\d*(?:\.\d{0,2})?$")
_NUMERIC_TEXT_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$")


class AmountLineEdit(QLineEdit):
    """Plain QLineEdit accepting numeric rupee input with up to 2 decimals."""

    def __init__(
        self,
        placeholder: str = "Amount in ₹",
        initial_text: str = "",
        parent: QWidget | None = None,
    ):
        super().__init__(initial_text, parent)
        self._select_on_mouse_release = False
        self.setPlaceholderText(placeholder)
        self.setValidator(
            QRegularExpressionValidator(_AMOUNT_INPUT_REGEX, self)
        )

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        if event.reason() == Qt.FocusReason.MouseFocusReason:
            self._select_on_mouse_release = True
        if self.text():
            self.selectAll()

    def mouseReleaseEvent(self, event) -> None:
        super().mouseReleaseEvent(event)
        if self._select_on_mouse_release:
            self._select_on_mouse_release = False
            if self.text() and not self.hasSelectedText():
                self.selectAll()


def parse_amount_text(
    text: str,
    *,
    field_name: str = "Amount",
    allow_zero: bool = False,
) -> int:
    """Parse and validate user-entered rupee amount text into a whole integer."""
    cleaned = text.strip() if isinstance(text, str) else ""
    if not cleaned:
        raise ValueError(
            f"{field_name} is required. Please enter a valid amount."
        )

    if not _NUMERIC_TEXT_RE.fullmatch(cleaned):
        raise ValueError(f"{field_name} must be a valid number.")

    try:
        numeric = Decimal(cleaned)
    except InvalidOperation as error:
        raise ValueError(f"{field_name} must be a valid number.") from error

    if not numeric.is_finite():
        raise ValueError(f"{field_name} must be a valid number.")

    if not allow_zero and numeric <= 0:
        raise ValueError(f"{field_name} must be greater than 0.")

    if allow_zero and numeric < 0:
        raise ValueError(f"{field_name} cannot be negative.")

    if numeric != numeric.to_integral_value():
        raise ValueError(
            f"{field_name} must be a whole number of rupees "
            "(decimals are not supported)."
        )

    return int(numeric)
