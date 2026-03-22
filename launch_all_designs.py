# -*- coding: utf-8 -*-
"""
GJ-QEDA - Multi-Design Launcher
================================
Loads 1bit, 2bit, and 20bit quantum chip designs into GJ-QEDA GUI
with a design selector panel.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"

import logging
logging.basicConfig(level=logging.ERROR)

from PyQt5.QtWidgets import (
    QApplication, QDockWidget, QListWidget, QListWidgetItem,
    QVBoxLayout, QWidget, QLabel, QGroupBox, QHBoxLayout
)
from PyQt5.QtGui import QFont, QPixmap, QIcon
from PyQt5.QtCore import QTimer, Qt, QSize

from GUI.testcode.old_main import MyMainWindow


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PIC_DIR = os.path.join(BASE_DIR, 'picture')
OUTPUT_DIR = os.path.join(BASE_DIR, 'output')

# Design configurations
DESIGNS = [
    {
        'id': '1bit',
        'name': '1-Bit Quantum Chip',
        'description': '10 qubits, 48 pads, sapphire substrate\nChip size: 10mm × 10mm',
        'topo_png': os.path.join(PIC_DIR, '1bit_topo.png'),
        'gds_png': os.path.join(PIC_DIR, '1bit_gds.png'),
        'gds_file': os.path.join(OUTPUT_DIR, '1bit_V2_01.gds'),
        'icon_color': '#3498db',
    },
    {
        'id': '2bit',
        'name': '2-Bit Coupler Chip',
        'description': '4 qubits, 2 tunable couplers, 16 pads\nChip size: 10mm × 10mm',
        'topo_png': os.path.join(PIC_DIR, '2bit_topo.png'),
        'gds_png': os.path.join(PIC_DIR, '2bit_gds.png'),
        'gds_file': os.path.join(OUTPUT_DIR, '2bits_coupler_V2_00.gds'),
        'icon_color': '#e74c3c',
    },
    {
        'id': '20bit',
        'name': '20-Bit Quantum Chip',
        'description': '20 qubits, 19 couplers, 20 meanders\nChip size: 10mm × 10mm',
        'topo_png': os.path.join(PIC_DIR, '20bit_topo.png'),
        'gds_png': os.path.join(PIC_DIR, '20bit_gds.png'),
        'gds_file': os.path.join(OUTPUT_DIR, 'CT20QV2_01.gds'),
        'icon_color': '#2ecc71',
    },
]


def load_gds_into_editor(window, gds_file_path):
    """Load GDS file into the 3D GDS Editor tab using gdspy + OCC."""
    try:
        import gdspy
        from OCC.Core import gp, BRepBuilderAPI, Quantity

        gds_lib = gdspy.GdsLibrary()
        gds_lib.read_gds(gds_file_path)

        editor = window.display_area.gds_editor
        editor.reset()

        total_shapes = 0
        for cell_name, cell in gds_lib.cells.items():
            for polyset in cell.polygons:
                for idx, polygon_pts in enumerate(polyset.polygons):
                    if len(polygon_pts) < 3:
                        continue
                    try:
                        builder = BRepBuilderAPI.BRepBuilderAPI_MakePolygon()
                        prev_pt = None
                        added = 0
                        for p in polygon_pts:
                            pt = gp.gp_Pnt(float(p[0]), float(p[1]), 0.0)
                            if prev_pt is not None and pt.Distance(prev_pt) < 1e-6:
                                continue
                            builder.Add(pt)
                            prev_pt = pt
                            added += 1

                        if added < 3:
                            continue

                        builder.Close()
                        if not builder.IsDone():
                            continue

                        wire = builder.Wire()
                        face_builder = BRepBuilderAPI.BRepBuilderAPI_MakeFace(wire)
                        if not face_builder.IsDone():
                            continue

                        face = face_builder.Face()
                        layer = polyset.layers[idx] if idx < len(polyset.layers) else 0
                        datatype = polyset.datatypes[idx] if idx < len(polyset.datatypes) else 0
                        color_idx = (layer + datatype) % 20

                        editor._display.DisplayShape(
                            face,
                            color=Quantity.Quantity_NameOfColor(color_idx),
                            transparency=0.8
                        )
                        total_shapes += 1
                    except Exception:
                        pass

        editor._display.FitAll()
        editor._display.View_Top()
        print(f"[GDS Editor] Loaded {total_shapes} shapes", file=sys.stderr, flush=True)
    except Exception as e:
        print(f"[GDS Editor] Error: {e}", file=sys.stderr, flush=True)


def load_design(window, design_cfg):
    """Load a specific design into the GUI."""
    da = window.display_area
    if da is None:
        return

    # Load topology image (tab 0)
    topo_path = design_cfg['topo_png']
    if os.path.exists(topo_path):
        da.show_topo_image(topo_path)
        print(f"Topology loaded: {design_cfg['id']}", file=sys.stderr, flush=True)

    # Load GDS layout image (tab 1)
    gds_png = design_cfg['gds_png']
    if os.path.exists(gds_png):
        da.show_gds_image(gds_png)
        print(f"GDS image loaded: {design_cfg['id']}", file=sys.stderr, flush=True)

    # Load GDS into 3D Editor (tab 2)
    gds_file = design_cfg['gds_file']
    if os.path.exists(gds_file):
        load_gds_into_editor(window, gds_file)

    window.statusBar().showMessage(
        f"Design loaded: {design_cfg['name']}", 10000)


class DesignSelectorPanel(QDockWidget):
    """Dockable panel to select between designs."""

    def __init__(self, window, parent=None):
        super().__init__("Design Library", parent)
        self.window = window
        self.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        # Proportional width based on screen
        screen = QApplication.primaryScreen()
        sw = screen.availableGeometry().width() if screen else 1920
        self.setMinimumWidth(max(200, int(sw * 0.12)))
        self.setMaximumWidth(max(350, int(sw * 0.22)))

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(8, 8, 8, 8)

        # Title
        title_label = QLabel("Quantum Chip Designs")
        title_label.setFont(QFont("Microsoft YaHei", 11, QFont.Bold))
        title_label.setStyleSheet("color: #2c3e50; margin-bottom: 4px;")
        layout.addWidget(title_label)

        # Design list
        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet("""
            QListWidget {
                border: 1px solid #ddd;
                border-radius: 6px;
                background: #fafafa;
                padding: 4px;
            }
            QListWidget::item {
                border: 1px solid #e0e0e0;
                border-radius: 8px;
                margin: 4px 2px;
                padding: 12px;
                background: white;
            }
            QListWidget::item:selected {
                background: #e3f2fd;
                border: 2px solid #2196F3;
            }
            QListWidget::item:hover {
                background: #f5f5f5;
            }
        """)
        self.list_widget.setIconSize(QSize(48, 48))

        for design in DESIGNS:
            item = QListWidgetItem()
            item.setText(f"{design['name']}\n{design['description']}")
            item.setData(Qt.UserRole, design)
            item.setSizeHint(QSize(230, 90))
            self.list_widget.addItem(item)

        self.list_widget.itemDoubleClicked.connect(self._on_design_selected)
        layout.addWidget(self.list_widget)

        # Info label
        info_label = QLabel("Double-click a design to load it")
        info_label.setStyleSheet("color: #7f8c8d; font-size: 11px; margin-top: 4px;")
        info_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(info_label)

        # Current design info
        self.status_group = QGroupBox("Current Design")
        self.status_group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                border: 1px solid #ddd;
                border-radius: 6px;
                margin-top: 8px;
                padding-top: 16px;
            }
        """)
        status_layout = QVBoxLayout()
        self.current_label = QLabel("No design loaded")
        self.current_label.setWordWrap(True)
        self.current_label.setStyleSheet("color: #555; font-size: 12px;")
        status_layout.addWidget(self.current_label)
        self.status_group.setLayout(status_layout)
        layout.addWidget(self.status_group)

        layout.addStretch()
        self.setWidget(container)

    def _on_design_selected(self, item):
        design_cfg = item.data(Qt.UserRole)
        if design_cfg:
            self.current_label.setText(
                f"Loading: {design_cfg['name']}..."
            )
            self.current_label.repaint()

            # Use timer to let UI update before loading
            QTimer.singleShot(100, lambda: self._do_load(design_cfg))

    def _do_load(self, design_cfg):
        load_design(self.window, design_cfg)
        self.current_label.setText(
            f"✓ {design_cfg['name']}\n{design_cfg['description']}"
        )


