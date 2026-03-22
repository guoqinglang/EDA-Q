"""
New Project dialog for creating quantum chip designs.

Guides the user through:
  1. Design name and description
  2. Topology selection (linear, grid, surface code, custom)
  3. Chip size and substrate parameters
  4. Preview of the generated topology
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox,
    QTextEdit, QGroupBox, QPushButton, QDialogButtonBox,
    QWidget, QFrame,
)


class NewProjectDialog(QDialog):
    """Dialog for creating a new quantum chip design project."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("新建量子芯片设计")
        self.setMinimumSize(520, 600)
        self.setModal(True)
        self._setup_ui()
        self._connect_signals()
        self._update_preview()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Header
        header = QLabel("创建新设计")
        header.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        layout.addWidget(header)

        # --- Basic Info ---
        basic_group = QGroupBox("基本信息")
        basic_form = QFormLayout(basic_group)

        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("例如: 20Q_Surface_Code")
        self._name_edit.setText("New_Design")
        basic_form.addRow("设计名称:", self._name_edit)

        self._desc_edit = QLineEdit()
        self._desc_edit.setPlaceholderText("设计描述 (可选)")
        basic_form.addRow("描述:", self._desc_edit)

        layout.addWidget(basic_group)

        # --- Topology ---
        topo_group = QGroupBox("拓扑结构")
        topo_layout = QVBoxLayout(topo_group)
        topo_form = QFormLayout()

        self._topo_combo = QComboBox()
        self._topo_combo.addItems([
            "自定义 (Custom)",
            "线性链 (Linear Chain)",
            "网格 (Grid)",
            "Heavy-Hex",
            "Surface Code",
        ])
        topo_form.addRow("拓扑类型:", self._topo_combo)

        self._qubit_spin = QSpinBox()
        self._qubit_spin.setRange(1, 1000)
        self._qubit_spin.setValue(5)
        topo_form.addRow("量子比特数:", self._qubit_spin)

        row_col_layout = QHBoxLayout()
        self._rows_spin = QSpinBox()
        self._rows_spin.setRange(1, 100)
        self._rows_spin.setValue(4)
        self._rows_label = QLabel("行数:")
        row_col_layout.addWidget(self._rows_label)
        row_col_layout.addWidget(self._rows_spin)

        self._cols_spin = QSpinBox()
        self._cols_spin.setRange(1, 100)
        self._cols_spin.setValue(5)
        self._cols_label = QLabel("列数:")
        row_col_layout.addWidget(self._cols_label)
        row_col_layout.addWidget(self._cols_spin)
        topo_form.addRow("网格尺寸:", row_col_layout)

        topo_layout.addLayout(topo_form)

        # Preview
        self._preview = QLabel()
        self._preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview.setMinimumHeight(80)
        self._preview.setStyleSheet(
            "background: #F5F6FA; border: 1px solid #E0E0E0; "
            "border-radius: 4px; padding: 8px; font-family: Consolas; font-size: 9pt;"
        )
        topo_layout.addWidget(self._preview)

        layout.addWidget(topo_group)

        # --- Chip Parameters ---
        chip_group = QGroupBox("芯片参数")
        chip_form = QFormLayout(chip_group)

        size_layout = QHBoxLayout()
        self._chip_x = QDoubleSpinBox()
        self._chip_x.setRange(1.0, 50.0)
        self._chip_x.setValue(10.0)
        self._chip_x.setSuffix(" mm")
        self._chip_x.setDecimals(1)
        size_layout.addWidget(QLabel("宽:"))
        size_layout.addWidget(self._chip_x)
        self._chip_y = QDoubleSpinBox()
        self._chip_y.setRange(1.0, 50.0)
        self._chip_y.setValue(10.0)
        self._chip_y.setSuffix(" mm")
        self._chip_y.setDecimals(1)
        size_layout.addWidget(QLabel("高:"))
        size_layout.addWidget(self._chip_y)
        chip_form.addRow("芯片尺寸:", size_layout)

        self._substrate_combo = QComboBox()
        self._substrate_combo.addItems(["硅 (Si)", "蓝宝石 (Al₂O₃)", "自定义"])
        chip_form.addRow("衬底材料:", self._substrate_combo)

        self._spacing_spin = QDoubleSpinBox()
        self._spacing_spin.setRange(0.1, 5.0)
        self._spacing_spin.setValue(1.0)
        self._spacing_spin.setSuffix(" mm")
        self._spacing_spin.setDecimals(2)
        chip_form.addRow("比特间距:", self._spacing_spin)

        layout.addWidget(chip_group)

        # --- Summary ---
        self._summary = QLabel()
        self._summary.setStyleSheet("color: #5F6368; font-size: 9pt; padding: 4px;")
        self._summary.setWordWrap(True)
        layout.addWidget(self._summary)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        ok_btn = buttons.button(QDialogButtonBox.StandardButton.Ok)
        ok_btn.setText("创建设计")
        ok_btn.setProperty("primary", True)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _connect_signals(self) -> None:
        self._topo_combo.currentIndexChanged.connect(self._on_topo_changed)
        self._qubit_spin.valueChanged.connect(self._update_preview)
        self._rows_spin.valueChanged.connect(self._on_grid_changed)
        self._cols_spin.valueChanged.connect(self._on_grid_changed)

    def _on_topo_changed(self, index: int) -> None:
        is_grid = index in (2, 3, 4)  # Grid, Heavy-Hex, Surface Code
        self._rows_label.setVisible(is_grid)
        self._rows_spin.setVisible(is_grid)
        self._cols_label.setVisible(is_grid)
        self._cols_spin.setVisible(is_grid)
        self._qubit_spin.setEnabled(not is_grid)

        if is_grid:
            self._qubit_spin.setValue(self._rows_spin.value() * self._cols_spin.value())

        self._update_preview()

    def _on_grid_changed(self) -> None:
        idx = self._topo_combo.currentIndex()
        if idx in (2, 3, 4):
            self._qubit_spin.setValue(self._rows_spin.value() * self._cols_spin.value())
        self._update_preview()

    def _update_preview(self) -> None:
        idx = self._topo_combo.currentIndex()
        n = self._qubit_spin.value()
        r = self._rows_spin.value()
        c = self._cols_spin.value()

        if idx == 0:  # Custom
            text = "自定义拓扑 — 在画布上自由放置元件"
        elif idx == 1:  # Linear
            nodes = " — ".join(f"Q{i}" for i in range(min(n, 8)))
            if n > 8:
                nodes += f" ... Q{n-1}"
            text = f"线性链: {nodes}"
        elif idx in (2, 3, 4):  # Grid / Heavy-Hex / Surface Code
            lines = []
            for row in range(min(r, 5)):
                line = "  ".join(f"Q{row*c+col:>2d}" for col in range(min(c, 6)))
                if c > 6:
                    line += "  ..."
                lines.append(line)
            if r > 5:
                lines.append("  ...")
            text = "\n".join(lines)
        else:
            text = ""

        topo_names = ["custom", "linear", "grid", "heavy_hex", "surface_code"]
        topo_type = topo_names[idx] if idx < len(topo_names) else "custom"

        self._preview.setText(text)
        self._summary.setText(
            f"<b>概要:</b> {topo_type} 拓扑, {n} 个量子比特, "
            f"芯片尺寸 {self._chip_x.value():.1f} × {self._chip_y.value():.1f} mm"
        )

    # --- Result Access ---

    def get_design_params(self) -> dict:
        idx = self._topo_combo.currentIndex()
        topo_map = ["custom", "linear", "grid", "grid", "grid"]
        return {
            "name": self._name_edit.text().strip() or "Untitled",
            "description": self._desc_edit.text().strip(),
            "topology_type": topo_map[idx],
            "num_qubits": self._qubit_spin.value(),
            "grid_rows": self._rows_spin.value() if idx >= 2 else 0,
            "grid_cols": self._cols_spin.value() if idx >= 2 else 0,
            "chip_size_x_mm": self._chip_x.value(),
            "chip_size_y_mm": self._chip_y.value(),
            "substrate": self._substrate_combo.currentText(),
            "spacing_mm": self._spacing_spin.value(),
        }
