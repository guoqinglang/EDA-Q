# -*- coding: utf-8 -*-
"""
GJ-QEDA - Launch with Qiskit Metal 1-Bit Design
==================================================
Loads the pre-rendered 1bit_V2_01 design images into GJ-QEDA GUI.
Run prepare_1bit_images.py first if images are missing.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"

import logging
logging.basicConfig(level=logging.INFO)

from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QFont
from PyQt5.QtCore import QTimer

from GUI.testcode.old_main import MyMainWindow


def load_gds_into_editor(window, gds_file_path):
    """Load GDS file into the 3D GDS Editor tab using gdspy + OCC.

    Directly converts gdspy polygons to OCC faces, bypassing the
    ring-splitting logic that can fail on complex/degenerate polygons.
    """
    import sys
    import numpy as np
    try:
        import gdspy
        from OCC.Core import gp, BRepBuilderAPI, Quantity

        gds_lib = gdspy.GdsLibrary()
        gds_lib.read_gds(gds_file_path)

        editor = window.display_area.gds_editor
        editor.reset()

        total_shapes = 0
        errors = 0

        for cell_name, cell in gds_lib.cells.items():
            for polyset in cell.polygons:
                for idx, polygon_pts in enumerate(polyset.polygons):
                    if len(polygon_pts) < 3:
                        continue
                    try:
                        # Build a closed polygon wire directly
                        builder = BRepBuilderAPI.BRepBuilderAPI_MakePolygon()
                        prev_pt = None
                        added = 0
                        for p in polygon_pts:
                            pt = gp.gp_Pnt(float(p[0]), float(p[1]), 0.0)
                            # Skip duplicate/very close points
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
                        errors += 1

        editor._display.FitAll()
        editor._display.View_Top()
        print(f"[GDS Editor] Loaded {total_shapes} shapes ({errors} skipped) from {gds_file_path}",
              file=sys.stderr, flush=True)
    except Exception as e:
        print(f"[GDS Editor] Error: {e}", file=sys.stderr, flush=True)
        import traceback
        traceback.print_exc(file=sys.stderr)


def load_design_into_gui(window):
    """Load pre-rendered topology and GDS images into the display area."""
    import sys

    base = os.path.dirname(os.path.abspath(__file__))
    topo_path = os.path.join(base, 'picture', 'topology.png')
    gds_path = os.path.join(base, 'picture', 'gds.png')
    gds_file = os.path.join(base, 'output', '1bit_V2_01.gds')

    if not os.path.exists(topo_path) or not os.path.exists(gds_path):
        print("Images missing. Run prepare_1bit_images.py first.", file=sys.stderr, flush=True)
        window.statusBar().showMessage("Error: Run prepare_1bit_images.py first", 10000)
        return

    try:
        da = window.display_area
        if da is not None:
            # Load topology (tab 0)
            da.show_topo_image(topo_path)
            print(f"Topology loaded: {topo_path}", file=sys.stderr, flush=True)

            # Load GDS layout image (tab 1)
            da.show_gds_image(gds_path)
            print(f"GDS image loaded: {gds_path}", file=sys.stderr, flush=True)

            # Load GDS into 3D Editor (tab 2)
            if os.path.exists(gds_file):
                load_gds_into_editor(window, gds_file)
            else:
                print(f"[WARN] GDS file not found: {gds_file}", file=sys.stderr, flush=True)

            window.statusBar().showMessage(
                "Qiskit Metal 1-Bit Design loaded (10 qubits, 48 pads, 12.5mm chip)", 10000)
            print("Design loaded successfully!", file=sys.stderr, flush=True)
        else:
            print("[DEBUG] display_area is None!", file=sys.stderr, flush=True)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr, flush=True)
        import traceback
        traceback.print_exc(file=sys.stderr)


def main():
    app = QApplication(sys.argv)
    app.setFont(QFont("Microsoft YaHei", 9))
    app.setApplicationName("GJ-QEDA")

    window = MyMainWindow()
    window.setWindowTitle("GJ-QEDA - Quantum Chip EDA Platform")
    window.showMaximized()

    # Load design after GUI is ready
    QTimer.singleShot(1500, lambda: load_design_into_gui(window))

    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
