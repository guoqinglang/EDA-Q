# -*- coding: utf-8 -*-
"""Pre-render GDS images for GJ-QEDA display (run before GUI launch)."""
import os
import sys

def main():
    gds_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'output', '1bit_V2_01.gds')
    pic_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'picture')
    os.makedirs(pic_dir, exist_ok=True)

    if not os.path.exists(gds_path):
        print(f"ERROR: GDS not found: {gds_path}")
        sys.exit(1)

    import gdspy
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.collections import PatchCollection
    import matplotlib.patches as mpatches
    import numpy as np

    print(f"Loading GDS: {gds_path}")
    lib = gdspy.GdsLibrary(infile=gds_path)
    top_cells = lib.top_level()
    cell = top_cells[0]
    all_polygons = cell.get_polygons(by_spec=True)

    layer_colors = {(1, 0): '#4a90d9', (2, 0): '#e67e22', (3, 0): '#2ecc71',
                    (4, 0): '#e74c3c', (0, 0): '#9b59b6'}
    default_color = '#4a90d9'

    all_x, all_y = [], []
    for polys in all_polygons.values():
        for poly in polys:
            all_x.extend(poly[:, 0])
            all_y.extend(poly[:, 1])

    margin = 500
    total = sum(len(p) for p in all_polygons.values())

    # === 1. GDS PNG (for GDS tab) ===
    gds_png_path = os.path.join(pic_dir, 'gds.png')
    fig, ax = plt.subplots(1, 1, figsize=(16, 16), dpi=150)
    for (layer, dt), polys in all_polygons.items():
        color = layer_colors.get((layer, dt), default_color)
        patches = [plt.Polygon(p, closed=True) for p in polys]
        if patches:
            ax.add_collection(PatchCollection(patches, facecolor=color,
                                              edgecolor='#333', linewidth=0.15, alpha=0.9))
    ax.set_xlim(min(all_x) - margin, max(all_x) + margin)
    ax.set_ylim(min(all_y) - margin, max(all_y) + margin)
    ax.set_aspect('equal')
    ax.set_xlabel('X (um)')
    ax.set_ylabel('Y (um)')
    ax.set_title('1-Bit Quantum Chip Layout (Qiskit Metal)')
    ax.grid(True, alpha=0.2)
    fig.savefig(gds_png_path, bbox_inches='tight', dpi=150)
    plt.close(fig)
    print(f"GDS PNG saved: {gds_png_path}")

    # === 2. Topology PNG (for Topology tab) ===
    topo_path = os.path.join(pic_dir, 'topology.png')
    fig2, ax2 = plt.subplots(1, 1, figsize=(10, 10), dpi=120)
    ax2.set_facecolor('#f8f9fa')

    # Chip outline
    chip_rect = mpatches.FancyBboxPatch(
        (-6.25, -6.25), 12.5, 12.5,
        boxstyle="round,pad=0.1", facecolor='#e8f4f8',
        edgecolor='#2c3e50', linewidth=2)
    ax2.add_patch(chip_rect)

    # Qubit positions (mm)
    qubit_positions = [
        ('Q1', -2.4, 1.48), ('Q2', -1.2, 3.84), ('Q3', 0, 1.48),
        ('Q4', 1.2, 3.84), ('Q5', 2.4, 1.48),
        ('Q6', -2.4, -3.84), ('Q7', -1.2, -1.48), ('Q8', 0, -3.84),
        ('Q9', 1.2, -1.48), ('Q10', 2.4, -3.84),
    ]
    for name, x, y in qubit_positions:
        circle = plt.Circle((x, y), 0.35, facecolor='#3498db',
                            edgecolor='#2c3e50', linewidth=1.5, zorder=5)
        ax2.add_patch(circle)
        ax2.text(x, y, name, ha='center', va='center',
                fontsize=7, fontweight='bold', color='white', zorder=6)

    # Readout lines
    ax2.plot([-5.3, 5.3], [2.66, 2.66], color='#e74c3c', linewidth=2, label='Readout Line')
    ax2.plot([-5.3, 5.3], [-2.66, -2.66], color='#e74c3c', linewidth=2)

    # Qubit to readout connections
    for name, x, y in qubit_positions:
        target_y = 2.66 if y > 0 else -2.66
        ax2.plot([x, x], [y + (0.35 if y > 0 else -0.35), target_y],
                color='#27ae60', linewidth=1, linestyle='--', alpha=0.7)

    # Launch pads on edges
    pad_y = [-4.18, -3.42, -2.66, -1.9, -1.14, -0.38, 0.38, 1.14, 1.9, 2.66, 3.42, 4.18]
    for py in pad_y:
        ax2.plot(-5.7, py, 's', color='#f39c12', markersize=6, zorder=4)
        ax2.plot(5.7, py, 's', color='#f39c12', markersize=6, zorder=4)
    pad_x = [-4.18, -3.42, -2.66, -1.9, -1.14, -0.38, 0.38, 1.14, 1.9, 2.66, 3.42, 4.18]
    for px in pad_x:
        ax2.plot(px, 5.7, 's', color='#f39c12', markersize=6, zorder=4)
        ax2.plot(px, -5.7, 's', color='#f39c12', markersize=6, zorder=4)

    ax2.set_xlim(-7, 7)
    ax2.set_ylim(-7, 7)
    ax2.set_aspect('equal')
    ax2.set_title('Chip Topology - 10 Qubit Design (12.5mm x 12.5mm)',
                  fontsize=13, fontweight='bold')
    ax2.legend(loc='upper right', fontsize=9)
    ax2.grid(True, alpha=0.15)
    fig2.savefig(topo_path, bbox_inches='tight', dpi=120)
    plt.close(fig2)
    print(f"Topology PNG saved: {topo_path}")

    print(f"\nDone! {total} polygons rendered.")
    print(f"Files ready for GJ-QEDA:")
    print(f"  {topo_path}")
    print(f"  {gds_png_path}")


if __name__ == '__main__':
    main()
