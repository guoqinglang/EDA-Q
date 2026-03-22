"""
新建设计对话框 - 输入设计名称与拓扑参数
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QLabel,
    QLineEdit,
    QComboBox,
    QSpinBox,
    QPushButton,
    QDialogButtonBox,
)

from qeda.models.topology import TopologyType


class NewDesignDialog(QDialog):
    """新建设计向导对话框"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("新建设计")
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)

        form = QFormLayout()
        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("例如: 20Q_SurfaceCode")
        self._name_edit.setText("新建设计")
        form.addRow("设计名称:", self._name_edit)

        self._topology_combo = QComboBox()
        self._topology_combo.addItem("自定义 (空拓扑)", TopologyType.CUSTOM)
        self._topology_combo.addItem("线性链", TopologyType.LINEAR)
        self._topology_combo.addItem("矩形网格", TopologyType.GRID)
        self._topology_combo.addItem("表面码 (网格)", TopologyType.SURFACE_CODE)
        self._topology_combo.currentIndexChanged.connect(self._on_topology_changed)
        form.addRow("拓扑类型:", self._topology_combo)

        self._num_qubits_spin = QSpinBox()
        self._num_qubits_spin.setRange(1, 1000)
        self._num_qubits_spin.setValue(20)
        form.addRow("比特数量:", self._num_qubits_spin)

        self._grid_rows_spin = QSpinBox()
        self._grid_rows_spin.setRange(1, 50)
        self._grid_rows_spin.setValue(4)
        form.addRow("网格行数:", self._grid_rows_spin)

        self._grid_cols_spin = QSpinBox()
        self._grid_cols_spin.setRange(1, 50)
        self._grid_cols_spin.setValue(5)
        form.addRow("网格列数:", self._grid_cols_spin)

        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._on_topology_changed(0)

    def _on_topology_changed(self, index: int) -> None:
        topology = self._topology_combo.currentData()
        is_grid = topology in (TopologyType.GRID, TopologyType.SURFACE_CODE)
        is_linear = topology == TopologyType.LINEAR
        self._grid_rows_spin.setEnabled(is_grid)
        self._grid_cols_spin.setEnabled(is_grid)
        self._num_qubits_spin.setEnabled(is_linear)

    @property
    def design_name(self) -> str:
        return self._name_edit.text().strip() or "新建设计"

    @property
    def topology_type(self) -> TopologyType:
        return self._topology_combo.currentData()

    @property
    def num_qubits(self) -> int:
        return self._num_qubits_spin.value()

    @property
    def grid_rows(self) -> int:
        return self._grid_rows_spin.value()

    @property
    def grid_cols(self) -> int:
        return self._grid_cols_spin.value()
