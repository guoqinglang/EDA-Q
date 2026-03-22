# -*- coding: utf-8 -*-
"""
Rebuild the 1bit_V2_01 design from JSON parameters and export to GDS.
Uses standard Qiskit Metal components as substitutes for custom ones.
"""
import json
import sys
import os

# Ensure headless mode
os.environ['QISKIT_METAL_HEADLESS'] = '1'

from qiskit_metal import designs, Dict
from qiskit_metal.qlibrary.terminations.launchpad_wb import LaunchpadWirebond
from qiskit_metal.qlibrary.couplers.coupled_line_tee import CoupledLineTee
from qiskit_metal.qlibrary.tlines.meandered import RouteMeander
from qiskit_metal.qlibrary.tlines.pathfinder import RoutePathfinder
from qiskit_metal.qlibrary.terminations.open_to_ground import OpenToGround
from qiskit_metal.qlibrary.qubits.transmon_pocket import TransmonPocket

def parse_value(val):
    """Parse Qiskit Metal string values like '5.328 mm' or '-4.18mm' to float mm."""
    if isinstance(val, (int, float)):
        return val
    val = str(val).strip()
    if val.endswith('mm'):
        return float(val.replace('mm', '').strip())
    elif val.endswith('um'):
        return float(val.replace('um', '').strip()) / 1000.0
    return val

