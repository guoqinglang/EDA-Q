"""
Analyze GDS/OASIS hierarchy, layers, and bounding boxes.

Usage:
  python analyze_gds.py --input path/to/file.gds
"""

from __future__ import annotations

import argparse
import collections
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Path to GDS/OASIS file")
    args = parser.parse_args()

    import gdstk

    path = Path(args.input)
    if path.suffix.lower() == ".oas":
        lib = gdstk.read_oas(str(path))
    else:
        lib = gdstk.read_gds(str(path))

    print(f"Input: {path}")
    print(f"Unit: {lib.unit}")
    print(f"Precision: {lib.precision}")
    print(f"Cells: {len(lib.cells)}")

    layer_counter = collections.Counter()
    cell_rows: list[tuple[str, int, int, int]] = []
    bbox = None

    for cell in lib.cells:
        cell_rows.append((cell.name, len(cell.polygons), len(cell.paths), len(cell.references)))
        for poly in cell.polygons:
            layer_counter[(poly.layer, poly.datatype)] += 1
        bb = cell.bounding_box()
        if bb is not None:
            if bbox is None:
                bbox = [bb[0][0], bb[0][1], bb[1][0], bb[1][1]]
            else:
                bbox = [
                    min(bbox[0], bb[0][0]),
                    min(bbox[1], bb[0][1]),
                    max(bbox[2], bb[1][0]),
                    max(bbox[3], bb[1][1]),
                ]

    print(f"Global bbox: {bbox}")
    print("Top layers:")
    for (layer, datatype), count in layer_counter.most_common(20):
        print(f"  layer={layer} datatype={datatype} count={count}")

    print("Heaviest cells:")
    for name, polys, paths, refs in sorted(cell_rows, key=lambda row: row[1], reverse=True)[:20]:
        print(f"  {name}: polygons={polys} paths={paths} refs={refs}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

