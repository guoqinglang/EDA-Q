"""
GJ-QEDA: 20-Qubit Chip — Qiskit Metal NxN Tutorial Style
===========================================================
Adapts the Qiskit Metal "Design 100 qubits programmatically" tutorial
(https://qiskit-community.github.io/qiskit-metal/tut/2-From-components-to-chip/
2.22-Design-100-qubits-programmatically.html)
to a 4x5 = 20 qubit design on the GJ-QEDA platform.

Original Qiskit Metal design features:
  - TransmonPocket qubits on a staggered grid (odd cols offset by half spacing)
  - 4 connection pads per qubit (B0, B1, B2, B3)
  - RouteMeander bus resonators: "upward" (B0→B3) and "sideways" (B1→B2)
  - Varied meander lengths to avoid frequency collisions

GJ-QEDA adaptation:
  - Custom topology with staggered positions matching Qiskit Metal layout
  - Transmon qubits with auto-generated pins
  - CouplingLineStraight for nearest-neighbor connections
  - ReadoutCavity readout lines
  - Control off-chip routing with launch pads + transmission lines
"""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from api.design import Design
from addict import Dict
import copy
import func_modules

print("=" * 70)
print("  GJ-QEDA: 20-Qubit Chip (Qiskit Metal NxN Tutorial Style)")
print("=" * 70)

# ── Qiskit Metal tutorial parameters ──
N_x = 4       # columns
N_y = 5       # rows
SPACING = 3000  # um (same as Qiskit Metal: 3000um between qubits)

print(f"\n  Grid:    {N_x} x {N_y} = {N_x * N_y} qubits")
print(f"  Spacing: {SPACING} um")
print(f"  Layout:  Staggered (odd columns offset by {SPACING // 2} um)")

# ── 1. Create design ──
design = Design()
print("\n[1/8] Design object created")

# ── 2. Build topology on integer grid (required by coupling line generator) ──
# Topology uses standard (col, row) positions on integer grid.
# GDS coordinates will be mapped to Qiskit Metal's staggered layout later.
topo_positions = Dict()
for x in range(N_x):
    for y in range(N_y):
        q_name = f"q{x}_{y}"
        topo_positions[q_name] = (x, y)

design.generate_topology(options=Dict({
    "positions": topo_positions,
    "edges": []
}))
print(f"[2/8] Topology: {len(design.topology.positions)} positions (integer grid)")

# ── 3. Generate edges matching Qiskit Metal connectivity ──
# Qiskit Metal tutorial connections:
#   "Upward":  Q_x_y → Q_x_(y+1)          (vertical, same column)
#   "Sideways": Q_x_y → Q_(x+1)_(y+x%2)  (horizontal/diagonal to next column)
edges = []
n_vert = 0
n_horiz = 0
for x in range(N_x):
    for y in range(N_y):
        q_name = f"q{x}_{y}"
        if y < (N_y - 1):
            neighbor = f"q{x}_{y + 1}"
            edges.append([q_name, neighbor])
            n_vert += 1
        if x < (N_x - 1):
            neighbor = f"q{x + 1}_{y}"
            edges.append([q_name, neighbor])
            n_horiz += 1

design.topology.add_edges(edges)
print(f"[3/8] Edges: {len(design.topology.edges)} connections")
print(f"       Vertical:   {n_vert}")
print(f"       Horizontal: {n_horiz}")

# ── 4. Generate qubits with Qiskit Metal staggered GDS positions ──
# Qiskit Metal layout: pos_x = x*3000, pos_y = y*3000 + (x%2)*1500
# We create custom topo_positions for the qubits generator,
# then override GDS positions to match the staggered pattern.
staggered_topo = Dict()
for x in range(N_x):
    for y in range(N_y):
        q_name = f"q{x}_{y}"
        staggered_topo[q_name] = (x, y)

design.generate_qubits_from_topo1(
    qubits_type="Transmon",
    chip_name="chip0",
    dist=SPACING
)

