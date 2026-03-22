"""
Component library panel with drag-and-drop support.

Displays available quantum components organized by category.
Drag items onto the canvas to instantiate them in the active design.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, QMimeData
from PySide6.QtGui import QDrag, QFont, QColor, QPainter, QPixmap
from PySide6.QtWidgets import (
    QVBoxLayout, QWidget, QTreeWidget, QTreeWidgetItem,
    QLineEdit, QLabel, QHBoxLayout, QGroupBox,
)

from qeda.application.services.component_service import ComponentService
from qeda.models.component import ComponentCategory, ComponentDefinition


_CATEGORY_DISPLAY: dict[str, str] = {
    "qubit": "量子比特",
    "coupler": "耦合器",
    "resonator": "谐振器",
    "control_line": "控制线",
    "readout_line": "读出线",
    "airbridge": "空气桥",
    "launch_pad": "焊盘",
    "junction": "约瑟夫森结",
    "flux_line": "磁通线",
    "custom": "自定义",
}

_CATEGORY_ICONS: dict[str, str] = {
    "qubit": "✦",
    "coupler": "⬡",
    "resonator": "∿",
    "control_line": "━",
    "readout_line": "┃",
    "airbridge": "⌒",
    "launch_pad": "◻",
    "junction": "╳",
    "flux_line": "↯",
    "custom": "◇",
}


class ComponentPanel(QWidget):
    """Component library panel with search, categorized tree, and drag support."""

    def __init__(self, service: Optional[ComponentService] = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._service = service or ComponentService()
        self._setup_ui()
        self.refresh()

    def set_service(self, service: ComponentService) -> None:
        self._service = service
        self.refresh()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        self._search = QLineEdit()
        self._search.setPlaceholderText("搜索元件...")
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(self._on_filter)
        layout.addWidget(self._search)

        self._tree = _DragComponentTree()
        self._tree.setHeaderLabels(["元件", "参数数"])
        self._tree.setColumnWidth(0, 180)
        self._tree.setAlternatingRowColors(True)
        self._tree.setRootIsDecorated(True)
        self._tree.setDragEnabled(True)
        self._tree.setIndentation(16)
        self._tree.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self._tree, stretch=1)

        self._info_box = QGroupBox("元件信息")
        info_layout = QVBoxLayout(self._info_box)
        self._info_label = QLabel("选择一个元件查看详情")
        self._info_label.setWordWrap(True)
        self._info_label.setStyleSheet("color: #5F6368; font-size: 9pt;")
        info_layout.addWidget(self._info_label)
        layout.addWidget(self._info_box)

    def refresh(self) -> None:
        self._tree.clear()
        components = self._service.list_all()

        by_cat: dict[str, list[ComponentDefinition]] = {}
        for comp in components:
            cat = comp.category.value
            by_cat.setdefault(cat, []).append(comp)

        for cat_val in sorted(by_cat.keys()):
            cat_display = _CATEGORY_DISPLAY.get(cat_val, cat_val)
            icon = _CATEGORY_ICONS.get(cat_val, "◇")
            cat_item = QTreeWidgetItem(self._tree, [f"{icon}  {cat_display}", ""])
            cat_item.setExpanded(True)
            font = cat_item.font(0)
            font.setBold(True)
            cat_item.setFont(0, font)
            cat_item.setData(0, Qt.ItemDataRole.UserRole, None)

            for comp in by_cat[cat_val]:
                child = QTreeWidgetItem(cat_item, [
                    f"  {comp.name}",
                    str(len(comp.parameters)),
                ])
                child.setData(0, Qt.ItemDataRole.UserRole, comp)
                child.setToolTip(0, comp.description)

    def _on_filter(self, text: str) -> None:
        text = text.lower().strip()
        for i in range(self._tree.topLevelItemCount()):
            cat_item = self._tree.topLevelItem(i)
            visible_children = 0
            for j in range(cat_item.childCount()):
                child = cat_item.child(j)
                comp: ComponentDefinition | None = child.data(0, Qt.ItemDataRole.UserRole)
                show = not text or (
                    comp is not None and (
                        text in comp.name.lower()
                        or text in comp.description.lower()
                        or any(text in t.lower() for t in comp.tags)
                    )
                )
                child.setHidden(not show)
                if show:
                    visible_children += 1
            cat_item.setHidden(visible_children == 0)

    def _on_item_clicked(self, item: QTreeWidgetItem, column: int) -> None:
        comp: ComponentDefinition | None = item.data(0, Qt.ItemDataRole.UserRole)
        if comp is None:
            self._info_label.setText("选择一个元件查看详情")
            return

        params_text = ", ".join(
            f"{p.display_name or p.name}: {p.default} {p.unit}" for p in comp.parameters[:4]
        )
        ports_text = ", ".join(pt.name for pt in comp.ports[:4])

        self._info_label.setText(
            f"<b>{comp.name}</b><br/>"
            f"{comp.description}<br/><br/>"
            f"<b>参数:</b> {params_text}<br/>"
            f"<b>端口:</b> {ports_text}"
        )


class _DragComponentTree(QTreeWidget):
    """QTreeWidget subclass that initiates drag with component name as mime data."""

    def startDrag(self, supportedActions) -> None:
        item = self.currentItem()
        if item is None:
            return
        comp: ComponentDefinition | None = item.data(0, Qt.ItemDataRole.UserRole)
        if comp is None:
            return

        drag = QDrag(self)
        mime = QMimeData()
        mime.setText(comp.name)
        drag.setMimeData(mime)

        pixmap = QPixmap(80, 30)
        pixmap.fill(QColor(74, 144, 217, 200))
        painter = QPainter(pixmap)
        painter.setPen(Qt.GlobalColor.white)
        painter.setFont(QFont("Segoe UI", 8))
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, comp.name)
        painter.end()
        drag.setPixmap(pixmap)

        drag.exec(Qt.DropAction.CopyAction)
