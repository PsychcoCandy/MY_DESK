"""Reusable responsive QuickActionBar widget with wrapping flow layout."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QLayout, QLayoutItem, QPushButton, QSizePolicy, QWidget


class FlowLayout(QLayout):
    """Horizontal wrapping layout so buttons flow onto new lines when narrow."""

    def __init__(
        self,
        parent: QWidget | None = None,
        margin: int = 0,
        h_spacing: int = 12,
        v_spacing: int = 10,
    ):
        super().__init__(parent)
        self._items: list[QLayoutItem] = []
        self._h_spacing = h_spacing
        self._v_spacing = v_spacing
        self.setContentsMargins(margin, margin, margin, margin)

    def __del__(self):
        while self._items:
            self.takeAt(0)

    def addItem(self, item: QLayoutItem) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> QLayoutItem | None:
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int) -> QLayoutItem | None:
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self) -> Qt.Orientation:
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:
        left, top, right, bottom = self.getContentsMargins()
        total_width = 0
        max_height = 0
        visible_count = 0
        for item in self._items:
            widget = item.widget()
            if widget is not None and widget.isHidden():
                continue
            hint = item.sizeHint()
            total_width += hint.width()
            max_height = max(max_height, hint.height())
            visible_count += 1
        if visible_count > 1:
            total_width += self._h_spacing * (visible_count - 1)
        return QSize(
            total_width + left + right,
            max_height + top + bottom,
        )

    def minimumSize(self) -> QSize:
        left, top, right, bottom = self.getContentsMargins()
        size = QSize()
        for item in self._items:
            widget = item.widget()
            if widget is not None and widget.isHidden():
                continue
            size = size.expandedTo(item.minimumSize())
        size += QSize(left + right, top + bottom)
        return size

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        left, top, right, bottom = self.getContentsMargins()
        effective_rect = rect.adjusted(left, top, -right, -bottom)
        x = effective_rect.x()
        y = effective_rect.y()
        line_height = 0

        for item in self._items:
            widget = item.widget()
            if widget is not None and widget.isHidden():
                continue

            hint = item.sizeHint()
            next_x = x + hint.width() + self._h_spacing
            if (
                next_x - self._h_spacing > effective_rect.right()
                and line_height > 0
            ):
                x = effective_rect.x()
                y = y + line_height + self._v_spacing
                next_x = x + hint.width() + self._h_spacing
                line_height = 0

            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), hint))

            x = next_x
            line_height = max(line_height, hint.height())

        return y + line_height - rect.y() + bottom


class QuickActionBar(QWidget):
    """Horizontal wrapping bar of primary and secondary quick-action buttons."""

    def __init__(
        self,
        actions: list[tuple[str, Callable[[], None] | None, bool]] | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        policy = QSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

        self.flow_layout = FlowLayout(self, margin=0, h_spacing=12, v_spacing=10)
        self.buttons: list[QPushButton] = []

        if actions:
            for label, callback, is_primary in actions:
                self.add_action(label, callback=callback, primary=is_primary)

    def add_action(
        self,
        label: str,
        callback: Callable[[], None] | None = None,
        primary: bool = False,
    ) -> QPushButton:
        """Add a quick-action button styled as primary or secondary."""
        button = QPushButton(label, self)
        button.setObjectName("primaryButton" if primary else "secondaryButton")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        button.setMinimumHeight(38)
        if callback is not None:
            button.clicked.connect(callback)

        self.flow_layout.addWidget(button)
        self.buttons.append(button)
        return button
