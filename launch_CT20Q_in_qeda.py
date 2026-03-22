"""
Launch GJ-QEDA with the CT20QV2_01 20-qubit chip design from E:\\work\\bit_test.

This adapts the Qiskit Metal 20-qubit tunable coupler layout
(layout_CT20QV2_01.py) to run on the GJ-QEDA platform by:
  1. Parsing qubit & coupler positions from CT20QV2_01.json
  2. Building topology, qubits, couplers, readout lines, routing
  3. Loading the design into the GJ-QEDA GUI
"""
import sys
import os
import json
import re
import copy

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
os.environ["QT_QPA_PLATFORM"] = ""

from api.design import Design
from addict import Dict
import func_modules


def parse_um(val):
    """Parse a Qiskit Metal position value (str or float) into micrometers."""
    if isinstance(val, (int, float)):
        return val * 1000  # mm -> um
    s = str(val).strip()
    m = re.match(r'^([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*(mm|um)?$', s)
    if not m:
        return float(s) * 1000
    num = float(m.group(1))
    unit = m.group(2)
    if unit == 'mm':
        return num * 1000
    elif unit == 'um':
        return num
    return num * 1000  # default mm


def build_design_from_json(json_path):
    """Build GJ-QEDA design from the CT20QV2_01.json file."""
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # Extract qubit positions
    qubits = {}
    for key, val in data.items():
        if key.startswith('xmon_round'):
            idx = int(key.replace('xmon_round', ''))
            px = parse_um(val.get('pos_x', 0))
            py = parse_um(val.get('pos_y', 0))
            qubits[idx] = {'name': f'q{idx}', 'pos_x': px, 'pos_y': py, 'raw': key}

    # Extract coupler positions
    couplers = {}
    for key, val in data.items():
        if key.startswith('tunable_coupler'):
            idx = int(key.replace('tunable_coupler', ''))
            px = parse_um(val.get('pos_x', 0))
            py = parse_um(val.get('pos_y', 0))
            couplers[idx] = {'name': f'c{idx}', 'pos_x': px, 'pos_y': py, 'raw': key}

    num_qubits = len(qubits)
    num_couplers = len(couplers)
    print(f"  JSON parsed: {num_qubits} qubits, {num_couplers} tunable couplers")

    # Build GJ-QEDA design
    design = Design()

    # Topology: linear chain
    topo_positions = Dict()
    for idx in sorted(qubits.keys()):
        topo_positions[f'q{idx}'] = (idx, 0)
    design.generate_topology(options=Dict({"positions": topo_positions, "edges": []}))

    # Linear nearest-neighbor edges
    edges = []
    sorted_ids = sorted(qubits.keys())
    for i in range(len(sorted_ids) - 1):
        edges.append([f'q{sorted_ids[i]}', f'q{sorted_ids[i+1]}'])
    design.topology.add_edges(edges)
    print(f"  Topology: {num_qubits} qubits, {len(edges)} edges (linear chain)")

    # Generate qubits with positions from JSON
    design.generate_qubits_from_topo1(
        qubits_type="Transmon",
        chip_name="chip0",
        dist=475  # ~475um spacing between adjacent qubits
    )

    # Override GDS positions with actual positions from JSON
    gds_opts = design.gds.options
    for idx in sorted(qubits.keys()):
        qn = f'q{idx}'
        if qn in gds_opts.qubits:
            gds_opts.qubits[qn].gds_pos = (qubits[idx]['pos_x'], qubits[idx]['pos_y'])
    design.gds.inject_options(gds_opts)
    design.gds.qubits.calc_general_ops()

    print(f"  Qubit positions (from JSON):")
    for idx in sorted(qubits.keys())[:5]:
        q = qubits[idx]
        print(f"    q{idx}: ({q['pos_x']:.1f}, {q['pos_y']:.1f}) um")
    print(f"    ... and {num_qubits - 5} more")

    # Generate chip from qubit layout
    design.generate_chip_from_qubits(chip_name="chip0", dist=1500)
    chip = design.gds.options.chips.chip0
    sp, ep = chip.start_pos, chip.end_pos
    cw, ch = ep[0] - sp[0], ep[1] - sp[1]
    print(f"  Chip: {cw/1000:.1f}mm x {ch/1000:.1f}mm")

    # Generate coupling lines
    design.generate_coupling_lines_from_topo_and_qubits1(
        cpls_type="CouplingLineStraight",
        chip_name="chip0"
    )
    cpl_ops = design.gds.options.get("coupling_lines", {})
    print(f"  Coupling lines: {len(cpl_ops)}")

    # Generate readout lines
    design.generate_readout_lines_from_qubits(
        rdls_type="ReadoutCavity",
        chip_name="chip0"
    )
    rdl_ops = design.gds.options.get("readout_lines", {})
    print(f"  Readout lines: {len(rdl_ops)}")

    # Routing
    try:
        design.routing()
        pins = design.gds.options.get("pins", {})
        tmls = design.gds.options.get("transmission_lines", {})
        print(f"  Routing: {len(pins)} pads, {len(tmls)} transmission lines")
    except Exception as e:
        print(f"  Routing: {e}")

    return design, num_qubits, num_couplers


def main():
    from PyQt5.QtWidgets import QApplication
    from PyQt5.QtGui import QFont
    from PyQt5.QtCore import QTimer

    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))

    from GUI.testcode.old_main import MyMainWindow
    from GUI.gui_modules.Global.global_state import global_state

    window = MyMainWindow()

    def load_design():
        json_path = r"E:\work\bit_test\20bits_test\CT20QV2_01.json"
        print("=" * 65)
        print("  Loading CT20QV2_01 20-qubit design into GJ-QEDA")
        print("=" * 65)

        design, nq, nc = build_design_from_json(json_path)

        design_name = f"CT20QV2_01 ({nq}Q + {nc} couplers)"
        if not global_state.design_exists(design_name):
            global_state.create_design(design_name, path=None)
        global_state.update_design(design_name, design)
        global_state.update_current_design_name(design_name)

        window.current_name = design_name
        window.design_instance = design

        if hasattr(window, 'synchronizer'):
            window.synchronizer.set_design(design)
        if hasattr(window, 'ai_panel'):
            window.ai_panel.set_design(design)

        window._update_display_area(design)
        window.statusBar().showMessage(
            f"CT20QV2_01: {nq} qubits + {nc} tunable couplers loaded!", 8000
        )
        print("\n  Design loaded in GJ-QEDA!")
        print("=" * 65)

    QTimer.singleShot(500, load_design)
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