# Override GDS positions with Qiskit Metal staggered pattern
gds_opts = design.gds.options
for x in range(N_x):
    for y in range(N_y):
        q_name = f"q{x}_{y}"
        staggered_x = x * SPACING
        staggered_y = y * SPACING + (x % 2) * (SPACING // 2)
        if q_name in gds_opts.qubits:
            gds_opts.qubits[q_name].gds_pos = (staggered_x, staggered_y)
design.gds.inject_options(gds_opts)

# Recalculate pin positions based on new GDS coords
design.gds.qubits.calc_general_ops()

q_ops = design.gds.options.qubits
print(f"[4/8] Qubits: {len(q_ops)} Transmon qubits (Qiskit Metal staggered layout)")
for x in range(min(N_x, 2)):
    for y in range(min(N_y, 3)):
        qn = f"q{x}_{y}"
        if qn in q_ops:
            gp = q_ops[qn].get('gds_pos', (0, 0))
            print(f"       {qn}: ({gp[0]}, {gp[1]})")
print(f"       ... and {len(q_ops) - 6} more")

# ── 5. Generate chip from qubit layout ──
design.generate_chip_from_qubits(chip_name="chip0", dist=4000)
chip = design.gds.options.chips.chip0
sp, ep = chip.start_pos, chip.end_pos
cw, ch = ep[0] - sp[0], ep[1] - sp[1]
print(f"[5/8] Chip: {cw / 1000:.1f}mm x {ch / 1000:.1f}mm")
print(f"       Qiskit Metal equivalent: size_x={((N_x + 1) * 3)}mm, size_y={((N_y + 1) * 3)}mm")

# ── 6. Generate coupling lines ──
design.generate_coupling_lines_from_topo_and_qubits1(
    cpls_type="CouplingLineStraight",
    chip_name="chip0"
)
cpl_ops = design.gds.options.get("coupling_lines", {})
print(f"[6/8] Coupling lines: {len(cpl_ops)} bus resonators")

# ── 7. Generate readout lines ──
design.generate_readout_lines_from_qubits(
    rdls_type="ReadoutCavity",
    chip_name="chip0"
)
rdl_ops = design.gds.options.get("readout_lines", {})
print(f"[7/8] Readout lines: {len(rdl_ops)} readout cavities")

# ── 8. Routing (control off-chip) ──
try:
    design.routing()
    tmls = design.gds.options.get("transmission_lines", {})
    pins = design.gds.options.get("pins", {})
    print(f"[8/8] Routing: {len(pins)} launch pads, {len(tmls)} transmission lines")
except Exception as e:
    print(f"[8/8] Routing: {e}")

# ── Output ──
output_dir = os.path.join(os.path.dirname(__file__), "output")
os.makedirs(output_dir, exist_ok=True)

gds_path = os.path.join(output_dir, "20qubit_qiskit_metal_style.gds")
svg_path = os.path.join(output_dir, "20qubit_qiskit_metal_style.svg")
topo_path = os.path.join(output_dir, "20qubit_qiskit_metal_topology.png")

print("\nRendering GDS layout...")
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
    import matplotlib.pyplot as plt
    import networkx as nx

    positions = copy.deepcopy(design.topology.positions)
    topo_edges = copy.deepcopy(design.topology.edges)
    nodes = list(positions.keys())

    G = nx.Graph()
    for node in nodes:
        G.add_node(node)
    for edge in topo_edges:
        G.add_edge(edge[0], edge[1])

    # Use staggered GDS positions for visualization
    pos_map = {}
    for x in range(N_x):
        for y in range(N_y):
            qn = f"q{x}_{y}"
            pos_map[qn] = (x * 3, y * 3 + (x % 2) * 1.5)

    fig, ax = plt.subplots(figsize=(10, 14))
    nx.draw_networkx_nodes(G, pos_map, node_size=700, node_color="#ccebc5", ax=ax)
    nx.draw_networkx_edges(G, pos_map, width=3, edge_color="#80b1d3", ax=ax)
    nx.draw_networkx_labels(G, pos_map, font_size=7, font_color='black', ax=ax)
    ax.set_title(f"20-Qubit Staggered Grid (Qiskit Metal Style)\n{N_x}x{N_y}, {len(topo_edges)} connections", fontsize=14)
    ax.set_aspect('equal')
    ax.axis('off')
    fig.tight_layout()
    fig.savefig(topo_path, dpi=150, bbox_inches='tight')
    plt.close(fig)
    print(f"  Topology saved: {topo_path}")
except Exception as e:
    print(f"  Topology error: {e}")

# ── Summary ──
print("\n" + "=" * 70)
print("  20-Qubit Chip Design Complete (Qiskit Metal NxN Style)")
print("=" * 70)
print(f"""
  Design based on Qiskit Metal tutorial:
    "Design 100 qubits programmatically" (adapted to 4x5 grid)

  Qiskit Metal equivalents:
    TransmonPocket  →  Transmon (GJ-QEDA)
    RouteMeander    →  CouplingLineStraight (GJ-QEDA)
    LaunchPad       →  LaunchPad (GJ-QEDA)
    ReadoutCavity   →  ReadoutCavity (GJ-QEDA)

  Parameters:
    Grid:              {N_x} x {N_y} = {N_x * N_y} qubits
    Spacing:           {SPACING} um
    Layout:            Staggered (odd cols offset +{SPACING // 2} um)
    Coupling edges:    {len(edges)} (vertical + diagonal)
    Readout cavities:  {len(rdl_ops)}
    Chip size:         {cw / 1000:.1f}mm x {ch / 1000:.1f}mm

  Output files:
    GDS: {gds_path}
    SVG: {svg_path}
    Topology: {topo_path}
""")
