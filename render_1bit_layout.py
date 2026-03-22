"""Render 1-bit chip layout to PNG"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.makedirs("./output", exist_ok=True)
import matplotlib; matplotlib.use("Agg")
from api.design import Design
from addict import Dict
import gdspy, matplotlib.pyplot as plt, matplotlib.patches as mpatches, numpy as np, copy, func_modules

# Recreate design
design = Design()
design.generate_topology(qubits_num=1)
design.generate_qubits_from_topo1(qubits_type="Transmon", chip_name="chip0", dist=2000)
design.add_chip(chip_name="chip0", chip_type="RecChip", geometric_ops=Dict({"width":8000,"height":8000}))
design.generate_readout_lines(qubits=True, rdls_type="ReadoutCavityPlus", chip_name="chip0")

# Add pads
q0 = design.gds.qubits.options.q0
gds_ops = design.gds.options
pins_ops = Dict()
for pn, pd in {
    "pin_rdl_out":{"pos":[-300,3600],"orientation":0},
    "pin_rdl_in":{"pos":[300,3600],"orientation":0},
    "pin_xy_1":{"pos":[-3600,200],"orientation":90},
    "pin_xy_2":{"pos":[-3600,-200],"orientation":90},
    "pin_z_1":{"pos":[3600,200],"orientation":270},
    "pin_z_2":{"pos":[3600,-200],"orientation":270},
    "pin_gnd_1":{"pos":[-800,-3600],"orientation":180},
    "pin_gnd_2":{"pos":[800,-3600],"orientation":180},
}.items():
    pins_ops[pn]=Dict({"name":pn,"type":"LaunchPad","chip":"chip0","pos":pd["pos"],"orientation":pd["orientation"]})
pins_ops=func_modules.pins.set_chips(pins_ops,"chip0")
pins_ops=func_modules.pins.set_types(pins_ops,"LaunchPad")
pins_ops=func_modules.pins.soak_pins(pins_ops)
gds_ops.pins=copy.deepcopy(pins_ops)

# Control lines
ctls = Dict()
for cn, cd in {
    "ctl_xy_1": [[-3200,200],[-1500,200],[-1500,115],[-500,115]],
    "ctl_xy_2": [[-3200,-200],[-1500,-200],[-1500,-115],[-500,-115]],
    "ctl_z_1":  [[3200,200],[1500,200],[1500,115],[500,115]],
    "ctl_z_2":  [[3200,-200],[1500,-200],[1500,-115],[500,-115]],
}.items():
    ctls[cn]=Dict({"name":cn,"type":"ChargeLine","chip":"chip0","pos":cd,"width":10,"gap":6,
                   "pad_width":15,"pad_height":25,"distance":50,"corner_radius":80,"outline":[]})
gds_ops.control_lines=copy.deepcopy(ctls)

# Transmission lines
tmls = Dict()
for tn, td in {
    "tml_rdl_out": [[-300,3200],[-300,1600]],
    "tml_rdl_in":  [[300,3200],[300,1600]],
    "tml_gnd_1":   [[-800,-3200],[-800,-1200],[-500,-500]],
    "tml_gnd_2":   [[800,-3200],[800,-1200],[500,-500]],
}.items():
    tmls[tn]=Dict({"name":tn,"type":"TransmissionPath","chip":"chip0","pos":td,"width":10,"gap":6,
                   "corner_radius":90,"outline":[]})
gds_ops.transmission_lines=copy.deepcopy(tmls)
design.gds.inject_options(gds_ops)
design.gds.draw_gds()

# ============= Render =============
cell = design.gds.cell
fig, ax = plt.subplots(1, 1, figsize=(12, 12), dpi=150)

layer_colors = {
    0:'#1E88E5', 1:'#43A047', 2:'#FB8C00', 3:'#E53935',
    4:'#8E24AA', 5:'#00ACC1', 6:'#F4511E', 7:'#6D4C41',
    8:'#546E7A', 9:'#C0CA33', 10:'#FFB300', 11:'#039BE5'
}

all_polys = cell.get_polygons(by_spec=True)
for (layer, dt), polys in all_polys.items():
    color = layer_colors.get(layer, '#888888')
    alpha = 0.5 if layer == 0 else 0.7
    for poly in polys:
        patch = plt.Polygon(poly, closed=True, fill=True,
                           facecolor=color, edgecolor='#333', linewidth=0.2, alpha=alpha)
        ax.add_patch(patch)

bbox = cell.get_bounding_box()
if bbox is not None:
    margin = 500
    ax.set_xlim(bbox[0][0]-margin, bbox[1][0]+margin)
    ax.set_ylim(bbox[0][1]-margin, bbox[1][1]+margin)

ax.set_aspect('equal')
ax.set_xlabel('X (um)', fontsize=11, color='white')
ax.set_ylabel('Y (um)', fontsize=11, color='white')
ax.set_title('GJ-QEDA  1-Bit Transmon Superconducting Quantum Chip', fontsize=14, fontweight='bold', color='white')
ax.grid(True, alpha=0.15, linestyle='--', color='#666')
ax.set_facecolor('#0d1117')
fig.patch.set_facecolor('#010409')
ax.tick_params(colors='#aaa')
for spine in ax.spines.values():
    spine.set_edgecolor('#333')

# Dimension annotations
if bbox is not None:
    w = bbox[1][0]-bbox[0][0]
    h = bbox[1][1]-bbox[0][1]
    dy = bbox[0][1]-350
    ax.annotate('', xy=(bbox[1][0],dy), xytext=(bbox[0][0],dy),
                arrowprops=dict(arrowstyle='<->', color='#FFD54F', lw=1.5))
    ax.text((bbox[0][0]+bbox[1][0])/2, dy-120, f'{w:.0f} um ({w/1000:.1f} mm)',
            ha='center', color='#FFD54F', fontsize=10, fontweight='bold')
    dx = bbox[1][0]+350
    ax.annotate('', xy=(dx,bbox[1][1]), xytext=(dx,bbox[0][1]),
                arrowprops=dict(arrowstyle='<->', color='#FFD54F', lw=1.5))
    ax.text(dx+120, (bbox[0][1]+bbox[1][1])/2, f'{h:.0f} um ({h/1000:.1f} mm)',
            ha='left', va='center', color='#FFD54F', fontsize=10, fontweight='bold', rotation=90)

# Component labels
labels = [
    (0, 0, "q0\n(Transmon)", '#E53935'),
    (-327.5, 900, "Readout\nResonator", '#43A047'),
    (-3200, 200, "XY Ctrl", '#FF9800'),
    (-3200, -200, "XY Ctrl", '#FF9800'),
    (3200, 200, "Z Ctrl", '#AB47BC'),
    (3200, -200, "Z Ctrl", '#AB47BC'),
    (-300, 3200, "Rdl Out\nPad", '#29B6F6'),
    (300, 3200, "Rdl In\nPad", '#29B6F6'),
    (-3600, 200, "Pad", '#78909C'),
    (3600, 200, "Pad", '#78909C'),
    (-800, -3200, "GND", '#78909C'),
    (800, -3200, "GND", '#78909C'),
]
for lx, ly, txt, col in labels:
    ax.annotate(txt, xy=(lx, ly), fontsize=7, ha='center', va='center', color='white',
               bbox=dict(boxstyle='round,pad=0.2', facecolor=col, alpha=0.85, edgecolor='none'))

# Legend
seen = set()
legend_patches = []
for (layer, dt) in all_polys.keys():
    if layer not in seen:
        seen.add(layer)
        legend_patches.append(mpatches.Patch(facecolor=layer_colors.get(layer,'#888'), label=f'Layer {layer}', alpha=0.7))
if legend_patches:
    ax.legend(handles=legend_patches, loc='lower right', fontsize=8,
              facecolor='#1a1a2e', edgecolor='#555', labelcolor='white')

plt.tight_layout()
plt.savefig('./output/1bit_transmon_layout.png', dpi=150, bbox_inches='tight',
            facecolor=fig.get_facecolor())
print("Layout PNG saved: ./output/1bit_transmon_layout.png")
plt.close()
