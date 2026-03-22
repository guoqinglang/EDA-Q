"""
Property panel for editing selected component parameters.

Displays a property-grid with editable values. Changes propagate
through the event bus to update the canvas and code editor.
"""

from __future__ import annotations

from typing import Any, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QColor
from PySide6.QtWidgets import (
    QVBoxLayout, QWidget, QTreeWidget, QTreeWidgetItem,
    QLabel, QDoubleSpinBox, QLineEdit, QCheckBox,
    QComboBox, QStyledItemDelegate, QAbstractItemView,
    QHeaderView, QGroupBox,
)

from qeda.models.component import ComponentDefinition, ComponentInstance, ComponentParameter


class PropertyPanel(QWidget):
    """Editable property grid for the currently selected component."""

    property_changed = Signal(str, str, object)  # (instance_id, property_name, new_value)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._instance: Optional[ComponentInstance] = None
        self._definition: Optional[ComponentDefinition] = None
        self._updating = False
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        self._title = QLabel("未选中任何元件")
        self._title.setStyleSheet("font-weight: bold; font-size: 11pt; padding: 4px;")
        layout.addWidget(self._title)

        # Basic properties group
        self._basic_group = QGroupBox("基本属性")
        basic_layout = QVBoxLayout(self._basic_group)
        self._basic_tree = QTreeWidget()
        self._basic_tree.setHeaderLabels(["属性", "值"])
        self._basic_tree.setAlternatingRowColors(True)
        self._basic_tree.setRootIsDecorated(False)
        self._basic_tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self._basic_tree.itemChanged.connect(self._on_basic_changed)
        basic_layout.addWidget(self._basic_tree)
        layout.addWidget(self._basic_group)

        # Component parameters group
        self._params_group = QGroupBox("元件参数")
        params_layout = QVBoxLayout(self._params_group)
        self._params_tree = QTreeWidget()
        self._params_tree.setHeaderLabels(["参数", "值", "单位"])
        self._params_tree.setAlternatingRowColors(True)
        self._params_tree.setRootIsDecorated(False)
        self._params_tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self._params_tree.itemChanged.connect(self._on_param_changed)
        params_layout.addWidget(self._params_tree)
        layout.addWidget(self._params_group)

        # Empty state
        self._empty_label = QLabel("在画布上选择元件以查看和编辑属性")
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label.setStyleSheet("color: #9AA0AE; padding: 20px;")
        layout.addWidget(self._empty_label)

        self._basic_group.hide()
        self._params_group.hide()

    def set_component(
        self,
        instance: ComponentInstance | None,
        definition: ComponentDefinition | None = None,
    ) -> None:
        self._instance = instance
        self._definition = definition
        self._refresh()

    def clear(self) -> None:
        self._instance = None
        self._definition = None
        self._refresh()

    def _refresh(self) -> None:
        self._updating = True
        self._basic_tree.clear()
        self._params_tree.clear()

        if self._instance is None:
            self._title.setText("未选中任何元件")
            self._basic_group.hide()
            self._params_group.hide()
            self._empty_label.show()
            self._updating = False
            return

        self._empty_label.hide()
        self._basic_group.show()
        self._params_group.show()

        inst = self._instance
        self._title.setText(f"{inst.name}")

        # Basic properties
        basics: list[tuple[str, str, str]] = [
            ("名称", inst.name, "name"),
            ("X 位置 (mm)", f"{inst.position_x * 1000:.4f}", "position_x"),
            ("Y 位置 (mm)", f"{inst.position_y * 1000:.4f}", "position_y"),
            ("旋转角度 (°)", f"{inst.rotation:.1f}", "rotation"),
            ("实例 ID", inst.instance_id, "_readonly"),
        ]

        for label, value, key in basics:
            item = QTreeWidgetItem(self._basic_tree, [label, value])
            item.setData(0, Qt.ItemDataRole.UserRole, key)
            if key != "_readonly":
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
            else:
                item.setForeground(1, QColor("#9AA0AE"))

        # Component parameters
        for key, value in inst.parameters.items():
            param_def = self._definition.get_parameter(key) if self._definition else None
            display_name = param_def.display_name if param_def else key
            unit = param_def.unit if param_def else ""

            item = QTreeWidgetItem(self._params_tree, [
                display_name or key,
                str(value),
                unit,
            ])
            item.setData(0, Qt.ItemDataRole.UserRole, key)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)

            if param_def and param_def.description:
                item.setToolTip(0, param_def.description)
                if param_def.min_value is not None and param_def.max_value is not None:
                    item.setToolTip(1, f"范围: {param_def.min_value} ~ {param_def.max_value}")

        self._updating = False

    def _on_basic_changed(self, item: QTreeWidgetItem, column: int) -> None:
        if self._updating or self._instance is None or column != 1:
            return

        key = item.data(0, Qt.ItemDataRole.UserRole)
        if key == "_readonly":
            return

        value_str = item.text(1)
        try:
            if key == "name":
                self._instance.name = value_str
                self._title.setText(value_str)
                self.property_changed.emit(self._instance.instance_id, key, value_str)
            elif key in ("position_x", "position_y"):
                val_m = float(value_str) * 0.001  # mm → m
                setattr(self._instance, key, val_m)
                self.property_changed.emit(self._instance.instance_id, key, val_m)
            elif key == "rotation":
                val = float(value_str)
                self._instance.rotation = val
                self.property_changed.emit(self._instance.instance_id, key, val)
        except ValueError:
            pass

    def _on_param_changed(self, item: QTreeWidgetItem, column: int) -> None:
        if self._updating or self._instance is None or column != 1:
            return

        key = item.data(0, Qt.ItemDataRole.UserRole)
        value_str = item.text(1)

        try:
            value: Any = float(value_str)
        except ValueError:
            value = value_str

        param_def = self._definition.get_parameter(key) if self._definition else None
        if param_def and isinstance(value, float):
            if not param_def.validate_value(value):
                item.setForeground(1, QColor("#D32F2F"))
                return
            item.setForeground(1, QColor("#1A1A2E"))

        self._instance.parameters[key] = value
        self.property_changed.emit(self._instance.instance_id, f"param.{key}", value)