def main():
    # Load JSON parameters
    json_path = r'E:\work\1bit_test\1bit_test\output\1bit_V2_01redo2.json'
    with open(json_path, 'r', encoding='utf-8') as f:
        params = json.load(f)

    # Create design
    design = designs.DesignPlanar()
    design.chips.main.size['size_x'] = '12.5mm'
    design.chips.main.size['size_y'] = '12.5mm'
    design.chips['main']['material'] = 'sapphire'
    design.chips['main']['size']['sample_holder_top'] = '430um'
    design.chips['main']['size']['sample_holder_bottom'] = '430um'
    design.chips['main']['size']['size_z'] = '-430um'
    design.variables.cpw_gap = '5 um'
    design.variables.cpw_width = '10 um'
    design.overwrite_enabled = True

    # Phase 1: Create LaunchpadWirebond components (launch_line0 to launch_line47)
    print("Creating launch pads...")
    for name, opts in params.items():
        if name.startswith('launch_line'):
            opt = Dict(
                pos_x=opts['pos_x'],
                pos_y=opts['pos_y'],
                orientation=opts['orientation'],
                chip=opts.get('chip', 'main'),
                trace_width=opts.get('trace_width', '10 um'),
                trace_gap=opts.get('trace_gap', '5 um'),
                lead_length=opts.get('lead_length', '67 um'),
                pad_width=opts.get('pad_width', '250 um'),
                pad_height=opts.get('pad_height', '250 um'),
                pad_gap=opts.get('pad_gap', '100 um'),
                taper_height=opts.get('taper_height', '122 um'),
            )
            LaunchpadWirebond(design, name, options=opt)

    # Phase 2: Create CoupledLineTee components (TQ0-TQ8, TQ_prime0-TQ_prime8)
    print("Creating coupled line tees...")
    for name, opts in params.items():
        if (name.startswith('TQ') and not name.startswith('TQ_seg') and
            not name.startswith('TQ_prime_seg') and 'pin_inputs' not in opts):
            opt = Dict(
                pos_x=opts['pos_x'],
                pos_y=opts['pos_y'],
                orientation=opts['orientation'],
                chip=opts.get('chip', 'main'),
                prime_width=opts.get('prime_width', '10um'),
                prime_gap=opts.get('prime_gap', '5um'),
                second_width=opts.get('second_width', '10um'),
                second_gap=opts.get('second_gap', '5um'),
                coupling_space=opts.get('coupling_space', '3um'),
                coupling_length=opts.get('coupling_length', '40um'),
                over_length=opts.get('over_length', '250um'),
                down_length=opts.get('down_length', '100um'),
                fillet=opts.get('fillet', '25um'),
                mirror=opts.get('mirror', False),
                open_termination=opts.get('open_termination', False),
            )
            CoupledLineTee(design, name, options=opt)

    # Phase 3: Create Transmon qubits (Q1-Q10)
    print("Creating transmon qubits...")
    for name, opts in params.items():
        if name.startswith('Q') and name[1:].isdigit():
            conn_pads = {}
            if 'connection_pads' in opts:
                for pad_name, pad_opts in opts['connection_pads'].items():
                    conn_pads[pad_name] = dict(
                        pad_gap=pad_opts.get('pad_gap', '30um'),
                        pad_width=pad_opts.get('pad_width', '22um'),
                        pad_height=pad_opts.get('pad_height', '40um'),
                        pad_cpw_shift=pad_opts.get('pad_cpw_shift', '0um'),
                        pad_cpw_extent=pad_opts.get('pad_cpw_extent', '25um'),
                        cpw_width=pad_opts.get('cpw_width', '10um'),
                        cpw_gap=pad_opts.get('cpw_gap', '5um'),
                        cpw_extend=pad_opts.get('cpw_extend', '20um'),
                        pocket_extent=pad_opts.get('pocket_extent', '5um'),
                        pocket_rise=pad_opts.get('pocket_rise', '0um'),
                        loc_W=pad_opts.get('loc_W', 0),
                        loc_H=pad_opts.get('loc_H', 1),
                    )
            opt = Dict(
                pos_x=opts['pos_x'],
                pos_y=opts['pos_y'],
                orientation=opts['orientation'],
                chip=opts.get('chip', 'main'),
                pad_gap=opts.get('pad_gap', '80um'),
                inductor_width=opts.get('inductor_width', '20um'),
                pad_width=opts.get('pad_width', '530um'),
                pad_height=opts.get('pad_height', '150um'),
                pocket_width=opts.get('pocket_width', '800um'),
                pocket_height=opts.get('pocket_height', '600um'),
                connection_pads=conn_pads,
                gds_cell_name=opts.get('gds_cell_name', 'my_other_junction'),
                hfss_inductance=opts.get('hfss_inductance', '10nH'),
            )
            TransmonPocket(design, name, options=opt)

    # Phase 4: Create OpenToGround components (Otg0-Otg7)
    print("Creating open terminations...")
    for name, opts in params.items():
        if name.startswith('Otg'):
            opt = Dict(
                pos_x=str(opts['pos_x']) + 'mm' if isinstance(opts['pos_x'], (int, float)) else opts['pos_x'],
                pos_y=str(opts['pos_y']) + 'mm' if isinstance(opts['pos_y'], (int, float)) else opts['pos_y'],
                orientation=opts.get('orientation', '90'),
                chip=opts.get('chip', 'main'),
                width=opts.get('width', '10um'),
                gap=opts.get('gap', '5um'),
                termination_gap=opts.get('termination_gap', '6um'),
            )
            OpenToGround(design, name, options=opt)

    # Phase 5: Create routing segments (TQ_seg_*, TQ_prime_seg_*)
    print("Creating routing segments...")
    for name, opts in params.items():
        if ('_seg_' in name and 'pin_inputs' in opts):
            pin_inputs = opts['pin_inputs']
            lead_opts = opts.get('lead', {})
            lead = Dict()
            if lead_opts:
                lead.start_straight = lead_opts.get('start_straight', '0mm')
                lead.end_straight = lead_opts.get('end_straight', '0mm')

            opt = Dict(
                chip=opts.get('chip', 'main'),
                pin_inputs=Dict(
                    start_pin=Dict(
                        component=pin_inputs['start_pin']['component'],
                        pin=pin_inputs['start_pin']['pin']
                    ),
                    end_pin=Dict(
                        component=pin_inputs['end_pin']['component'],
                        pin=pin_inputs['end_pin']['pin']
                    )
                ),
                lead=lead,
                trace_width='cpw_width',
                trace_gap='cpw_gap',
                fillet='0',
                step_size=opts.get('step_size', '0.25mm'),
            )
            try:
                RoutePathfinder(design, name, options=opt)
            except Exception as e:
                print(f"  Warning: Could not create route {name}: {e}")

    # Phase 6: Create meander resonators (meanderQ1-Q10, meanderR1-R8)
    print("Creating meander resonators...")
    for name, opts in params.items():
        if name.startswith('meander'):
            pin_inputs = opts.get('pin_inputs', {})
            if not pin_inputs:
                continue
            lead_opts = opts.get('lead', {})
            meander_opts = opts.get('meander', {})

            opt = Dict(
                chip=opts.get('chip', 'main'),
                pin_inputs=Dict(
                    start_pin=Dict(
                        component=pin_inputs['start_pin']['component'],
                        pin=pin_inputs['start_pin']['pin']
                    ),
                    end_pin=Dict(
                        component=pin_inputs['end_pin']['component'],
                        pin=pin_inputs['end_pin']['pin']
                    )
                ),
                total_length=str(opts.get('total_length', '4mm')) + 'mm' if isinstance(opts.get('total_length'), (int, float)) else opts.get('total_length', '4mm'),
                fillet=str(opts.get('fillet', 0.049)) + 'mm' if isinstance(opts.get('fillet'), (int, float)) else opts.get('fillet', '0.049mm'),
                trace_width='cpw_width',
                trace_gap='cpw_gap',
                lead=Dict(
                    start_straight=lead_opts.get('start_straight', '100um'),
                    end_straight=lead_opts.get('end_straight', '0mm'),
                ),
                meander=Dict(
                    spacing=str(meander_opts.get('spacing', 0.1)) + 'mm' if isinstance(meander_opts.get('spacing'), (int, float)) else meander_opts.get('spacing', '0.1mm'),
                ),
            )
            try:
                RouteMeander(design, name, options=opt)
            except Exception as e:
                print(f"  Warning: Could not create meander {name}: {e}")

    # Remove ALL components that have issues
    print("\nCleaning up components with build errors...")
    all_comp_names = list(design.components.keys())
    keep_count = 0
    remove_count = 0
    for comp_name in all_comp_names:
        comp = design.components[comp_name]
        # Check if this component has any geometry data
        has_geom = False
        try:
            for table_type in ['poly', 'path', 'junction']:
                table = comp.qgeometry_table(table_type)
                if table is not None and len(table) > 0:
                    has_geom = True
                    break
        except:
            pass
        if not has_geom:
            try:
                design.delete_component(comp_name)
                remove_count += 1
            except:
                pass
        else:
            keep_count += 1
    print(f"  Kept {keep_count} components, removed {remove_count}")

    # Use direct gdspy export to avoid the complex fabricate pipeline
    print("\nExporting to GDS using direct gdspy...")
    import gdspy
    output_dir = r'E:\work\1bit_test\1bit_test\output'
    os.makedirs(output_dir, exist_ok=True)
    gds_path = os.path.join(output_dir, '1bit_V2_01redo2.gds')

    # Get all polygons and paths from design
    lib = gdspy.GdsLibrary()
    top_cell = lib.new_cell('TOP')

    # Export qgeometries
    all_tables = design.qgeometry
    for table_type in ['poly', 'path', 'junction']:
        try:
            table = all_tables.tables.get(table_type)
            if table is not None and len(table) > 0:
                for idx, row in table.iterrows():
                    geom = row.get('geometry')
                    layer = int(row.get('layer', 1))
                    if geom is None:
                        continue
                    try:
                        if hasattr(geom, 'exterior'):
                            # Polygon
                            coords = list(geom.exterior.coords)
                            if len(coords) > 2:
                                poly = gdspy.Polygon(
                                    [(c[0]*1e3, c[1]*1e3) for c in coords],
                                    layer=layer
                                )
                                top_cell.add(poly)
                            # Add holes
                            for interior in geom.interiors:
                                hole_coords = list(interior.coords)
                                if len(hole_coords) > 2:
                                    hole = gdspy.Polygon(
                                        [(c[0]*1e3, c[1]*1e3) for c in hole_coords],
                                        layer=layer
                                    )
                                    top_cell.add(hole)
                        elif hasattr(geom, 'coords'):
                            # LineString -> buffer to polygon
                            coords = list(geom.coords)
                            if len(coords) >= 2:
                                width = float(row.get('width', 0.01))
                                # Use shapely buffer to convert line to polygon
                                try:
                                    buffered = geom.buffer(width / 2, cap_style=2, join_style=2)
                                    if hasattr(buffered, 'exterior'):
                                        bcoords = list(buffered.exterior.coords)
                                        if len(bcoords) > 2:
                                            poly = gdspy.Polygon(
                                                [(c[0]*1e3, c[1]*1e3) for c in bcoords],
                                                layer=layer
                                            )
                                            top_cell.add(poly)
                                except:
                                    pass
                        elif hasattr(geom, 'geoms'):
                            # MultiPolygon or MultiLineString
                            for sub_geom in geom.geoms:
                                if hasattr(sub_geom, 'exterior'):
                                    coords = list(sub_geom.exterior.coords)
                                    if len(coords) > 2:
                                        poly = gdspy.Polygon(
                                            [(c[0]*1e3, c[1]*1e3) for c in coords],
                                            layer=layer
                                        )
                                        top_cell.add(poly)
                    except Exception as ge:
                        pass
        except Exception as te:
            print(f"  Warning processing table {table_type}: {te}")

    lib.write_gds(gds_path)
    print(f"GDS exported to: {gds_path}")
    print(f"Total polygons in cell: {len(top_cell.polygons)}")
    print(f"Total paths in cell: {len(top_cell.paths)}")

    # Also copy to EDA-Q output for GUI loading
    import shutil
    eda_q_gds = r'E:\work\EDA-Q-main\output\1bit_V2_01.gds'
    os.makedirs(os.path.dirname(eda_q_gds), exist_ok=True)
    shutil.copy2(gds_path, eda_q_gds)
    print(f"GDS also copied to: {eda_q_gds}")

    return gds_path

if __name__ == '__main__':
    gds_path = main()
    print(f"\nDone! GDS file at: {gds_path}")