def main():
    # Enable high-DPI scaling
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setFont(QFont("Microsoft YaHei", 9))
    app.setApplicationName("GJ-QEDA")

    window = MyMainWindow()
    window.setWindowTitle("GJ-QEDA - Quantum Chip EDA Platform")

    # Add design selector panel
    selector = DesignSelectorPanel(window)
    window.addDockWidget(Qt.LeftDockWidgetArea, selector)

    window.showMaximized()

    # Re-fit images when switching tabs
    def _on_tab_changed(idx):
        da = window.display_area
        if idx == 0 and da._topo_pixmap_orig:
            QTimer.singleShot(50, lambda: da.show_topo_image(da.topo_image_path))
        elif idx == 1 and da._gds_pixmap_orig:
            QTimer.singleShot(50, lambda: da.show_gds_image(da.gds_image_path))
    window.display_area.currentChanged.connect(_on_tab_changed)

    # Auto-load the first design (1bit)
    QTimer.singleShot(1500, lambda: load_first_design(window, selector))

    sys.exit(app.exec_())


def load_first_design(window, selector):
    """Auto-load the 1-bit design on startup."""
    if DESIGNS:
        load_design(window, DESIGNS[0])
        selector.current_label.setText(
            f"✓ {DESIGNS[0]['name']}\n{DESIGNS[0]['description']}"
        )
        selector.list_widget.setCurrentRow(0)


if __name__ == '__main__':
    main()
