"""
New Project Dialog for GJ-QEDA
Provides a wizard-style dialog for creating new quantum chip design projects.
"""

import os
import datetime
import logging
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QFont, QIcon, QPixmap, QPainter, QColor, QPen
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QLineEdit, QPushButton, QComboBox, QSpinBox, QDoubleSpinBox,
    QGroupBox, QFileDialog, QMessageBox, QFrame, QCheckBox,
    QRadioButton, QButtonGroup, QWidget, QSizePolicy, QTextEdit
)

from GUI.gui_modules.Global.i18n import tr

logger = logging.getLogger(__name__)

# ── Template engine integration ──
try:
    from api.templates import TemplateRegistry
    _template_registry = TemplateRegistry()
    _HAS_TEMPLATE_ENGINE = True
except Exception:
    _HAS_TEMPLATE_ENGINE = False
    _template_registry = None


class ChipTemplateCard(QFrame):
    """A clickable card widget representing a chip template."""

    def __init__(self, template_id, title, description, qubit_count, icon_text="", parent=None):
        super().__init__(parent)
        self.template_id = template_id
        self.selected = False

        self.setFixedSize(160, 180)
        self.setCursor(Qt.PointingHandCursor)
        self._update_style()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 12, 10, 10)
        layout.setSpacing(6)

        # Icon area
        icon_label = QLabel(icon_text if icon_text else "⬡")
        icon_label.setAlignment(Qt.AlignCenter)
        icon_label.setFont(QFont("Segoe UI", 28))
        icon_label.setStyleSheet("color: #1a73e8;")
        layout.addWidget(icon_label)

        # Title
        title_label = QLabel(title)
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setFont(QFont("Segoe UI", 10, QFont.Bold))
        title_label.setWordWrap(True)
        layout.addWidget(title_label)

        # Description
        desc_label = QLabel(description)
        desc_label.setAlignment(Qt.AlignCenter)
        desc_label.setFont(QFont("Segoe UI", 8))
        desc_label.setStyleSheet("color: #666;")
        desc_label.setWordWrap(True)
        layout.addWidget(desc_label)

        # Qubit count
        if qubit_count is not None:
            count_label = QLabel(f"{qubit_count} Qubits")
            count_label.setAlignment(Qt.AlignCenter)
            count_label.setFont(QFont("Segoe UI", 8))
            count_label.setStyleSheet("color: #888;")
            layout.addWidget(count_label)

        layout.addStretch()

    def set_selected(self, selected):
        self.selected = selected
        self._update_style()

    def _update_style(self):
        if self.selected:
            self.setStyleSheet("""
                ChipTemplateCard {
                    border: 2px solid #1a73e8;
                    border-radius: 8px;
                    background-color: #e8f0fe;
                }
            """)
        else:
            self.setStyleSheet("""
                ChipTemplateCard {
                    border: 1px solid #ddd;
                    border-radius: 8px;
                    background-color: #fafafa;
                }
                ChipTemplateCard:hover {
                    border: 1px solid #1a73e8;
                    background-color: #f0f6ff;
                }
            """)

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        # Notify parent dialog
        dialog = self.window()
        if hasattr(dialog, '_on_template_selected'):
            dialog._on_template_selected(self.template_id)


