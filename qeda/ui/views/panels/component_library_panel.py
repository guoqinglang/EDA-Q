"""
元件库面板 - 支持拖拽到画布添加元件

从 ComponentService 加载元件定义，按类别组织树形列表。
拖拽时通过 MIME 传递 definition_id，画布接收后创建 ComponentInstance。
"""

from __future__ import annotations

import json
from typing import Optional

from PySide6.QtCore import Qt, QMimeData, QPoint
from PySide6.QtGui import QDrag
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QTreeWidget,
    QTreeWidgetItem,
    QLineEdit,
)


from qeda.models.component import ComponentDefinition, ComponentCategory


MIME_TYPE = "application/x-qeda-component"


class ComponentLibraryTree(QTreeWidget):
    """支持拖拽 MIME 的元件树。"""

    def startDrag(self, supported_actions) -> None:
        item = self.currentItem()
        if not item:
            return
        definition_id = item.data(0, Qt.ItemDataRole.UserRole)
        if not definition_id:
            return
        mime = QMimeData()
        mime.setData(MIME_TYPE, json.dumps({
            "definition_id": definition_id,
            "name": item.text(0),
        }).encode("utf-8"))
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.exec(Qt.DropAction.CopyAction)


class ComponentLibraryPanel(QWidget):
    """
    元件库面板：树形列表 + 搜索，支持拖拽到画布。
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._definitions: dict[str, ComponentDefinition] = {}
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)

        self._search = QLineEdit()
        self._search.setPlaceholderText("搜索元件...")
        self._search.textChanged.connect(self._filter_tree)
        layout.addWidget(self._search)

        self._tree = ComponentLibraryTree()
        self._tree.setHeaderLabels(["元件", "类型"])
        self._tree.setAlternatingRowColors(True)
        self._tree.setDragEnabled(True)
        self._tree.setDragDropMode(QTreeWidget.DragDropMode.DragOnly)
        self._tree.setDefaultDropAction(Qt.DropAction.IgnoreAction)
        self._tree.itemDoubleClicked.connect(self._on_item_double_click)
        layout.addWidget(self._tree)

    def load_from_url(self, base_url: str) -> None:
        """从 Sidecar API 异步加载元件库，保持 UI 分层。"""

        def _run() -> None:
            from PySide6.QtCore import QTimer

            try:
                import httpx
                with httpx.Client(timeout=5.0) as client:
                    resp = client.get(f"{base_url}/api/v1/components")
                    resp.raise_for_status()
                    data = resp.json()
                defs = [ComponentDefinition.model_validate(d) for d in data]
                QTimer.singleShot(0, lambda: self.load_from_definitions(defs))
            except Exception:
                QTimer.singleShot(0, self._load_fallback)

        import threading
        threading.Thread(target=_run, daemon=True).start()

    def _load_fallback(self) -> None:
        """Sidecar 不可用时，使用内置默认元件。"""
        from qeda.models.component import XMON_TRANSMON, CPW_RESONATOR, TUNABLE_COUPLER
        self.load_from_definitions([XMON_TRANSMON, CPW_RESONATOR, TUNABLE_COUPLER])

    def load_from_definitions(self, definitions: list[ComponentDefinition]) -> None:
        """从 ComponentDefinition 列表加载元件库。"""
        self._definitions.clear()
        self._tree.clear()

        by_category: dict[str, list[ComponentDefinition]] = {}
        for comp in definitions:
            self._definitions[comp.component_id] = comp
            cat = comp.category.value
            if cat not in by_category:
                by_category[cat] = []
            by_category[cat].append(comp)

        cat_order = ["qubit", "coupler", "resonator", "control_line", "readout_line", "airbridge", "custom"]
        for cat in cat_order:
            if cat not in by_category:
                continue
            cat_item = QTreeWidgetItem(self._tree, [_cat_display_name(cat), cat])
            cat_item.setExpanded(True)
            for comp in by_category[cat]:
                child = QTreeWidgetItem(cat_item, [comp.name, comp.category.value])
                child.setData(0, Qt.ItemDataRole.UserRole, comp.component_id)
                child.setFlags(child.flags() | Qt.ItemFlag.ItemIsDragEnabled)

        self._tree.expandAll()

    def _filter_tree(self, text: str) -> None:
        """按搜索文本过滤树项。"""
        text = text.strip().lower()
        def set_visible(item: QTreeWidgetItem, visible: bool) -> None:
            item.setHidden(not visible)
            for i in range(item.childCount()):
                set_visible(item.child(i), visible)

        for i in range(self._tree.topLevelItemCount()):
            cat_item = self._tree.topLevelItem(i)
            if not text:
                cat_item.setHidden(False)
                for j in range(cat_item.childCount()):
                    cat_item.child(j).setHidden(False)
                continue

            any_visible = False
            for j in range(cat_item.childCount()):
                child = cat_item.child(j)
                comp_name = child.text(0).lower()
                visible = text in comp_name
                child.setHidden(not visible)
                if visible:
                    any_visible = True
            cat_item.setHidden(not any_visible)

    def _on_item_double_click(self, item: QTreeWidgetItem) -> None:
        """双击时选中，用户可拖拽到画布。"""
        pass

    def get_definition(self, definition_id: str) -> ComponentDefinition | None:
        return self._definitions.get(definition_id)


def _cat_display_name(cat: str) -> str:
    names = {
        "qubit": "量子比特",
        "coupler": "耦合器",
        "resonator": "谐振器",
        "control_line": "控制线",
        "readout_line": "读出门",
        "airbridge": "空气桥",
        "launch_pad": "焊盘",
        "junction": "约瑟夫森结",
        "flux_line": "磁通线",
        "custom": "自定义",
    }
    return names.get(cat, cat)
