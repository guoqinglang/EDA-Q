# -*- coding: utf-8 -*-
"""
Rebuild all designs (1bit, 2bit, 20bit) from JSON parameter files.
Uses standard Qiskit Metal components to approximate the designs.
Exports GDS files via direct gdspy conversion.
"""
import os
import sys
import json
import warnings
warnings.filterwarnings('ignore')

os.environ['QISKIT_METAL_HEADLESS'] = '1'

from qiskit_metal import Dict, designs
from qiskit_metal.qlibrary.terminations.launchpad_wb import LaunchpadWirebond
from qiskit_metal.qlibrary.couplers.coupled_line_tee import CoupledLineTee
from qiskit_metal.qlibrary.terminations.open_to_ground import OpenToGround
from qiskit_metal.qlibrary.tlines.meandered import RouteMeander
from qiskit_metal.qlibrary.tlines.pathfinder import RoutePathfinder

# Use TransmonPocket as substitute for TransmonPocketRoundTeeth
from qiskit_metal.qlibrary.qubits.transmon_pocket import TransmonPocket

import gdspy


def classify_component(name, params):
    """Classify component type from parameter keys and name patterns."""
    keys = set(params.keys())

    # Qubit types
    if 'cross_width' in keys and 'cross_length' in keys:
        return 'qubit'

    # Tunable coupler (approximate as qubit)
    if name.startswith('tunable_coupler'):
        return 'tunable_coupler'

    # Launchpad
    if name.startswith('launchpad') or name.startswith('launch_'):
        return 'launchpad'

    # CoupledLineTee
    if 'prime_width' in keys and 'coupling_space' in keys:
        return 'coupled_line_tee'

    # OpenToGround
    if 'termination_gap' in keys:
        return 'open_to_ground'

    # Connector (custom component - approximate as open_to_ground)
    if name.startswith('connector') and 'width0' in keys:
        return 'connector'

    # Route types (meander, readout, xy, z lines)
    if 'pin_inputs' in keys:
        if 'meander' in keys:
            return 'route_meander'
        elif 'anchors' in keys:
            return 'route_pathfinder'
        else:
            return 'route_meander'

    return 'unknown'


def parse_value(val):
    """Parse a parameter value that may be a string with units."""
    if isinstance(val, (int, float)):
        return val
    if isinstance(val, str):
        val = val.strip()
        # Handle unit suffixes
        for unit, factor in [('mm', 1.0), ('um', 0.001), ('µm', 0.001)]:
            if val.endswith(unit):
                try:
                    return float(val[:-len(unit)].strip()) * factor
                except ValueError:
                    return val
        try:
            return float(val)
        except ValueError:
            return val
    return val


def build_qubit(design, name, params):
    """Build a TransmonPocket from qubit parameters."""
    opts = Dict()
    opts.pos_x = str(params.get('pos_x', '0')) + 'mm' if isinstance(params.get('pos_x'), (int, float)) else str(params.get('pos_x', '0mm'))
    opts.pos_y = str(params.get('pos_y', '0')) + 'mm' if isinstance(params.get('pos_y'), (int, float)) else str(params.get('pos_y', '0mm'))
    opts.orientation = str(params.get('orientation', '0'))

    # Map cross dimensions to pocket dimensions
    if 'cross_width' in params:
        opts.pad_width = str(params['cross_width']) if isinstance(params['cross_width'], str) else str(params['cross_width']) + 'um'
    if 'cross_length' in params:
        opts.pad_height = str(params['cross_length']) if isinstance(params['cross_length'], str) else str(params['cross_length']) + 'um'
    if 'cross_gap' in params:
        opts.pad_gap = str(params['cross_gap']) if isinstance(params['cross_gap'], str) else str(params['cross_gap']) + 'um'
    if 'pocket_height' in params:
        opts.pocket_height = str(params['pocket_height']) if isinstance(params['pocket_height'], str) else str(params['pocket_height']) + 'um'
    if 'pocket_width' in params:
        opts.pocket_width = str(params['pocket_width']) if isinstance(params['pocket_width'], str) else str(params['pocket_width']) + 'um'

    # Connection pads
    if 'connection_pads' in params:
        opts.connection_pads = {}
        for pad_name, pad_opts in params['connection_pads'].items():
            opts.connection_pads[pad_name] = {}
            for k, v in pad_opts.items():
                if k in ('connector_type', 'xyline_location', 'zline_direction'):
                    continue
                opts.connection_pads[pad_name][k] = str(v) if not isinstance(v, str) else v

    try:
        return TransmonPocket(design, name, options=opts)
    except Exception as e:
        print(f"  Warning: Could not create qubit {name}: {e}")
        return None