class NewProjectDialog(QDialog):
    """
    A comprehensive new project dialog for GJ-QEDA.
    Lets users configure project name, location, chip template, and basic parameters.
    """

    # Template definitions
    TEMPLATES = {
        'blank':  {'qubits': 0,  'chip_w': 10.0, 'chip_h': 10.0,
                   'title_zh': '空白项目', 'title_en': 'Blank Project',
                   'desc_zh': '从零开始设计', 'desc_en': 'Start from scratch',
                   'icon': '📄'},
        '1bit':   {'qubits': 1,  'chip_w': 8.0,  'chip_h': 8.0,
                   'title_zh': '单比特芯片', 'title_en': '1-Qubit Chip',
                   'desc_zh': '含读取线和控制线', 'desc_en': 'With readout & control',
                   'icon': '⬡'},
        '2bit':   {'qubits': 2,  'chip_w': 10.0, 'chip_h': 10.0,
                   'title_zh': '双比特芯片', 'title_en': '2-Qubit Chip',
                   'desc_zh': '含耦合器和读取线', 'desc_en': 'With coupler & readout',
                   'icon': '⬡⬡'},
        '4bit':   {'qubits': 4,  'chip_w': 12.0, 'chip_h': 12.0,
                   'title_zh': '四比特芯片', 'title_en': '4-Qubit Chip',
                   'desc_zh': '2×2 方形晶格', 'desc_en': '2×2 square lattice',
                   'icon': '⬡⬡\n⬡⬡'},
        '20bit':  {'qubits': 20, 'chip_w': 20.0, 'chip_h': 20.0,
                   'title_zh': '20比特芯片', 'title_en': '20-Qubit Chip',
                   'desc_zh': '4×5 方形晶格', 'desc_en': '4×5 square lattice',
                   'icon': '🔲'},
        'custom': {'qubits': None, 'chip_w': 10.0, 'chip_h': 10.0,
                   'title_zh': '自定义', 'title_en': 'Custom',
                   'desc_zh': '自定义比特数和布局', 'desc_en': 'Custom qubit count & layout',
                   'icon': '⚙'},
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("new_project.title"))
        self.setMinimumSize(720, 620)
        self.resize(760, 650)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        self._selected_template = 'blank'
        self._template_cards = {}

        self._init_ui()
        self._on_template_selected('blank')  # Default selection

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(24, 20, 24, 16)
        main_layout.setSpacing(16)

        # ── Title ──
        title_label = QLabel(tr("new_project.header"))
        title_label.setFont(QFont("Segoe UI", 16, QFont.Bold))
        title_label.setStyleSheet("color: #1a73e8;")
        main_layout.addWidget(title_label)

        subtitle = QLabel(tr("new_project.subtitle"))
        subtitle.setFont(QFont("Segoe UI", 9))
        subtitle.setStyleSheet("color: #666;")
        main_layout.addWidget(subtitle)

        # ── Project Info Group ──
        info_group = QGroupBox(tr("new_project.project_info"))
        info_group.setFont(QFont("Segoe UI", 9, QFont.Bold))
        info_layout = QGridLayout(info_group)
        info_layout.setContentsMargins(12, 18, 12, 12)
        info_layout.setSpacing(8)

        # Project name
        info_layout.addWidget(QLabel(tr("new_project.name")), 0, 0)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText(tr("new_project.name_placeholder"))
        default_name = f"QChip_{datetime.datetime.now().strftime('%Y%m%d_%H%M')}"
        self.name_edit.setText(default_name)
        self.name_edit.setMinimumHeight(28)
        info_layout.addWidget(self.name_edit, 0, 1, 1, 2)

        # Save location
        info_layout.addWidget(QLabel(tr("new_project.location")), 1, 0)
        self.location_edit = QLineEdit()
        default_loc = os.path.join(os.path.expanduser("~"), "GJ-QEDA-Projects")
        self.location_edit.setText(default_loc)
        self.location_edit.setMinimumHeight(28)
        info_layout.addWidget(self.location_edit, 1, 1)

        browse_btn = QPushButton(tr("new_project.browse"))
        browse_btn.setFixedWidth(80)
        browse_btn.setMinimumHeight(28)
        browse_btn.clicked.connect(self._browse_location)
        info_layout.addWidget(browse_btn, 1, 2)

        # Project path preview
        info_layout.addWidget(QLabel(tr("new_project.full_path")), 2, 0)
        self.path_preview = QLabel()
        self.path_preview.setStyleSheet("color: #888; font-size: 11px;")
        self.path_preview.setWordWrap(True)
        info_layout.addWidget(self.path_preview, 2, 1, 1, 2)

        self.name_edit.textChanged.connect(self._update_path_preview)
        self.location_edit.textChanged.connect(self._update_path_preview)

        main_layout.addWidget(info_group)

        # ── Template Selection Group ──
        template_group = QGroupBox(tr("new_project.chip_template"))
        template_group.setFont(QFont("Segoe UI", 9, QFont.Bold))
        template_layout = QVBoxLayout(template_group)
        template_layout.setContentsMargins(12, 18, 12, 12)

        # Template cards row
        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(10)

        for tid, tdata in self.TEMPLATES.items():
            # Use i18n titles or fall back
            title = tr(f"new_project.template.{tid}.title")
            desc = tr(f"new_project.template.{tid}.desc")
            # fallback if tr returns key
            if title.startswith("new_project."):
                title = tdata.get('title_en', tid)
            if desc.startswith("new_project."):
                desc = tdata.get('desc_en', '')

            card = ChipTemplateCard(
                template_id=tid,
                title=title,
                description=desc,
                qubit_count=tdata['qubits'],
                icon_text=tdata['icon'],
                parent=self
            )
            cards_layout.addWidget(card)
            self._template_cards[tid] = card

        cards_layout.addStretch()
        template_layout.addLayout(cards_layout)

        main_layout.addWidget(template_group)

        # ── Chip Parameters Group ──
        params_group = QGroupBox(tr("new_project.chip_params"))
        params_group.setFont(QFont("Segoe UI", 9, QFont.Bold))
        params_layout = QGridLayout(params_group)
        params_layout.setContentsMargins(12, 18, 12, 12)
        params_layout.setSpacing(8)

        # Chip width
        params_layout.addWidget(QLabel(tr("new_project.chip_width")), 0, 0)
        self.chip_w_spin = QDoubleSpinBox()
        self.chip_w_spin.setRange(1.0, 100.0)
        self.chip_w_spin.setValue(10.0)
        self.chip_w_spin.setSuffix(" mm")
        self.chip_w_spin.setDecimals(1)
        self.chip_w_spin.setSingleStep(0.5)
        self.chip_w_spin.setMinimumHeight(28)
        params_layout.addWidget(self.chip_w_spin, 0, 1)

        # Chip height
        params_layout.addWidget(QLabel(tr("new_project.chip_height")), 0, 2)
        self.chip_h_spin = QDoubleSpinBox()
        self.chip_h_spin.setRange(1.0, 100.0)
        self.chip_h_spin.setValue(10.0)
        self.chip_h_spin.setSuffix(" mm")
        self.chip_h_spin.setDecimals(1)
        self.chip_h_spin.setSingleStep(0.5)
        self.chip_h_spin.setMinimumHeight(28)
        params_layout.addWidget(self.chip_h_spin, 0, 3)

        # Number of qubits (for custom template)
        params_layout.addWidget(QLabel(tr("new_project.num_qubits")), 1, 0)
        self.qubit_spin = QSpinBox()
        self.qubit_spin.setRange(1, 200)
        self.qubit_spin.setValue(4)
        self.qubit_spin.setMinimumHeight(28)
        params_layout.addWidget(self.qubit_spin, 1, 1)

        # Lattice arrangement
        params_layout.addWidget(QLabel(tr("new_project.lattice")), 1, 2)
        self.lattice_combo = QComboBox()
        self.lattice_combo.addItem(tr("new_project.lattice_square"), "square")
        self.lattice_combo.addItem(tr("new_project.lattice_linear"), "linear")
        self.lattice_combo.addItem(tr("new_project.lattice_hexagonal"), "hexagonal")
        self.lattice_combo.setMinimumHeight(28)
        params_layout.addWidget(self.lattice_combo, 1, 3)

        # Substrate material
        params_layout.addWidget(QLabel(tr("new_project.substrate")), 2, 0)
        self.substrate_combo = QComboBox()
        self.substrate_combo.addItem("Silicon (Si)", "silicon")
        self.substrate_combo.addItem("Sapphire (Al₂O₃)", "sapphire")
        self.substrate_combo.addItem("GaAs", "gaas")
        self.substrate_combo.setMinimumHeight(28)
        params_layout.addWidget(self.substrate_combo, 2, 1)

        # Qubit type
        params_layout.addWidget(QLabel(tr("new_project.qubit_type")), 2, 2)
        self.qubit_type_combo = QComboBox()
        self.qubit_type_combo.addItem("Transmon", "transmon")
        self.qubit_type_combo.addItem("Xmon", "xmon")
        self.qubit_type_combo.addItem("Fluxonium", "fluxonium")
        self.qubit_type_combo.setMinimumHeight(28)
        params_layout.addWidget(self.qubit_type_combo, 2, 3)

        main_layout.addWidget(params_group)

        # ── Options ──
        options_layout = QHBoxLayout()
        self.gen_code_check = QCheckBox(tr("new_project.gen_init_code"))
        self.gen_code_check.setChecked(True)
        options_layout.addWidget(self.gen_code_check)

        self.open_editor_check = QCheckBox(tr("new_project.open_in_editor"))
        self.open_editor_check.setChecked(True)
        options_layout.addWidget(self.open_editor_check)

        options_layout.addStretch()
        main_layout.addLayout(options_layout)

        main_layout.addStretch()

        # ── Buttons ──
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        cancel_btn = QPushButton(tr("dialog.cancel"))
        cancel_btn.setFixedSize(100, 34)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        create_btn = QPushButton(tr("new_project.create"))
        create_btn.setFixedSize(140, 34)
        create_btn.setDefault(True)
        create_btn.setStyleSheet("""
            QPushButton {
                background-color: #1a73e8;
                color: white;
                border: none;
                border-radius: 4px;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #1557b0;
            }
            QPushButton:pressed {
                background-color: #104090;
            }
        """)
        create_btn.clicked.connect(self._on_create)
        btn_layout.addWidget(create_btn)

        main_layout.addLayout(btn_layout)

        self._update_path_preview()

    # ── Template selection ──
    def _on_template_selected(self, template_id):
        self._selected_template = template_id

        # Update card visuals
        for tid, card in self._template_cards.items():
            card.set_selected(tid == template_id)

        # Update parameter fields based on template
        tdata = self.TEMPLATES.get(template_id, {})
        if tdata.get('chip_w'):
            self.chip_w_spin.setValue(tdata['chip_w'])
        if tdata.get('chip_h'):
            self.chip_h_spin.setValue(tdata['chip_h'])

        is_custom = (template_id == 'custom')
        self.qubit_spin.setEnabled(is_custom)
        self.lattice_combo.setEnabled(is_custom or template_id in ('4bit', '20bit'))

        if tdata.get('qubits') is not None:
            self.qubit_spin.setValue(tdata['qubits'])

    # ── Browse location ──
    def _browse_location(self):
        path = QFileDialog.getExistingDirectory(
            self,
            tr("new_project.select_location"),
            self.location_edit.text()
        )
        if path:
            self.location_edit.setText(path)

    # ── Path preview ──
    def _update_path_preview(self):
        name = self.name_edit.text().strip()
        loc = self.location_edit.text().strip()
        if name and loc:
            full = os.path.join(loc, name)
            self.path_preview.setText(full)
        else:
            self.path_preview.setText("—")

    # ── Create project ──
    def _on_create(self):
        name = self.name_edit.text().strip()
        location = self.location_edit.text().strip()

        # Validation
        if not name:
            QMessageBox.warning(self, tr("dialog.warning"), tr("new_project.err_no_name"))
            self.name_edit.setFocus()
            return

        if not location:
            QMessageBox.warning(self, tr("dialog.warning"), tr("new_project.err_no_location"))
            self.location_edit.setFocus()
            return

        # Check for invalid characters in project name
        invalid_chars = '<>:"/\\|?*'
        if any(c in name for c in invalid_chars):
            QMessageBox.warning(
                self, tr("dialog.warning"),
                tr("new_project.err_invalid_name")
            )
            self.name_edit.setFocus()
            return

        project_dir = os.path.join(location, name)

        # Check if directory already exists
        if os.path.exists(project_dir):
            reply = QMessageBox.question(
                self,
                tr("dialog.confirm"),
                tr("new_project.dir_exists"),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply == QMessageBox.No:
                return

        self.accept()

    # ── Result getters ──
    def get_project_config(self):
        """Return the complete project configuration dict."""
        template_id = self._selected_template
        tdata = self.TEMPLATES.get(template_id, {})

        qubits = self.qubit_spin.value() if template_id == 'custom' else tdata.get('qubits', 0)

        return {
            'name': self.name_edit.text().strip(),
            'location': self.location_edit.text().strip(),
            'project_dir': os.path.join(
                self.location_edit.text().strip(),
                self.name_edit.text().strip()
            ),
            'template': template_id,
            'chip_width_mm': self.chip_w_spin.value(),
            'chip_height_mm': self.chip_h_spin.value(),
            'num_qubits': qubits,
            'lattice': self.lattice_combo.currentData(),
            'substrate': self.substrate_combo.currentData(),
            'qubit_type': self.qubit_type_combo.currentData(),
            'generate_code': self.gen_code_check.isChecked(),
            'open_in_editor': self.open_editor_check.isChecked(),
        }


def generate_initial_code(config: dict) -> str:
    """
    Generate initial Python design code based on project configuration.
    Uses the QDALayoutTemplate engine when a matching registered template
    is available; otherwise falls back to the original hard-coded code generation.
    """
    # ── Try the template engine first ──
    if _HAS_TEMPLATE_ENGINE:
        template_map = {
            '1bit': 'single_qubit_v1',
            '4bit': 'transmon_grid_v1',
            '20bit': 'transmon_grid_v1',
            'custom': 'custom_v1',
            '2bit': 'linear_chain_v1',
        }
        engine_id = template_map.get(config.get('template'))
        if engine_id:
            tmpl = _template_registry.get_template(engine_id)
            if tmpl:
                try:
                    params = _build_template_params(config, engine_id)
                    code = tmpl.generate_code(params)
                    logger.debug("Code generated via template engine: %s", engine_id)
                    return code
                except Exception as exc:
                    logger.warning("Template engine fallback: %s", exc)

    # ── Original hard-coded generation (kept as fallback) ──
    template = config.get('template', 'blank')
    name = config.get('name', 'MyChip')
    chip_w = config.get('chip_width_mm', 10.0)
    chip_h = config.get('chip_height_mm', 10.0)
    n_qubits = config.get('num_qubits', 0)
    lattice = config.get('lattice', 'square')
    substrate = config.get('substrate', 'silicon')
    qubit_type = config.get('qubit_type', 'transmon')

    lines = [
        f'"""\nGJ-QEDA Design: {name}\nTemplate: {template}\nCreated: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}\n"""\n',
        'from api.design import Design\n',
        f'# ── Create design ──',
        f'design = Design()',
        f'',
        f'# ── Chip parameters ──',
        f'design.gds.options.chip_width  = {chip_w * 1000:.0f}   # um',
        f'design.gds.options.chip_height = {chip_h * 1000:.0f}   # um',
        f'',
    ]

    if template == 'blank':
        lines += [
            '# Blank project — add your components here',
            '# Example:',
            '# design.gds.qubits.add("Q0", type="Transmon", pos_x=0, pos_y=0)',
            '',
        ]

    elif template == '1bit':
        lines += [
            '# ── Single-qubit chip ──',
            'design.topology.options.num_qubits = 1',
            '',
            '# Add qubit',
            f'design.gds.qubits.add("Q0", type="{qubit_type.capitalize()}", pos_x=0, pos_y=0)',
            '',
            '# Add readout resonator',
            'design.gds.resonators.add("R0", qubit="Q0", frequency=6.5e9)',
            '',
            '# Add control lines',
            'design.gds.control_lines.add("XY0", qubit="Q0", line_type="xy")',
            'design.gds.control_lines.add("Z0",  qubit="Q0", line_type="z")',
            '',
            '# Add readout line',
            'design.gds.readout_lines.add("RL0", resonator="R0")',
            '',
            '# Add launchpads',
            'for i in range(6):',
            '    design.gds.launchpads.add(f"LP{i}")',
            '',
        ]

    elif template == '2bit':
        lines += [
            '# ── Two-qubit chip ──',
            'design.topology.options.num_qubits = 2',
            '',
            '# Add qubits',
            f'design.gds.qubits.add("Q0", type="{qubit_type.capitalize()}", pos_x=-800, pos_y=0)',
            f'design.gds.qubits.add("Q1", type="{qubit_type.capitalize()}", pos_x=800,  pos_y=0)',
            '',
            '# Add coupler',
            'design.gds.couplers.add("C01", qubit_a="Q0", qubit_b="Q1")',
            '',
            '# Add readout resonators',
            'design.gds.resonators.add("R0", qubit="Q0", frequency=6.5e9)',
            'design.gds.resonators.add("R1", qubit="Q1", frequency=7.0e9)',
            '',
            '# Add control lines',
            'for qi in range(2):',
            '    design.gds.control_lines.add(f"XY{qi}", qubit=f"Q{qi}", line_type="xy")',
            '    design.gds.control_lines.add(f"Z{qi}",  qubit=f"Q{qi}", line_type="z")',
            '',
            '# Add readout lines',
            'design.gds.readout_lines.add("RL0", resonator="R0")',
            'design.gds.readout_lines.add("RL1", resonator="R1")',
            '',
            '# Add launchpads',
            'for i in range(10):',
            '    design.gds.launchpads.add(f"LP{i}")',
            '',
        ]

    elif template == '4bit':
        lines += [
            '# ── 4-qubit chip (2x2 lattice) ──',
            'design.topology.options.num_qubits = 4',
            '',
            '# Arrange qubits in 2x2 grid',
            'positions = [(-800, 800), (800, 800), (-800, -800), (800, -800)]',
            'for i, (px, py) in enumerate(positions):',
            f'    design.gds.qubits.add(f"Q{{i}}", type="{qubit_type.capitalize()}", pos_x=px, pos_y=py)',
            '',
            '# Add couplers (nearest-neighbor)',
            'couplings = [(0,1), (0,2), (1,3), (2,3)]',
            'for a, b in couplings:',
            '    design.gds.couplers.add(f"C{a}{b}", qubit_a=f"Q{a}", qubit_b=f"Q{b}")',
            '',
            '# Add readout resonators',
            'for i in range(4):',
            '    design.gds.resonators.add(f"R{i}", qubit=f"Q{i}", frequency=6.0e9 + i*0.5e9)',
            '',
            '# Add control lines',
            'for i in range(4):',
            '    design.gds.control_lines.add(f"XY{i}", qubit=f"Q{i}", line_type="xy")',
            '    design.gds.control_lines.add(f"Z{i}",  qubit=f"Q{i}", line_type="z")',
            '',
            '# Add launchpads',
            'for i in range(16):',
            '    design.gds.launchpads.add(f"LP{i}")',
            '',
        ]

    elif template == '20bit':
        lines += [
            '# ── 20-qubit chip (4x5 square lattice) ──',
            'design.topology.options.num_qubits = 20',
            '',
            '# Arrange qubits in 4 columns x 5 rows',
            'COLS, ROWS = 4, 5',
            'SPACING = 1500  # um',
            'for row in range(ROWS):',
            '    for col in range(COLS):',
            '        qi = row * COLS + col',
            '        px = (col - (COLS-1)/2) * SPACING',
            '        py = (row - (ROWS-1)/2) * SPACING',
            f'        design.gds.qubits.add(f"Q{{qi}}", type="{qubit_type.capitalize()}", pos_x=px, pos_y=py)',
            '',
            '# Add nearest-neighbor couplers',
            'for row in range(ROWS):',
            '    for col in range(COLS):',
            '        qi = row * COLS + col',
            '        if col < COLS - 1:  # horizontal',
            '            qj = qi + 1',
            '            design.gds.couplers.add(f"C{qi}_{qj}", qubit_a=f"Q{qi}", qubit_b=f"Q{qj}")',
            '        if row < ROWS - 1:  # vertical',
            '            qj = qi + COLS',
            '            design.gds.couplers.add(f"C{qi}_{qj}", qubit_a=f"Q{qi}", qubit_b=f"Q{qj}")',
            '',
            '# Add readout resonators and control lines',
            'for i in range(20):',
            '    design.gds.resonators.add(f"R{i}", qubit=f"Q{i}")',
            '    design.gds.control_lines.add(f"XY{i}", qubit=f"Q{i}", line_type="xy")',
            '    design.gds.control_lines.add(f"Z{i}",  qubit=f"Q{i}", line_type="z")',
            '',
            '# Add launchpads (perimeter)',
            'for i in range(48):',
            '    design.gds.launchpads.add(f"LP{i}")',
            '',
        ]

    elif template == 'custom':
        lines += [
            f'# ── Custom chip: {n_qubits} qubits, {lattice} lattice ──',
            f'design.topology.options.num_qubits = {n_qubits}',
            '',
        ]
        if lattice == 'square':
            lines += [
                '# Auto-compute grid dimensions',
                'import math',
                f'n = {n_qubits}',
                'cols = math.ceil(math.sqrt(n))',
                'rows = math.ceil(n / cols)',
                'SPACING = 1500  # um',
                '',
                'for idx in range(n):',
                '    row, col = divmod(idx, cols)',
                '    px = (col - (cols-1)/2) * SPACING',
                '    py = (row - (rows-1)/2) * SPACING',
                f'    design.gds.qubits.add(f"Q{{idx}}", type="{qubit_type.capitalize()}", pos_x=px, pos_y=py)',
                '',
            ]
        elif lattice == 'linear':
            lines += [
                f'SPACING = 1500  # um',
                f'for i in range({n_qubits}):',
                f'    px = (i - ({n_qubits}-1)/2) * SPACING',
                f'    design.gds.qubits.add(f"Q{{i}}", type="{qubit_type.capitalize()}", pos_x=px, pos_y=0)',
                '',
            ]
        elif lattice == 'hexagonal':
            lines += [
                'import math',
                f'n = {n_qubits}',
                'cols = math.ceil(math.sqrt(n))',
                'SPACING = 1500  # um',
                '',
                'for idx in range(n):',
                '    row, col = divmod(idx, cols)',
                '    px = (col - (cols-1)/2) * SPACING',
                '    py = (row - (cols-1)/2) * SPACING * math.sqrt(3)/2',
                '    if row % 2 == 1:',
                '        px += SPACING / 2',
                f'    design.gds.qubits.add(f"Q{{idx}}", type="{qubit_type.capitalize()}", pos_x=px, pos_y=py)',
                '',
            ]

        lines += [
            '# Add nearest-neighbor couplers, resonators, and control lines',
            '# (customize as needed)',
            '',
        ]

    lines += [
        f'# ── Substrate: {substrate} ──',
        f'# design.gds.options.substrate = "{substrate}"',
        '',
        'print(f"Design \\"{name}\\" created: {template} template")',
    ]

    # Fix: use the actual variable name 'name' in the code
    final_code = '\n'.join(lines)
    final_code = final_code.replace('{name}', name).replace('{template}', template)
    return final_code


def _build_template_params(config: dict, engine_id: str) -> dict:
    """Map the NewProjectDialog *config* to template-engine parameters."""
    params: dict = {
        "chip_width": config.get("chip_width_mm", 10.0) * 1000,  # mm → um
        "chip_height": config.get("chip_height_mm", 10.0) * 1000,
    }
    qt = config.get("qubit_type", "transmon").capitalize()
    params["qubit_type"] = qt

    if engine_id == "single_qubit_v1":
        params["num_pads"] = 6

    elif engine_id == "linear_chain_v1":
        params["n_qubits"] = config.get("num_qubits", 2)
        params["spacing"] = 1500

    elif engine_id == "transmon_grid_v1":
        nq = config.get("num_qubits", 4)
        import math
        cols = max(2, math.ceil(math.sqrt(nq)))
        rows = max(2, math.ceil(nq / cols))
        params.update({"cols": cols, "rows": rows, "spacing_x": 1500, "spacing_y": 1500})

    elif engine_id == "custom_v1":
        params["n_qubits"] = config.get("num_qubits", 4)
        params["lattice"] = config.get("lattice", "square")
        params["spacing"] = 1500

    return params
