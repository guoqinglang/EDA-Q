# Debug script to check GDS polygon coordinates
import os
os.environ['QISKIT_METAL_HEADLESS'] = '1'
import gdspy

gds_path = r'E:\work\EDA-Q-main\output\1bit_V2_01.gds'
lib = gdspy.GdsLibrary(infile=gds_path)
top_cells = lib.top_level()
cell = top_cells[0]
all_polys = cell.get_polygons(by_spec=True)

for (layer, dt), polys in all_polys.items():
    print(f"Layer ({layer},{dt}): {len(polys)} polygons")
    for i, p in enumerate(polys[:3]):
        print(f"  Poly {i}: x=[{p[:,0].min():.1f}, {p[:,0].max():.1f}], y=[{p[:,1].min():.1f}, {p[:,1].max():.1f}]")
    if len(polys) > 3:
        print(f"  ... and {len(polys)-3} more")

# Overall bounds
import numpy as np
all_pts = np.vstack([p for polys in all_polys.values() for p in polys])
print(f"\nOverall bounds: x=[{all_pts[:,0].min():.1f}, {all_pts[:,0].max():.1f}], y=[{all_pts[:,1].min():.1f}, {all_pts[:,1].max():.1f}]")
print(f"GDS unit: {lib.unit}, precision: {lib.precision}")