def build_launchpad(design, name, params):
    """Build a LaunchpadWirebond from launchpad parameters."""
    opts = Dict()
    opts.pos_x = str(params.get('pos_x', '0')) + 'mm' if isinstance(params.get('pos_x'), (int, float)) else str(params.get('pos_x', '0mm'))
    opts.pos_y = str(params.get('pos_y', '0')) + 'mm' if isinstance(params.get('pos_y'), (int, float)) else str(params.get('pos_y', '0mm'))
    opts.orientation = str(params.get('orientation', '0'))

    for key in ['pad_width', 'pad_height', 'pad_gap', 'lead_length', 'trace_width', 'trace_gap']:
        if key in params:
            opts[key] = str(params[key]) if not isinstance(params[key], str) else params[key]

    try:
        return LaunchpadWirebond(design, name, options=opts)
    except Exception as e:
        print(f"  Warning: Could not create launchpad {name}: {e}")
        return None


def build_coupled_line_tee(design, name, params):
    """Build a CoupledLineTee."""
    opts = Dict()
    opts.pos_x = str(params.get('pos_x', '0')) + 'mm' if isinstance(params.get('pos_x'), (int, float)) else str(params.get('pos_x', '0mm'))
    opts.pos_y = str(params.get('pos_y', '0')) + 'mm' if isinstance(params.get('pos_y'), (int, float)) else str(params.get('pos_y', '0mm'))
    opts.orientation = str(params.get('orientation', '0'))

    for key in ['coupling_length', 'coupling_space', 'prime_width', 'prime_gap',
                'second_width', 'second_gap', 'open_termination', 'mirror',
                'down_length']:
        if key in params:
            val = params[key]
            if isinstance(val, bool):
                opts[key] = val
            elif isinstance(val, str):
                opts[key] = val
            else:
                opts[key] = str(val) + 'um'

    try:
        return CoupledLineTee(design, name, options=opts)
    except Exception as e:
        print(f"  Warning: Could not create CoupledLineTee {name}: {e}")
        return None


def build_open_to_ground(design, name, params):
    """Build an OpenToGround."""
    opts = Dict()
    opts.pos_x = str(params.get('pos_x', '0')) + 'mm' if isinstance(params.get('pos_x'), (int, float)) else str(params.get('pos_x', '0mm'))
    opts.pos_y = str(params.get('pos_y', '0')) + 'mm' if isinstance(params.get('pos_y'), (int, float)) else str(params.get('pos_y', '0mm'))
    opts.orientation = str(params.get('orientation', '0'))

    for key in ['width', 'gap', 'termination_gap']:
        if key in params:
            opts[key] = str(params[key]) if not isinstance(params[key], str) else params[key]

    try:
        return OpenToGround(design, name, options=opts)
    except Exception as e:
        print(f"  Warning: Could not create OpenToGround {name}: {e}")
        return None


def export_design_to_gds(design, output_path):
    """Export design qgeometry to GDS using direct gdspy."""
    lib = gdspy.GdsLibrary()
    top_cell = lib.new_cell('TOP')

    all_tables = design.qgeometry
    total = 0

    for table_type in ['poly', 'path', 'junction']:
        try:
            table = all_tables.tables.get(table_type)
            if table is None or len(table) == 0:
                continue
            for idx, row in table.iterrows():
                geom = row.get('geometry')
                layer = int(row.get('layer', 1))
                if geom is None:
                    continue
                try:
                    if hasattr(geom, 'exterior'):  # Polygon
                        coords = list(geom.exterior.coords)
                        if len(coords) > 2:
                            poly = gdspy.Polygon(
                                [(c[0]*1e3, c[1]*1e3) for c in coords], layer=layer)
                            top_cell.add(poly)
                            total += 1
                        for interior in geom.interiors:
                            hole_coords = list(interior.coords)
                            if len(hole_coords) > 2:
                                hole = gdspy.Polygon(
                                    [(c[0]*1e3, c[1]*1e3) for c in hole_coords], layer=layer)
                                top_cell.add(hole)
                                total += 1
                    elif hasattr(geom, 'coords'):  # LineString -> buffer
                        coords = list(geom.coords)
                        if len(coords) >= 2:
                            width = float(row.get('width', 0.01))
                            try:
                                buffered = geom.buffer(width / 2, cap_style=2, join_style=2)
                                if hasattr(buffered, 'exterior'):
                                    bcoords = list(buffered.exterior.coords)
                                    if len(bcoords) > 2:
                                        poly = gdspy.Polygon(
                                            [(c[0]*1e3, c[1]*1e3) for c in bcoords], layer=layer)
                                        top_cell.add(poly)
                                        total += 1
                            except:
                                pass
                    elif hasattr(geom, 'geoms'):  # Multi
                        for sub_geom in geom.geoms:
                            if hasattr(sub_geom, 'exterior'):
                                coords = list(sub_geom.exterior.coords)
                                if len(coords) > 2:
                                    poly = gdspy.Polygon(
                                        [(c[0]*1e3, c[1]*1e3) for c in coords], layer=layer)
                                    top_cell.add(poly)
                                    total += 1
                except Exception:
                    pass
        except Exception as te:
            print(f"  Warning processing table {table_type}: {te}")

    lib.write_gds(output_path)
    print(f"  GDS exported: {output_path} ({total} polygons)")
    return total


