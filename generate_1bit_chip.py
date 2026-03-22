"""
GJ-QEDA - 1-Bit Superconducting Quantum Chip Design (Professional)
=====================================================================
Components matching TGQ-20 single-qubit cell architecture:
  - Transmon qubit (center)
  - Readout resonator (meandering CPW cavity)  
  - XY control line + Z control line (ChargeLine)
  - Transmission lines to chip edge
  - Launch pads (wire bond pads)
  - Chip substrate (8mm x 8mm)
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.makedirs("./output", exist_ok=True)

import matplotlib
matplotlib.use("Agg")

from api.design import Design
from addict import Dict
import copy
import func_modules

print("=" * 60)
print("GJ-QEDA  1-Bit Superconducting Quantum Chip")
print("=" * 60)

# ============================================================
# 1. Design + Topology + Qubit
# ============================================================
design = Design()
design.generate_topology(qubits_num=1)
design.generate_qubits_from_topo1(
    qubits_type="Transmon",
    chip_name="chip0",
    dist=2000
)
q0 = design.gds.qubits.options.q0
print(f"[1/7] Transmon qubit (q0) W={q0.width}um H={q0.height}um Gap={q0.gap}um")

# ============================================================
# 2. Chip substrate 8mm x 8mm
# ============================================================
design.add_chip(
    chip_name="chip0",
    chip_type="RecChip",
    geometric_ops=Dict({"width": 8000, "height": 8000})
)
print("[2/7] Chip substrate: 8000 x 8000 um (8.0 x 8.0 mm)")

# ============================================================
# 3. Readout resonator (meandering CPW)
# ============================================================
design.generate_readout_lines(
    qubits=True,
    rdls_type="ReadoutCavityPlus",
    chip_name="chip0"
)
rdl = design.gds.readout_lines.options.q0_readout
print(f"[3/7] Readout resonator: ReadoutCavityPlus")
print(f"      Start: {rdl.start_pos}, Length: {rdl.length}um, CPW: w={rdl.width} g={rdl.gap}")

# ============================================================
# 4. Launch Pads (wire bond pads) on chip edges
# ============================================================
gds_ops = design.gds.options

# Qubit pin positions
ctrl_pins = q0.control_pins  # [(-337.5, 115.0), (337.5, 115.0), (-337.5, -115.0), (337.5, -115.0)]
rdl_start = rdl.start_pos    # (-327.5, 245.0)

# 8 launch pads around the chip edge
pad_positions = {
    # Top: readout output + readout input feedline
    "pin_rdl_out":   {"pos": [-300, 3600],  "orientation": 0},
    "pin_rdl_in":    {"pos": [300, 3600],   "orientation": 0},
    # Left side: XY control inputs
    "pin_xy_1":      {"pos": [-3600, 200],  "orientation": 90},
    "pin_xy_2":      {"pos": [-3600, -200], "orientation": 90},
    # Right side: Z control inputs
    "pin_z_1":       {"pos": [3600, 200],   "orientation": 270},
    "pin_z_2":       {"pos": [3600, -200],  "orientation": 270},
    # Bottom: coupling/spare/ground
    "pin_gnd_1":     {"pos": [-800, -3600], "orientation": 180},
    "pin_gnd_2":     {"pos": [800, -3600],  "orientation": 180},
}

pins_ops = Dict()
for pname, pdef in pad_positions.items():
    pins_ops[pname] = Dict({
        "name": pname,
        "type": "LaunchPad",
        "chip": "chip0",
        "pos": pdef["pos"],
        "orientation": pdef["orientation"]
    })

pins_ops = func_modules.pins.set_chips(pins_ops, "chip0")
pins_ops = func_modules.pins.set_types(pins_ops, "LaunchPad")
pins_ops = func_modules.pins.soak_pins(pins_ops)
gds_ops.pins = copy.deepcopy(pins_ops)
design.gds.inject_options(gds_ops)
print(f"[4/7] Launch pads: {len(pad_positions)} wire bond pads")

# ============================================================
# 5. Control Lines (XY + Z) - using ChargeLine
#    ChargeLine.pos = [[x1,y1],[x2,y2],...] path of waypoints
# ============================================================
gds_ops = design.gds.options
ctls_ops = Dict()

# XY control line 1: from left pad area to qubit control_pin[0] = (-337.5, 115.0)
ctls_ops["ctl_xy_1"] = Dict({
    "name": "ctl_xy_1",
    "type": "ChargeLine",
    "chip": "chip0",
    "pos": [
        [-3200, 200],       # near left pad
        [-1500, 200],       # route horizontally
        [-1500, 115],       # turn down
        [-500, 115],        # approach qubit
    ],
    "width": 10,
    "gap": 6,
    "pad_width": 15,
    "pad_height": 25,
    "distance": 50,
    "corner_radius": 80,
    "outline": []
})

# XY control line 2: from left lower pad to qubit control_pin[2] = (-337.5, -115.0)
ctls_ops["ctl_xy_2"] = Dict({
    "name": "ctl_xy_2",
    "type": "ChargeLine",
    "chip": "chip0",
    "pos": [
        [-3200, -200],
        [-1500, -200],
        [-1500, -115],
        [-500, -115],
    ],
    "width": 10,
    "gap": 6,
    "pad_width": 15,
    "pad_height": 25,
    "distance": 50,
    "corner_radius": 80,
    "outline": []
})

# Z control line 1: from right pad to qubit control_pin[1] = (337.5, 115.0)
ctls_ops["ctl_z_1"] = Dict({
    "name": "ctl_z_1",
    "type": "ChargeLine",
    "chip": "chip0",
    "pos": [
        [3200, 200],
        [1500, 200],
        [1500, 115],
        [500, 115],
    ],
    "width": 10,
    "gap": 6,
    "pad_width": 15,
    "pad_height": 25,
    "distance": 50,
    "corner_radius": 80,
    "outline": []
})

# Z control line 2: from right lower pad to qubit control_pin[3] = (337.5, -115.0)
ctls_ops["ctl_z_2"] = Dict({
    "name": "ctl_z_2",
    "type": "ChargeLine",
    "chip": "chip0",
    "pos": [
        [3200, -200],
        [1500, -200],
        [1500, -115],
        [500, -115],
    ],
    "width": 10,
    "gap": 6,
    "pad_width": 15,
    "pad_height": 25,
    "distance": 50,
    "corner_radius": 80,
    "outline": []
})

gds_ops.control_lines = copy.deepcopy(ctls_ops)
design.gds.inject_options(gds_ops)
print(f"[5/7] Control lines: 2x XY + 2x Z (ChargeLine)")

# ============================================================
# 6. Transmission Lines (readout feedline + ground connections)
# ============================================================
gds_ops = design.gds.options
tmls_ops = Dict()

# Readout output transmission line: from top pad to near readout resonator
tmls_ops["tml_rdl_out"] = Dict({
    "name": "tml_rdl_out",
    "type": "TransmissionPath",
    "chip": "chip0",
    "pos": [
        [-300, 3200],
        [-300, 1600],
    ],
    "width": 10,
    "gap": 6,
    "corner_radius": 90,
    "outline": []
})

# Readout input feedline: from top right pad
tmls_ops["tml_rdl_in"] = Dict({
    "name": "tml_rdl_in",
    "type": "TransmissionPath",
    "chip": "chip0",
    "pos": [
        [300, 3200],
        [300, 1600],
    ],
    "width": 10,
    "gap": 6,
    "corner_radius": 90,
    "outline": []
})

# Ground line 1: from bottom left pad
tmls_ops["tml_gnd_1"] = Dict({
    "name": "tml_gnd_1",
    "type": "TransmissionPath",
    "chip": "chip0",
    "pos": [
        [-800, -3200],
        [-800, -1200],
        [-500, -500],
    ],
    "width": 10,
    "gap": 6,
    "corner_radius": 90,
    "outline": []
})

# Ground line 2: from bottom right pad
tmls_ops["tml_gnd_2"] = Dict({
    "name": "tml_gnd_2",
    "type": "TransmissionPath",
    "chip": "chip0",
    "pos": [
        [800, -3200],
        [800, -1200],
        [500, -500],
    ],
    "width": 10,
    "gap": 6,
    "corner_radius": 90,
    "outline": []
})

gds_ops.transmission_lines = copy.deepcopy(tmls_ops)
design.gds.inject_options(gds_ops)
print(f"[6/7] Transmission lines: 4 (readout in/out + 2x ground)")

# ============================================================
# 7. Save Outputs
# ============================================================
gds_path = design.gds.save_gds("./output/1bit_transmon_chip.gds")
print(f"[7/7] GDS saved: {gds_path}")

try:
    design.gds.save_svg(width=1200, path="./output/1bit_transmon_chip.svg")
    print("      SVG saved")
except Exception as e:
    print(f"      SVG error: {e}")

try:
    design.topology.save_image(path="./output/1bit_topology.png")
except:
    pass

try:
    design.export_options("./output/1bit_transmon_config.txt")
    print("      Config exported")
except:
    pass

# Bounding box
try:
    bbox = design.gds.get_gds_bounding_box()
    if bbox:
        min_c, max_c = bbox
        w, h = max_c[0]-min_c[0], max_c[1]-min_c[1]
        print(f"\n=== CHIP: {w:.0f} x {h:.0f} um ({w/1000:.1f} x {h/1000:.1f} mm) ===")
except:
    pass

# Summary
print(f"\n=== COMPONENTS ===")
opts = design.gds.options
for cat in ['qubits','readout_lines','control_lines','transmission_lines','pins','air_bridges','chips']:
    items = getattr(opts, cat, Dict())
    cnt = len([k for k in items if items[k]])
    print(f"  {cat:22s}: {cnt}")

print(f"\nDONE!")
