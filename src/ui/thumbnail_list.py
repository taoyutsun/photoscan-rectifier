from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import QListWidget, QListWidgetItem

from ..models import ImageItem, STATUS_COLORS, STATUS_LABELS


class ThumbnailList(QListWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setIconSize(QSize(120, 90))
        self.setSpacing(6)
        self.setSelectionMode(QListWidget.ExtendedSelection)
        self.setAlternatingRowColors(False)
        self.setMinimumWidth(230)

    def rebuild(self, items: list[ImageItem]) -> None:
        self.clear()
        for index, item in enumerate(items):
            self.add_image_item(index, item)

    def add_image_item(self, index: int, item: ImageItem) -> None:
        confidence = "" if item.confidence is None else f"  {item.confidence:.0f}"
        label = f"{index + 1:03d}  {item.name}\n{STATUS_LABELS.get(item.status, item.status)}{confidence}"
        widget_item = QListWidgetItem(label)
        widget_item.setData(Qt.UserRole, item.id)
        widget_item.setData(Qt.UserRole + 1, index)
        if item.thumbnail_path:
            widget_item.setIcon(QIcon(item.thumbnail_path))
        color = QColor(STATUS_COLORS.get(item.status, "#8f949b"))
        widget_item.setForeground(color)
        widget_item.setToolTip(item.path)
        self.addItem(widget_item)

    def update_row(self, row: int, item: ImageItem) -> None:
        current = self.currentRow()
        selected_ids = {selected.data(Qt.UserRole) for selected in self.selectedItems()}
        self.takeItem(row)
        confidence = "" if item.confidence is None else f"  {item.confidence:.0f}"
        label = f"{row + 1:03d}  {item.name}\n{STATUS_LABELS.get(item.status, item.status)}{confidence}"
        widget_item = QListWidgetItem(label)
        widget_item.setData(Qt.UserRole, item.id)
        widget_item.setData(Qt.UserRole + 1, row)
        if item.thumbnail_path:
            widget_item.setIcon(QIcon(item.thumbnail_path))
        widget_item.setForeground(QColor(STATUS_COLORS.get(item.status, "#8f949b")))
        widget_item.setToolTip(item.path)
        self.insertItem(row, widget_item)
        if item.id in selected_ids:
            widget_item.setSelected(True)
        if current == row:
            self.setCurrentRow(row)

    def selected_rows(self) -> list[int]:
        rows = sorted({self.row(item) for item in self.selectedItems() if self.row(item) >= 0})
        if not rows and self.currentRow() >= 0:
            rows = [self.currentRow()]
        return rows