def apply_square_lattice_20bit(data):
    """Rearrange 20 qubits into a 5×4 square lattice with couplers and TQs."""
    COLS = 4
    ROWS = 5
    SPACING = 1.5  # mm between adjacent qubits

    # Qubit grid positions (5 rows × 4 columns)
    # Row 0 (bottom): Q0-Q3, Row 1: Q4-Q7, ..., Row 4 (top): Q16-Q19
    qubit_names = [f'xmon_round{i}' for i in range(20)]
    qubit_grid = {}  # (row, col) -> qubit_name
    for i, qn in enumerate(qubit_names):
        row = i // COLS
        col = i % COLS
        qubit_grid[(row, col)] = qn
        x = (col - (COLS - 1) / 2) * SPACING  # center horizontally
        y = (row - (ROWS - 1) / 2) * SPACING  # center vertically
        if qn in data:
            data[qn]['pos_x'] = x
            data[qn]['pos_y'] = f'{y * 1000}um'

    # Coupler positions (between adjacent qubit pairs)
    coupler_names = [f'tunable_coupler{i}' for i in range(19)]
    coupler_pairs = []

    # Horizontal couplers: 3 per row × 5 rows = 15
    for row in range(ROWS):
        for col in range(COLS - 1):
            q1 = qubit_grid[(row, col)]
            q2 = qubit_grid[(row, col + 1)]
            x1 = (col - (COLS - 1) / 2) * SPACING
            x2 = (col + 1 - (COLS - 1) / 2) * SPACING
            y = (row - (ROWS - 1) / 2) * SPACING
            coupler_pairs.append(((x1 + x2) / 2, y, '0'))

    # Vertical couplers: fill remaining with vertical links
    # Pick 4 vertical: connect column 0 rows 0-1, col 1 rows 1-2, col 2 rows 2-3, col 3 rows 3-4
    vert_links = [(0, 0, 1), (1, 1, 2), (2, 2, 3), (3, 3, 4)]
    for col, r1, r2 in vert_links:
        x = (col - (COLS - 1) / 2) * SPACING
        y1 = (r1 - (ROWS - 1) / 2) * SPACING
        y2 = (r2 - (ROWS - 1) / 2) * SPACING
        coupler_pairs.append((x, (y1 + y2) / 2, '90'))

    for i, cn in enumerate(coupler_names):
        if cn in data and i < len(coupler_pairs):
            cx, cy, orient = coupler_pairs[i]
            data[cn]['pos_x'] = cx
            data[cn]['pos_y'] = f'{cy * 1000}um'
            data[cn]['orientation'] = orient

    # TQ (CoupledLineTee) positions: offset above each qubit
    tq_names = [f'TQ{i}' for i in range(20)]
    for i, tqn in enumerate(tq_names):
        if tqn not in data:
            continue
        row = i // COLS
        col = i % COLS
        x = (col - (COLS - 1) / 2) * SPACING
        y = (row - (ROWS - 1) / 2) * SPACING
        # Alternate TQ offset: even rows above, odd rows below
        tq_offset = 0.6 if (row % 2 == 0) else -0.6
        data[tqn]['pos_x'] = f'{x * 1000}um'
        data[tqn]['pos_y'] = f'{(y + tq_offset) * 1000}um'

    print(f"  Applied 5×4 square lattice layout (spacing={SPACING}mm)")
    return data


