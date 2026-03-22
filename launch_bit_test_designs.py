"""
Launch GJ-QEDA with all three chip designs from E:\\work\\bit_test:
  1. 1-bit test chip  (10 individual test qubits, 2-row layout)
  2. 2-bit coupler    (4 qubits + 2 tunable couplers)
  3. 20-bit chain     (20 qubits + 19 tunable couplers, linear)

Displays each design in all 4 tabs:
  - Topology (PNG image)
  - GDS (SVG image)
  - GDS Editor (OCC 3D view)
  - 2D Editor (interactive polygon canvas)
"""
import sys
import os
import json
import re
import copy
import logging

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
os.environ["QT_QPA_PLATFORM"] = ""

from api.design import Design
from addict import Dict
import func_modules

PICTURE_DIR = os.path.join(os.path.dirname(__file__), "picture")
GDS_DIR = os.path.join(os.path.dirname(__file__), "output")
os.makedirs(PICTURE_DIR, exist_ok=True)
os.makedirs(GDS_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def parse_um(val):
    if isinstance(val, (int, float)):
        return val * 1000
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
    return num * 1000


def extract_components(json_path, qubit_prefixes, coupler_prefixes=None):
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    qubits, couplers = {}, {}
    for key, val in data.items():
        for prefix in qubit_prefixes:
            if key.startswith(prefix):
                suffix = key[len(prefix):]
                try:
                    idx = int(suffix)
                except ValueError:
                    continue
                qubits[idx] = {
                    'name': f'q{idx}',
                    'pos_x': parse_um(val.get('pos_x', 0)),
                    'pos_y': parse_um(val.get('pos_y', 0)),
                }
        if coupler_prefixes:
            for prefix in coupler_prefixes:
                if key.startswith(prefix):
                    suffix = key[len(prefix):]
                    try:
                        idx = int(suffix)
                    except ValueError:
                        continue
                    couplers[idx] = {
                        'name': f'c{idx}',
                        'pos_x': parse_um(val.get('pos_x', 0)),
                        'pos_y': parse_um(val.get('pos_y', 0)),
                    }
    return qubits, couplers


def render_gds_to_png(cell, path, dpi=150):
    """Render a gdspy cell to a PNG image using matplotlib."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MplPolygon
    from matplotlib.collections import PatchCollection
    import numpy as np

    polygons_by_spec = cell.get_polygons(by_spec=True)
    if not polygons_by_spec:
        return False

    fig, ax = plt.subplots(figsize=(16, 10))
    ax.set_facecolor('#0a0a2e')
    fig.patch.set_facecolor('#0a0a2e')

    cmap = plt.cm.Set2
    specs = list(polygons_by_spec.keys())
    for i, (spec, poly_list) in enumerate(polygons_by_spec.items()):
        color = cmap(i / max(len(specs), 1))
        patches = []
        for pts in poly_list:
            if len(pts) >= 3:
                patches.append(MplPolygon(pts, closed=True))
        if patches:
            pc = PatchCollection(patches, facecolor=color, edgecolor='white',
                                 linewidth=0.3, alpha=0.85)
            ax.add_collection(pc)

    ax.autoscale_view()
    ax.set_aspect('equal')
    ax.tick_params(colors='white', labelsize=6)
    for spine in ax.spines.values():
        spine.set_color('#333')
    ax.set_xlabel('X (µm)', color='white', fontsize=8)
    ax.set_ylabel('Y (µm)', color='white', fontsize=8)

    plt.tight_layout()
    plt.savefig(path, dpi=dpi, bbox_inches='tight', facecolor=fig.get_facecolor())
    plt.close(fig)
    return True


def save_topology_image(qubits, edges_def, path):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import networkx as nx

        G = nx.Graph()
        sorted_ids = sorted(qubits.keys())
        pos_map = {}
        for idx in sorted_ids:
            qn = f'q{idx}'
            G.add_node(qn)
            pos_map[qn] = (qubits[idx]['pos_x'], qubits[idx]['pos_y'])
        if edges_def:
            for e in edges_def:
                G.add_edge(e[0], e[1])

        fig, ax = plt.subplots(1, 1, figsize=(max(8, len(sorted_ids) * 0.6), 6))
        nx.draw(G, pos=pos_map, with_labels=True, node_color='#4FC3F7',
                node_size=400, font_size=7, edge_color='#888', width=1.5, ax=ax)
        ax.set_title(f"Topology ({len(sorted_ids)} qubits)", fontsize=12)
        plt.tight_layout()
        plt.savefig(path, dpi=120, bbox_inches='tight')
        plt.close(fig)
        return True
    except Exception as e:
        print(f"    Topology image error: {e}")
        return False


def physical_to_topo_grid(qubits):
    """Convert physical positions to integer grid topology coordinates.

    Clusters coordinates along each axis so that qubits at similar X or Y
    values get the same integer index. This preserves the 2D spatial
    arrangement (rows/columns) required by CouplingLineStraight.
    """
    sorted_ids = sorted(qubits.keys())
    xs = sorted(set(qubits[i]['pos_x'] for i in sorted_ids))
    ys = sorted(set(qubits[i]['pos_y'] for i in sorted_ids))

    def cluster(vals, tol=50):
        """Merge values within tolerance into clusters, return sorted centers."""
        if not vals:
            return []
        clusters = [[vals[0]]]
        for v in vals[1:]:
            if abs(v - clusters[-1][-1]) < tol:
                clusters[-1].append(v)
            else:
                clusters.append([v])
        return [sum(c) / len(c) for c in clusters]

    x_centers = cluster(xs)
    y_centers = cluster(ys)

    def nearest_idx(val, centers):
        return min(range(len(centers)), key=lambda i: abs(val - centers[i]))

    topo = {}
    for idx in sorted_ids:
        xi = nearest_idx(qubits[idx]['pos_x'], x_centers)
        yi = nearest_idx(qubits[idx]['pos_y'], y_centers)
        topo[idx] = (xi, yi)
    return topo


def build_design(tag, qubits, couplers, edges_def, chip_margin=1500,
                 topo_override=None):
    """Build a GJ-QEDA Design and pre-generate all display artifacts.

    Args:
        topo_override: optional dict {qubit_idx: (col, row)} for topology.
                       If None, auto-computed from physical positions.
    """
    design = Design()
    sorted_ids = sorted(qubits.keys())
    num_qubits = len(sorted_ids)

    # Topology positions: use override or auto-compute from physical layout
    if topo_override:
        topo_grid = topo_override
    else:
        topo_grid = physical_to_topo_grid(qubits)

    topo_positions = Dict()
    for idx in sorted_ids:
        topo_positions[f'q{idx}'] = topo_grid[idx]
    design.generate_topology(options=Dict({"positions": topo_positions, "edges": []}))
    if edges_def:
        design.topology.add_edges(edges_def)

    # Compute typical spacing from physical positions
    if num_qubits >= 2:
        all_diffs = []
        for e in (edges_def or []):
            n0, n1 = e[0], e[1]
            i0 = int(n0[1:])
            i1 = int(n1[1:])
            dx = qubits[i0]['pos_x'] - qubits[i1]['pos_x']
            dy = qubits[i0]['pos_y'] - qubits[i1]['pos_y']
            d = (dx**2 + dy**2) ** 0.5
            if d > 0:
                all_diffs.append(d)
        if not all_diffs:
            xs = [qubits[idx]['pos_x'] for idx in sorted_ids]
            ys = [qubits[idx]['pos_y'] for idx in sorted_ids]
            for i in range(len(xs) - 1):
                d = ((xs[i+1]-xs[i])**2 + (ys[i+1]-ys[i])**2)**0.5
                if d > 0:
                    all_diffs.append(d)
        dist = min(all_diffs) if all_diffs else 2000
    else:
        dist = 2000

    design.generate_qubits_from_topo1(
        qubits_type="Transmon", chip_name="chip0", dist=int(dist)
    )

    gds_opts = design.gds.options
    for idx in sorted_ids:
        qn = f'q{idx}'
        if qn in gds_opts.qubits:
            gds_opts.qubits[qn].gds_pos = (qubits[idx]['pos_x'], qubits[idx]['pos_y'])
    design.gds.inject_options(gds_opts)
    design.gds.qubits.calc_general_ops()

    design.generate_chip_from_qubits(chip_name="chip0", dist=chip_margin)
    chip = design.gds.options.chips.chip0
    sp, ep = chip.start_pos, chip.end_pos
    cw, ch = ep[0] - sp[0], ep[1] - sp[1]

    cpl_count = 0
    if edges_def:
        try:
            design.generate_coupling_lines_from_topo_and_qubits1(
                cpls_type="CouplingLineStraight", chip_name="chip0")
            cpl_count = len(design.gds.options.get("coupling_lines", {}))
        except Exception as e:
            print(f"    Coupling: {e}")

    rdl_count = 0
    try:
        design.generate_readout_lines_from_qubits(
            rdls_type="ReadoutCavity", chip_name="chip0")
        rdl_count = len(design.gds.options.get("readout_lines", {}))
    except Exception as e:
        print(f"    Readout: {e}")

    try:
        design.routing()
    except Exception as e:
        print(f"    Routing: {e}")

    # Render GDS
    design.draw_gds()

    print(f"    {num_qubits}Q, {len(edges_def) if edges_def else 0} edges, "
          f"chip {cw/1000:.1f}x{ch/1000:.1f}mm, "
          f"{cpl_count} cpls, {rdl_count} rdls")

    # Save topology image
    topo_img_path = os.path.join(PICTURE_DIR, f"{tag}_topo.png")
    if not save_topology_image(qubits, edges_def, topo_img_path):
        topo_img_path = None

    # Save GDS as PNG (QPixmap can't load SVG without QtSvg)
    gds_png_path = os.path.join(PICTURE_DIR, f"{tag}_gds.png")
    try:
        render_gds_to_png(design.gds.cell, gds_png_path, dpi=150)
    except Exception as e:
        print(f"    GDS PNG: {e}")
        gds_png_path = None

    # Save GDS file (for 2D editor)
    gds_file_path = os.path.join(GDS_DIR, f"{tag}.gds")
    try:
        design.gds.lib.write_gds(outfile=gds_file_path)
    except Exception as e:
        print(f"    GDS file: {e}")
        gds_file_path = None

    return design, topo_img_path, gds_png_path, gds_file_path


# ---------------------------------------------------------------------------
# Builders
# ---------------------------------------------------------------------------

def build_1bit():
    print("  [1-bit] 10 test qubits")
    qubits, _ = extract_components(
        r"E:\work\bit_test\1bit_test\output\1bit_V2_01redo2.json", ["Q"])
    # Individual test qubits — no coupling edges, auto-compute 2D grid
    return build_design("1bit", qubits, {}, [], chip_margin=2000)


def build_2bit():
    print("  [2-bit] 4 qubits + 2 tunable couplers")
    qubits, couplers = extract_components(
        r"E:\work\bit_test\2bits_test\2bits_coupler_V2_00.json",
        ["Q"], ["tunable_coupler"])
    # 2x2 grid: Q1/Q2 top pair, Q3/Q4 bottom pair
    # Physical: Q1(-200,2000) Q2(200,2000) Q3(-200,-2000) Q4(200,-2000)
    topo = {1: (0, 1), 2: (1, 1), 3: (0, 0), 4: (1, 0)}
    edges = [["q1", "q2"], ["q3", "q4"]]
    return build_design("2bit", qubits, couplers, edges,
                        chip_margin=2000, topo_override=topo)


def build_20bit():
    print("  [20-bit] 20 qubits + 19 couplers (linear chain)")
    qubits, couplers = extract_components(
        r"E:\work\bit_test\20bits_test\CT20QV2_01.json",
        ["xmon_round"], ["tunable_coupler"])
    ids = sorted(qubits.keys())
    # Linear chain topology
    topo = {idx: (i, 0) for i, idx in enumerate(ids)}
    edges = [[f'q{ids[i]}', f'q{ids[i+1]}'] for i in range(len(ids)-1)]
    return build_design("20bit", qubits, couplers, edges,
                        chip_margin=1500, topo_override=topo)


# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------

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

    # Per-design artifacts: {name: (design, topo_path, gds_img_path, gds_file_path)}
    artifacts = {}

    def update_all_tabs(design_name):
        """Update all 4 display tabs for the given design."""
        if design_name not in artifacts:
            return
        design, topo_path, gds_img_path, gds_file_path = artifacts[design_name]

        window.current_name = design_name
        window.design_instance = design

        if hasattr(window, 'synchronizer'):
            window.synchronizer.set_design(design)
        if hasattr(window, 'ai_panel'):
            window.ai_panel.set_design(design)

        da = window.display_area

        # Tab 0: Topology
        if topo_path and os.path.exists(topo_path):
            da.show_topo_image(topo_path)

        # Tab 1: GDS (PNG image)
        if gds_img_path and os.path.exists(gds_img_path):
            da.show_gds_image(gds_img_path)

        # Tab 2: GDS Editor (OCC 3D)
        try:
            if hasattr(da, 'gds_editor') and hasattr(da.gds_editor, 'showDesignGds'):
                da.gds_editor.showDesignGds(design.gds)
        except Exception as e:
            logging.warning(f"GDS Editor update: {e}")

        # Tab 3: 2D Editor (interactive canvas)
        try:
            if gds_file_path and os.path.exists(gds_file_path):
                editor = da.interactive_editor
                if hasattr(editor, 'scene') and hasattr(editor.scene, 'load_gds_file'):
                    editor.scene.clear()
                    editor.scene.load_gds_file(gds_file_path)
                    if hasattr(editor, 'view'):
                        editor.view.fit_all()
        except Exception as e:
            logging.warning(f"2D Editor update: {e}")

        # Dimensions
        try:
            da.update_dimensions(design)
        except Exception:
            pass

    def on_design_changed(design_name):
        """Signal handler: user clicked a different design."""
        if design_name and design_name in artifacts:
            update_all_tabs(design_name)

    def load_all_designs():
        print("=" * 65)
        print("  Loading bit_test designs into GJ-QEDA")
        print("=" * 65)

        builders = [
            ("1-Bit Test (10Q)",       build_1bit),
            ("2-Bit Coupler (4Q+2TC)", build_2bit),
            ("20-Bit Chain (20Q+19TC)",build_20bit),
        ]

        last_name = None
        for name, builder in builders:
            print(f"\n  {name}:")
            try:
                design, topo, gds_img, gds_file = builder()
                artifacts[name] = (design, topo, gds_img, gds_file)

                if not global_state.design_exists(name):
                    global_state.create_design(name, path=None)
                global_state.update_design(name, design)
                last_name = name
                print(f"    -> OK")
            except Exception as e:
                print(f"    -> FAILED: {e}")
                import traceback
                traceback.print_exc()

        if last_name:
            global_state.update_current_design_name(last_name)
            update_all_tabs(last_name)

        names = list(artifacts.keys())
        window.statusBar().showMessage(
            f"Loaded {len(names)} designs: {', '.join(names)}", 10000)
        print(f"\n{'=' * 65}")
        print(f"  Done! {len(names)} designs loaded.")
        print(f"  Click designs in left panel to switch.")
        print(f"{'=' * 65}")
        sys.stdout.flush()

    # Disconnect default handlers that re-render (and fail)
    try:
        global_state.current_design_changed.disconnect(window._handle_design_change)
    except TypeError:
        pass
    try:
        global_state.design_updated.disconnect(window._update_main_design)
    except TypeError:
        pass

    # Connect our custom handler
    global_state.current_design_changed.connect(on_design_changed)

    QTimer.singleShot(800, load_all_designs)
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
