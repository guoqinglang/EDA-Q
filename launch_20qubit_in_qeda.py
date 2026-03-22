"""
Launch GJ-QEDA with the 20-qubit Qiskit Metal style design pre-loaded.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QFont
from PyQt5.QtCore import QTimer

from api.design import Design
from addict import Dict
import copy
import func_modules


def build_20qubit_design():
    """Build the 20-qubit Qiskit Metal style design."""
    N_x, N_y, SPACING = 4, 5, 3000

    design = Design()

    # Topology: 4x5 grid
    topo_positions = Dict()
    for x in range(N_x):
        for y in range(N_y):
            topo_positions[f"q{x}_{y}"] = (x, y)

    design.generate_topology(options=Dict({"positions": topo_positions, "edges": []}))

    # Nearest-neighbor edges
    edges = []
    for x in range(N_x):
        for y in range(N_y):
            qn = f"q{x}_{y}"
            if y < N_y - 1:
                edges.append([qn, f"q{x}_{y+1}"])
            if x < N_x - 1:
                edges.append([qn, f"q{x+1}_{y}"])
    design.topology.add_edges(edges)

    # Qubits
    design.generate_qubits_from_topo1(
        qubits_type="Transmon", chip_name="chip0", dist=SPACING
    )

    # Override GDS positions to Qiskit Metal staggered layout
    gds_opts = design.gds.options
    for x in range(N_x):
        for y in range(N_y):
            qn = f"q{x}_{y}"
            if qn in gds_opts.qubits:
                gds_opts.qubits[qn].gds_pos = (
                    x * SPACING,
                    y * SPACING + (x % 2) * (SPACING // 2),
                )
    design.gds.inject_options(gds_opts)
    design.gds.qubits.calc_general_ops()

    # Chip
    design.generate_chip_from_qubits(chip_name="chip0", dist=4000)

    # Coupling lines
    design.generate_coupling_lines_from_topo_and_qubits1(
        cpls_type="CouplingLineStraight", chip_name="chip0"
    )

    # Readout lines
    design.generate_readout_lines_from_qubits(
        rdls_type="ReadoutCavity", chip_name="chip0"
    )

    # Routing
    try:
        design.routing()
    except Exception:
        pass

    return design


def main():
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))

    # Import main window
    from GUI.testcode.old_main import MyMainWindow
    from GUI.gui_modules.Global.global_state import global_state

    window = MyMainWindow()

    # After the window initializes, load the 20-qubit design
    def load_design():
        print("Building 20-qubit Qiskit Metal style design...")
        design = build_20qubit_design()
        print("Design built. Loading into GJ-QEDA...")

        design_name = "20-Qubit Qiskit Metal"
        if not global_state.design_exists(design_name):
            global_state.create_design(design_name, path=None)
        global_state.update_design(design_name, design)
        global_state.update_current_design_name(design_name)

        window.current_name = design_name
        window.design_instance = design

        # Update synchronizer and AI panel
        if hasattr(window, 'synchronizer'):
            window.synchronizer.set_design(design)
        if hasattr(window, 'ai_panel'):
            window.ai_panel.set_design(design)

        # Update display
        window._update_display_area(design)
        window.statusBar().showMessage(
            "20-Qubit Qiskit Metal design loaded successfully!", 8000
        )
        print("20-qubit design loaded in GJ-QEDA!")

    # Use QTimer to load after window is shown
    QTimer.singleShot(500, load_design)

    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