def rebuild_design(json_path, chip_size_x='10mm', chip_size_y='10mm'):
    """Rebuild a Qiskit Metal design from JSON parameters."""
    print(f"\nRebuilding from: {json_path}")

    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # Apply square lattice for 20-bit design
    qubit_names = [k for k in data.keys() if k.startswith('xmon_round')]
    if len(qubit_names) == 20:
        data = apply_square_lattice_20bit(data)

    design = designs.DesignPlanar()
    design.chips['main']['material'] = 'sapphire'
    design.chips.main.size['size_x'] = chip_size_x
    design.chips.main.size['size_y'] = chip_size_y
    design.variables.cpw_gap = '5um'

    stats = {'qubit': 0, 'launchpad': 0, 'coupled_line_tee': 0,
             'open_to_ground': 0, 'route': 0, 'skipped': 0, 'failed': 0}

    # First pass: create non-route components
    created_components = {}
    for name, params in data.items():
        comp_type = classify_component(name, params)

        if comp_type == 'qubit':
            comp = build_qubit(design, name, params)
            if comp:
                created_components[name] = comp
                stats['qubit'] += 1
            else:
                stats['failed'] += 1

        elif comp_type == 'tunable_coupler':
            # Approximate tunable coupler as a small TransmonPocket
            # with Control and Flux pins for route connectivity
            opts = Dict()
            opts.pos_x = str(params.get('pos_x', '0')) + 'mm' if isinstance(params.get('pos_x'), (int, float)) else str(params.get('pos_x', '0mm'))
            opts.pos_y = str(params.get('pos_y', '0')) + 'mm' if isinstance(params.get('pos_y'), (int, float)) else str(params.get('pos_y', '0mm'))
            opts.orientation = str(params.get('orientation', '0'))
            opts.pad_width = '30um'
            opts.pad_height = '30um'
            opts.pocket_height = '100um'
            opts.pocket_width = '100um'
            # Add standard coupler pins
            opts.connection_pads = {}
            if 'connection_pads' in params and params['connection_pads']:
                for pad_name, pad_opts in params['connection_pads'].items():
                    opts.connection_pads[pad_name] = {}
                    for k, v in pad_opts.items():
                        if k in ('connector_type', 'xyline_location', 'zline_direction'):
                            continue
                        opts.connection_pads[pad_name][k] = str(v) if not isinstance(v, str) else v
            # Always add Control and Flux pins for route connectivity
            if 'Control' not in opts.connection_pads:
                opts.connection_pads['Control'] = dict(
                    claw_length='30um', connector_location='90')
            if 'Flux' not in opts.connection_pads:
                opts.connection_pads['Flux'] = dict(
                    claw_length='30um', connector_location='-90')
            if 'bus_01' not in opts.connection_pads:
                opts.connection_pads['bus_01'] = dict(
                    claw_length='30um', connector_location='0')
            try:
                comp = TransmonPocket(design, name, options=opts)
                created_components[name] = comp
                stats['qubit'] += 1
            except Exception as e:
                print(f"  Warning: Could not create tunable_coupler {name}: {e}")
                stats['failed'] += 1

        elif comp_type == 'launchpad':
            comp = build_launchpad(design, name, params)
            if comp:
                created_components[name] = comp
                stats['launchpad'] += 1
            else:
                stats['failed'] += 1

        elif comp_type == 'coupled_line_tee':
            comp = build_coupled_line_tee(design, name, params)
            if comp:
                created_components[name] = comp
                stats['coupled_line_tee'] += 1
            else:
                stats['failed'] += 1

        elif comp_type == 'open_to_ground':
            comp = build_open_to_ground(design, name, params)
            if comp:
                created_components[name] = comp
                stats['open_to_ground'] += 1
            else:
                stats['failed'] += 1

        elif comp_type == 'connector':
            # Approximate connector as TransmonPocket with c_pin_r and c_pin_l
            opts = Dict()
            opts.pos_x = str(params.get('pos_x', '0')) + 'mm' if isinstance(params.get('pos_x'), (int, float)) else str(params.get('pos_x', '0mm'))
            opts.pos_y = str(params.get('pos_y', '0')) + 'mm' if isinstance(params.get('pos_y'), (int, float)) else str(params.get('pos_y', '0mm'))
            opts.orientation = str(params.get('orientation', '0'))
            opts.pad_width = '20um'
            opts.pad_height = '20um'
            opts.pocket_height = '60um'
            opts.pocket_width = '60um'
            opts.connection_pads = dict(
                c_pin_r=dict(claw_length='20um', connector_location='0'),
                c_pin_l=dict(claw_length='20um', connector_location='180'),
            )
            try:
                comp = TransmonPocket(design, name, options=opts)
                created_components[name] = comp
                stats['qubit'] += 1
            except Exception as e:
                print(f"  Warning: Could not create connector {name}: {e}")
                stats['failed'] += 1

        elif comp_type in ('route_meander', 'route_pathfinder'):
            stats['route'] += 1  # Will attempt in second pass

        else:
            stats['skipped'] += 1

    # Second pass: attempt routes (often fail, that's OK)
    route_success = 0
    for name, params in data.items():
        comp_type = classify_component(name, params)
        if comp_type not in ('route_meander', 'route_pathfinder'):
            continue

        pin_inputs = params.get('pin_inputs', {})
        if not pin_inputs:
            continue

        # Check if referenced components exist
        start_comp = pin_inputs.get('start_pin', {}).get('component', '')
        end_comp = pin_inputs.get('end_pin', {}).get('component', '')
        if start_comp not in created_components or end_comp not in created_components:
            continue

        try:
            opts = Dict()
            opts.pin_inputs = Dict()
            opts.pin_inputs.start_pin = Dict(pin_inputs.get('start_pin', {}))
            opts.pin_inputs.end_pin = Dict(pin_inputs.get('end_pin', {}))

            if 'fillet' in params:
                opts.fillet = str(params['fillet']) if not isinstance(params['fillet'], str) else params['fillet']
            if 'total_length' in params:
                opts.total_length = str(params['total_length']) if not isinstance(params['total_length'], str) else params['total_length']
            if 'trace_width' in params:
                opts.trace_width = str(params['trace_width']) if not isinstance(params['trace_width'], str) else params['trace_width']

            if 'lead' in params:
                opts.lead = Dict(params['lead'])

            if comp_type == 'route_meander' and 'meander' in params:
                opts.meander = Dict(params['meander'])
                comp = RouteMeander(design, name, options=opts)
            else:
                comp = RoutePathfinder(design, name, options=opts)

            created_components[name] = comp
            route_success += 1
        except Exception:
            pass

    # Clean up failed components
    failed_names = []
    for name in list(design.components.keys()):
        try:
            comp = design.components[name]
            qgeom = design.qgeometry
            tables = qgeom.tables
            has_geom = False
            for tname, table in tables.items():
                if len(table) > 0:
                    mask = table['component'] == comp.id
                    if mask.any():
                        has_geom = True
                        break
            if not has_geom:
                failed_names.append(name)
        except:
            pass

    for name in failed_names:
        try:
            design.delete_component(name)
        except:
            pass

    print(f"  Components: {stats}")
    print(f"  Routes succeeded: {route_success}")
    print(f"  Cleaned up {len(failed_names)} empty components")

    return design


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    output_dir = os.path.join(base_dir, 'output')
    os.makedirs(output_dir, exist_ok=True)

    designs_config = [
        {
            'name': '1bit',
            'json': r'E:\work\bit_test\1bit_test\output\1bit_V2_01redo2.json',
            'existing_gds': r'E:\work\bit_test\1bit_test\output\1bit_V2_01redo2.gds',
            'output_gds': os.path.join(output_dir, '1bit_V2_01.gds'),
            'chip_x': '10mm',
            'chip_y': '10mm',
        },
        {
            'name': '2bit',
            'json': r'E:\work\bit_test\2bits_test\2bits_coupler_V2_00.json',
            'existing_gds': None,
            'output_gds': os.path.join(output_dir, '2bits_coupler_V2_00.gds'),
            'chip_x': '10mm',
            'chip_y': '10mm',
        },
        {
            'name': '20bit',
            'json': r'E:\work\bit_test\20bits_test\CT20QV2_01.json',
            'existing_gds': None,
            'output_gds': os.path.join(output_dir, 'CT20QV2_01.gds'),
            'chip_x': '10mm',
            'chip_y': '10mm',
        },
    ]

    for cfg in designs_config:
        print(f"\n{'='*60}")
        print(f"Processing: {cfg['name']}")
        print(f"{'='*60}")

        # Use existing GDS if available (copy to output)
        if cfg['existing_gds'] and os.path.exists(cfg['existing_gds']):
            import shutil
            shutil.copy2(cfg['existing_gds'], cfg['output_gds'])
            print(f"  Using existing GDS: {cfg['existing_gds']}")
            print(f"  Copied to: {cfg['output_gds']}")
            continue

        if not os.path.exists(cfg['json']):
            print(f"  JSON not found: {cfg['json']}")
            continue

        try:
            design = rebuild_design(cfg['json'], cfg['chip_x'], cfg['chip_y'])
            gdspy.current_library = gdspy.GdsLibrary()
            export_design_to_gds(design, cfg['output_gds'])
        except Exception as e:
            print(f"  ERROR: {e}")
            import traceback
            traceback.print_exc()

    print(f"\n{'='*60}")
    print("All designs processed!")
    print(f"{'='*60}")


if __name__ == '__main__':
    main()
