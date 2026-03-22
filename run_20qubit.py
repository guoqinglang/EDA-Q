"""
GJ-QEDA: 20-Qubit Transmon Chip Layout (4x5 Grid)
====================================================
Generates a 20-qubit superconducting quantum chip with:
  - 4x5 grid topology with nearest-neighbor edges
  - Transmon qubits with 2mm spacing
  - Auto-sized chip from qubit layout
  - Coupling lines on every edge
  - Readout lines for every qubit
  - Control off-chip routing (pins + transmission lines)
  - GDS + SVG output
"""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from api.design import Design
from addict import Dict

print("=" * 60)
print("  GJ-QEDA: 20-Qubit Quantum Chip Design")
print("=" * 60)

# 1. Create design
design = Design()
print("[1/8] Design object created")

# 2. Generate 4x5 grid topology
design.generate_topology(topo_col=4, topo_row=5)
n_pos = len(design.topology.positions)
print(f"[2/8] Topology: {n_pos} qubit positions (4 cols x 5 rows)")

# 3. Generate nearest-neighbor edges
design.topology.generate_full_edges()
n_edges = len(design.topology.edges)
print(f"[3/8] Edges: {n_edges} nearest-neighbor connections")

# 4. Generate qubits from topology
design.generate_qubits_from_topo1(
    qubits_type="Transmon",
    chip_name="chip0",
    dist=2000
)
q_ops = design.gds.options.get("qubits", {})
print(f"[4/8] Qubits: {len(q_ops)} Transmon qubits")
for qname in sorted(q_ops.keys(), key=lambda x: int(x[1:]))[:6]:
    gds_pos = q_ops[qname].get('gds_pos', (0, 0))
    print(f"       {qname}: ({gds_pos[0]}, {gds_pos[1]})")
if len(q_ops) > 6:
    print(f"       ... and {len(q_ops)-6} more")

# 5. Generate chip from qubit layout (auto-sizes with margin)
design.generate_chip_from_qubits(chip_name="chip0", dist=4000)
chip = design.gds.options.chips.chip0
sp, ep = chip.start_pos, chip.end_pos
w, h = ep[0] - sp[0], ep[1] - sp[1]
print(f"[5/8] Chip: {w/1000:.1f}mm x {h/1000:.1f}mm")

# 6. Generate coupling lines from topology + qubits
design.generate_coupling_lines_from_topo_and_qubits1(
    cpls_type="CouplingLineStraight",
    chip_name="chip0"
)
cpl_ops = design.gds.options.get("coupling_lines", {})
print(f"[6/8] Coupling lines: {len(cpl_ops)} couplers")

# 7. Generate readout lines from qubits
design.generate_readout_lines_from_qubits(
    rdls_type="ReadoutCavity",
    chip_name="chip0"
)
rdl_ops = design.gds.options.get("readout_lines", {})
print(f"[7/8] Readout lines: {len(rdl_ops)} readout resonators")

# 8. Routing (control lines off-chip: pins + transmission lines)
try:
    design.routing()
    tmls = design.gds.options.get("transmission_lines", {})
    pins = design.gds.options.get("pins", {})
    print(f"[8/8] Routing: {len(pins)} launch pads, {len(tmls)} transmission lines")
except Exception as e:
    print(f"[8/8] Routing: {e}")

# Output files
output_dir = os.path.join(os.path.dirname(__file__), "output")
os.makedirs(output_dir, exist_ok=True)

gds_path = os.path.join(output_dir, "20qubit_transmon.gds")
svg_path = os.path.join(output_dir, "20qubit_transmon.svg")
topo_path = os.path.join(output_dir, "20qubit_topology.png")

print("\nRendering layout...")
design.draw_gds()

design.gds.lib.write_gds(outfile=gds_path)
print(f"  GDS saved: {gds_path}")

try:
    design.gds.save_svg(width=1200, path=svg_path)
    print(f"  SVG saved: {svg_path}")
except Exception as e:
    print(f"  SVG error: {e}")

try:
    import matplotlib
    matplotlib.use('Agg')
    design.topology.save_image(path=topo_path)
    print(f"  Topology saved: {topo_path}")
except Exception as e:
    print(f"  Topology error: {e}")

print("\n" + "=" * 60)
print("  20-Qubit Transmon Chip - Design Complete!")
print("=" * 60)
print(f"  Qubits:             {len(q_ops)}")
print(f"  Coupling lines:     {len(cpl_ops)}")
print(f"  Readout lines:      {len(rdl_ops)}")
print(f"  Topology edges:     {n_edges}")
print(f"  Chip size:          {w/1000:.1f}mm x {h/1000:.1f}mm")
print(f"  Qubit spacing:      2000 um")
print(f"  Grid:               4 x 5")
