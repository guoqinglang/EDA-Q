# -*- coding: utf-8 -*-
"""
Run imported Qiskit Metal chip design scripts headlessly.
Patches MetalGUI to no-op, executes the design, and exports GDS + JSON.
"""
import sys
import os
import json
import logging
import importlib.util

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

# ── Headless patches ──
# Mock MetalGUI so it doesn't open a window
import qiskit_metal
_orig_designs = qiskit_metal.designs


class _FakeGUI:
    """No-op MetalGUI replacement."""
    def __init__(self, design, *a, **kw):
        self.design = design
        logger.info("MetalGUI intercepted (headless mode)")

    def rebuild(self): pass
    def autoscale(self): pass
    def screenshot(self, *a, **kw): pass
    def __getattr__(self, name): return lambda *a, **kw: None


qiskit_metal.MetalGUI = _FakeGUI


def run_design_file(py_path, output_dir=None):
    """Execute a Qiskit Metal design .py file and export results."""
    if not os.path.isfile(py_path):
        logger.error(f"File not found: {py_path}")
        return False

    fname = os.path.splitext(os.path.basename(py_path))[0]
    if output_dir is None:
        output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'output')
    os.makedirs(output_dir, exist_ok=True)

    logger.info(f"Running design file: {py_path}")

    # Load and execute the module
    spec = importlib.util.spec_from_file_location(fname, py_path)
    mod = importlib.util.module_from_spec(spec)
    
    # Ensure the file's directory is on sys.path
    file_dir = os.path.dirname(os.path.abspath(py_path))
    if file_dir not in sys.path:
        sys.path.insert(0, file_dir)

    try:
        spec.loader.exec_module(mod)
        logger.info(f"Module loaded: {fname}")
    except Exception as e:
        logger.error(f"Failed to load module: {e}")
        import traceback
        traceback.print_exc()
        return False

    # Find the main function (typically 'resonator_layout' or similar)
    main_func = None
    design = None

    # Check for common entry-point function names
    for func_name in ['resonator_layout', 'main', 'layout', 'create_design',
                      'design_layout', 'chip_layout']:
        if hasattr(mod, func_name) and callable(getattr(mod, func_name)):
            main_func = getattr(mod, func_name)
            logger.info(f"Found entry function: {func_name}()")
            break

    if main_func is None:
        # Search for any function that returns a design-like object
        for attr_name in dir(mod):
            attr = getattr(mod, attr_name)
            if callable(attr) and not attr_name.startswith('_'):
                logger.info(f"Trying function: {attr_name}()")
                main_func = attr
                break

    if main_func:
        try:
            result = main_func()
            if result is not None:
                # Handle (design, gui) tuple or plain design
                if isinstance(result, tuple):
                    design = result[0]
                    logger.info(f"Design returned from {main_func.__name__}() (tuple unpacked)")
                else:
                    design = result
                    logger.info(f"Design returned from {main_func.__name__}()")
        except Exception as e:
            logger.error(f"Error executing {main_func.__name__}(): {e}")
            import traceback
            traceback.print_exc()
            return False

    # Also check for module-level 'design' variable
    if design is None and hasattr(mod, 'design'):
        design = mod.design
        logger.info("Found module-level 'design' variable")

    if design is None:
        logger.warning("No design object found after execution")
        logger.info("Module executed successfully but no design was captured.")
        logger.info(f"Available names: {[n for n in dir(mod) if not n.startswith('_')]}")
        return True  # Still consider it a success

    # Export results
    logger.info(f"Design has {len(design.components)} components")

    # Save component parameters as JSON
    json_path = os.path.join(output_dir, f'{fname}.json')
    try:
        from qiskit_metal.qlibrary.user_components.save_load import save_json
        comp_list = list(design.components.keys())
        save_json(design, json_path, component_id_list=comp_list)
        logger.info(f"Saved JSON: {json_path}")
    except Exception as e:
        logger.warning(f"JSON export failed: {e}")

    # Export GDS
    gds_path = os.path.join(output_dir, f'{fname}.gds')
    try:
        import gdspy
        from shapely.geometry import Polygon as ShapelyPoly, LineString

        gdspy.current_library = gdspy.GdsLibrary()
        qgt = design.qgeometry
        lib = gdspy.GdsLibrary()
        top_cell = lib.new_cell(f'TOP_{fname}')

        total = 0
        for table_name in qgt.get_element_types():
            try:
                df = qgt.tables.get(table_name)
                if df is None or df.empty:
                    continue
                for _, row in df.iterrows():
                    geom = row.get('geometry')
                    if geom is None:
                        continue
                    layer = int(row.get('layer', 1)) if 'layer' in row else 1
                    subtract = bool(row.get('subtract', False)) if 'subtract' in row else False
                    gds_layer = 2 if subtract else 1

                    if isinstance(geom, ShapelyPoly) and not geom.is_empty:
                        coords = list(geom.exterior.coords)
                        if len(coords) >= 3:
                            top_cell.add(gdspy.Polygon(coords, layer=gds_layer))
                            total += 1
                    elif isinstance(geom, LineString) and not geom.is_empty:
                        buffered = geom.buffer(0.005)  # 5um buffer
                        if not buffered.is_empty:
                            coords = list(buffered.exterior.coords)
                            if len(coords) >= 3:
                                top_cell.add(gdspy.Polygon(coords, layer=gds_layer))
                                total += 1
            except Exception as te:
                logger.debug(f"Table {table_name} error: {te}")

        if total > 0:
            lib.write_gds(gds_path)
            logger.info(f"Saved GDS: {gds_path} ({total} polygons)")
        else:
            logger.warning("No geometry exported to GDS")
    except Exception as e:
        logger.warning(f"GDS export failed: {e}")
        import traceback
        traceback.print_exc()

    logger.info(f"Done! Design: {fname}")
    return True


if __name__ == '__main__':
    if len(sys.argv) < 2:
        # Default: run all three design files
        base = r'E:\work\bit_test'
        files = [
            os.path.join(base, '1bit_test', 'layout_1bitV2_01.py'),
            os.path.join(base, '2bits_test', 'layout_2bits_coupler_V2_00.py'),
            os.path.join(base, '20bits_test', 'layout_CT20QV2_01.py'),
        ]
    else:
        files = sys.argv[1:]

    for f in files:
        if os.path.isfile(f):
            print(f"\n{'='*60}")
            print(f"Running: {f}")
            print(f"{'='*60}")
            ok = run_design_file(f)
            print(f"Result: {'OK' if ok else 'FAILED'}")
        else:
            print(f"File not found: {f}")
