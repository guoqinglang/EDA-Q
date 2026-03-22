"""
Compare external chip JSON with imported Q-EDA design.

Usage:
  python compare_external_design.py --input "E:\\work\\Quantumchipdesin\\...\\output\\CT20QV2_01.json"
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from qeda.application.services.external_design_importer import import_external_design_file
from qeda.core.geometry.export_gds import design_to_gds


def _count_external(payload: dict[str, Any]) -> tuple[int, int]:
    comps = 0
    routes = 0
    for v in payload.values():
        if not isinstance(v, dict):
            continue
        if "pin_inputs" in v:
            routes += 1
        else:
            comps += 1
    return comps, routes


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="External JSON path")
    parser.add_argument("--export-gds", default="", help="Optional output GDS path")
    parser.add_argument("--layer-profile", default="default", help="Export layer profile")
    parser.add_argument("--flat", action="store_true", help="Disable hierarchical export")
    args = parser.parse_args()

    in_path = Path(args.input)
    with open(in_path, encoding="utf-8") as f:
        payload = json.load(f)
    if not isinstance(payload, dict):
        raise SystemExit("Input JSON must be object-like")

    ext_comp, ext_route = _count_external(payload)
    design, report = import_external_design_file(in_path)

    print("=== External vs Q-EDA Import Report ===")
    print(f"Input: {in_path}")
    print(f"External components: {ext_comp}")
    print(f"External routes:     {ext_route}")
    print(f"Imported components: {report['component_count']}")
    print(f"Imported routes:     {report['route_count']}")
    print(f"Skipped routes:      {report['skipped_routes']}")
    print(f"Coverage components: {report['component_count'] / max(1, ext_comp):.2%}")
    print(f"Coverage routes:     {report['route_count'] / max(1, ext_route):.2%}")
    if report.get("layout_path"):
        print(f"Layout script:       {report['layout_path']}")
        print(f"Layout spec count:   {report.get('layout_spec_count', 0)}")
    if report["warnings"]:
        print("Warnings (first 10):")
        for w in report["warnings"][:10]:
            print(f"  - {w}")

    if args.export_gds:
        out = Path(args.export_gds)
        design_to_gds(
            design,
            out,
            layer_profile=args.layer_profile,
            hierarchical=not args.flat,
        )
        print(f"Exported GDS: {out}")
        try:
            import gdstk

            lib = gdstk.read_gds(str(out))
            total_polygons = 0
            total_paths = 0
            total_refs = 0
            bb = None
            for cell in lib.cells:
                total_polygons += len(cell.polygons)
                total_paths += len(cell.paths)
                total_refs += len(cell.references)
                cbb = cell.bounding_box()
                if cbb is not None:
                    if bb is None:
                        bb = [cbb[0][0], cbb[0][1], cbb[1][0], cbb[1][1]]
                    else:
                        bb[0] = min(bb[0], cbb[0][0])
                        bb[1] = min(bb[1], cbb[0][1])
                        bb[2] = max(bb[2], cbb[1][0])
                        bb[3] = max(bb[3], cbb[1][1])
            print(f"GDS polygons: {total_polygons}")
            print(f"GDS paths:    {total_paths}")
            print(f"GDS refs:     {total_refs}")
            if bb is not None:
                print(
                    "GDS bbox(um): "
                    f"({bb[0]:.2f}, {bb[1]:.2f}) - ({bb[2]:.2f}, {bb[3]:.2f})"
                )
        except Exception as e:
            print(f"GDS stat parse failed: {e}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

