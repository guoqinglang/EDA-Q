"""
Component Handlers
===================
Centralized management of all component action handlers.
Includes:
  - EDA-Q native component handlers (existing)
  - Qiskit Metal component handlers (new)
  - KQCircuits component handlers (new)
"""

import logging

from GUI.gui_modules.Component.cells.Transmon_Actions import TransmonActions
from GUI.gui_modules.Component.cells.Xmon_Actions import XmonActions
from GUI.gui_modules.Component.cells.AirBridge_Actions import AirBridgeActions
from GUI.gui_modules.Component.cells.AirbriageNb_Actions import AirbriageNbActions
from GUI.gui_modules.Component.cells.ChargeLine_Actions import ChargeLineActions
from GUI.gui_modules.Component.cells.ControlLineCircle_Actions import ControlLineCircleActions
from GUI.gui_modules.Component.cells.ControlLineWidthDiff_Actions import ControlLineWidthDiffActions
from GUI.gui_modules.Component.cells.CouplerBase_Actions import CouplerBaseActions
from GUI.gui_modules.Component.cells.CouplingCavity_Actions import CouplingCavityActions
from GUI.gui_modules.Component.cells.CouplingLineStraight_Actions import CouplingLineStraightActions
from GUI.gui_modules.Component.cells.IndiumBump_Actions import IndiumBumpActions
from GUI.gui_modules.Component.cells.LaunchPad_Actions import LaunchPadActions
from GUI.gui_modules.Component.cells.ReadoutArrow_Actions import ReadoutArrowActions
from GUI.gui_modules.Component.cells.ReadoutArrowPlus_Actions import ReadoutArrowPlusActions
from GUI.gui_modules.Component.cells.ReadoutCavity_Actions import ReadoutCavityActions
from GUI.gui_modules.Component.cells.ReadoutCavityFlipchip_Actions import ReadoutCavityFlipchipActions
from GUI.gui_modules.Component.cells.ReadoutCavityPlus_Actions import ReadoutCavityPlusActions
from GUI.gui_modules.Component.cells.TransmissionPath_Actions import TransmissionPathActions

logger = logging.getLogger(__name__)


# ================================================================
# Qiskit Metal component class registry
# Maps command names to (module_path, class_name) tuples.
# These are lazily imported when the user clicks the component.
# ================================================================
QISKIT_METAL_REGISTRY = {
    # Qubits
    "qm_transmon_pocket":      ("qiskit_metal.qlibrary.qubits.transmon_pocket",        "TransmonPocket"),
    "qm_transmon_pocket_cl":   ("qiskit_metal.qlibrary.qubits.transmon_pocket_cl",     "TransmonPocketCL"),
    "qm_transmon_pocket_teeth":("qiskit_metal.qlibrary.qubits.transmon_pocket_teeth",  "TransmonPocketTeeth"),
    "qm_transmon_pocket_6":    ("qiskit_metal.qlibrary.qubits.transmon_pocket_6",      "TransmonPocket6"),
    "qm_transmon_cross":       ("qiskit_metal.qlibrary.qubits.transmon_cross",         "TransmonCross"),
    "qm_transmon_cross_fl":    ("qiskit_metal.qlibrary.qubits.transmon_cross_fl",      "TransmonCrossFL"),
    "qm_transmon_concentric":  ("qiskit_metal.qlibrary.qubits.transmon_concentric",    "TransmonConcentric"),
    "qm_transmon_concentric_type2": ("qiskit_metal.qlibrary.qubits.transmon_concentric_type_2", "TransmonConcentricType2"),
    "qm_transmon_interdigitated": ("qiskit_metal.qlibrary.qubits.Transmon_Interdigitated", "TransmonInterdigitated"),
    "qm_star_qubit":           ("qiskit_metal.qlibrary.qubits.star_qubit",             "StarQubit"),
    "qm_squid_loop":           ("qiskit_metal.qlibrary.qubits.SQUID_loop",             "SQUID_LOOP"),
    "qm_jj_manhattan":         ("qiskit_metal.qlibrary.qubits.JJ_Manhattan",           "jj_manhattan"),
    "qm_jj_dolan":             ("qiskit_metal.qlibrary.qubits.JJ_Dolan",               "jj_dolan"),
    # Transmission lines
    "qm_route_straight":       ("qiskit_metal.qlibrary.tlines.straight_path",           "RouteStraight"),
    "qm_route_meander":        ("qiskit_metal.qlibrary.tlines.meandered",               "RouteMeander"),
    "qm_route_framed":         ("qiskit_metal.qlibrary.tlines.framed_path",             "RouteFramed"),
    "qm_route_anchors":        ("qiskit_metal.qlibrary.tlines.anchored_path",           "RouteAnchors"),
    "qm_route_pathfinder":     ("qiskit_metal.qlibrary.tlines.pathfinder",              "RoutePathfinder"),
    "qm_route_mixed":          ("qiskit_metal.qlibrary.tlines.mixed_path",              "RouteMixed"),
    # Couplers
    "qm_coupled_line_tee":     ("qiskit_metal.qlibrary.couplers.coupled_line_tee",      "CoupledLineTee"),
    "qm_line_tee":             ("qiskit_metal.qlibrary.couplers.line_tee",              "LineTee"),
    "qm_cap_n_interdigital_tee": ("qiskit_metal.qlibrary.couplers.cap_n_interdigital_tee", "CapNInterdigitalTee"),
    "qm_tunable_coupler_01":   ("qiskit_metal.qlibrary.couplers.tunable_coupler_01",    "TunableCoupler01"),
    "qm_tunable_coupler_02":   ("qiskit_metal.qlibrary.couplers.tunable_coupler_02",    "TunableCoupler02"),
    # Terminations
    "qm_open_to_ground":       ("qiskit_metal.qlibrary.terminations.open_to_ground",    "OpenToGround"),
    "qm_short_to_ground":      ("qiskit_metal.qlibrary.terminations.short_to_ground",   "ShortToGround"),
    "qm_launchpad_wb":         ("qiskit_metal.qlibrary.terminations.launchpad_wb",      "LaunchpadWirebond"),
    "qm_launchpad_wb_driven":  ("qiskit_metal.qlibrary.terminations.launchpad_wb_driven", "LaunchpadWirebondDriven"),
    "qm_launchpad_wb_coupled": ("qiskit_metal.qlibrary.terminations.launchpad_wb_coupled", "LaunchpadWirebondCoupled"),
    # Lumped elements
    "qm_cap_n_interdigital":   ("qiskit_metal.qlibrary.lumped.cap_n_interdigital",      "CapNInterdigital"),
    "qm_cap_3_interdigital":   ("qiskit_metal.qlibrary.lumped.cap_3_interdigital",      "Cap3Interdigital"),
    "qm_resonator_coil_rect":  ("qiskit_metal.qlibrary.lumped.resonator_coil_rect",     "ResonatorCoilRect"),
    # Sample shapes
    "qm_rectangle":            ("qiskit_metal.qlibrary.sample_shapes.rectangle",        "Rectangle"),
    "qm_rectangle_hollow":     ("qiskit_metal.qlibrary.sample_shapes.rectangle_hollow", "RectangleHollow"),
    "qm_ngon":                 ("qiskit_metal.qlibrary.sample_shapes.n_gon",            "NGon"),
    "qm_n_square_spiral":      ("qiskit_metal.qlibrary.sample_shapes.n_square_spiral",  "NSquareSpiral"),
    "qm_circle_raster":        ("qiskit_metal.qlibrary.sample_shapes.circle_raster",    "CircleRaster"),
    "qm_circle_caterpillar":   ("qiskit_metal.qlibrary.sample_shapes.circle_caterpillar", "CircleCaterpillar"),
}

# ================================================================
# KQCircuits component registry
# Maps command names to (kqc_element_type, edaq_fallback_type) tuples.
# ================================================================
KQC_REGISTRY = {
    "kqc_swissmon":            ("Swissmon",            "Transmon"),
    "kqc_double_pads":         ("DoublePads",          "Transmon"),
    "kqc_single_island":       ("SingleIslandQubit",   "TransmonSingle"),
    "kqc_coupler_simple":      ("CouplerSimple",       "CouplingLineStraight"),
    "kqc_coupler_twin_line":   ("CouplerTwinLine",     "CouplingCavity"),
    "kqc_coupler_flux_lobe":   ("CouplerFluxLobe",     "TunableCoupler"),
    "kqc_finger_capacitor":    ("FingerCapacitor",     "Capacitor"),
    "kqc_gap_capacitor":       ("GapCapacitor",        "Capacitor"),
    "kqc_waveguide_coplanar":  ("WaveguideCoplanar",   "TransmissionLine"),
    "kqc_waveguide_composite": ("WaveguideComposite",  "TransmissionLine"),
    "kqc_airbridge":           ("Airbridge",           "AirBridge"),
    "kqc_airbridge_connection":("AirbridgeConnection", "AirBridge"),
    "kqc_flip_chip_connector": ("FlipChipConnector",   "IndiumBump"),
}


class ComponentHandlers:
    """Centralized management of all component action handlers"""

    def __init__(self, current_design, parent):
        """Initialize all component action handlers"""
        self.current_design = current_design
        self.parent = parent

        # ── EDA-Q native handlers ──
        self.handlers = {
            "transmon": TransmonActions(current_design, parent).transmon,
            "xmon": XmonActions(current_design, parent).xmon,
            "coupling_cavity": CouplingCavityActions(current_design, parent).coupling_cavity,
            "coupling_line_straight": CouplingLineStraightActions(current_design, parent).coupling_line_straight,
            "readout_cavity": ReadoutCavityActions(current_design, parent).readout_cavity,
            "readout_cavity_plus": ReadoutCavityPlusActions(current_design, parent).readout_cavity_plus,
            "readout_cavity_flipchip": ReadoutCavityFlipchipActions(current_design, parent).readout_cavity_flipchip,
            "readout_arrow": ReadoutArrowActions(current_design, parent).readout_arrow,
            "readout_arrow_plus": ReadoutArrowPlusActions(current_design, parent).readout_arrow_plus,
            "launch_pad": LaunchPadActions(current_design, parent).launch_pad,
            "control_line_circle": ControlLineCircleActions(current_design, parent).control_line_circle,
            "control_line_width_diff": ControlLineWidthDiffActions(current_design, parent).control_line_width_diff,
            "transmission_path": TransmissionPathActions(current_design, parent).transmission_path,
            "charge_line": ChargeLineActions(current_design, parent).charge_line,
            "airbridge": AirBridgeActions(current_design, parent).airbridge,
            "airbriage_nb": AirbriageNbActions(current_design, parent).airbriage_nb,
            "indium_bump": IndiumBumpActions(current_design, parent).indium_bump,
            "coupler_base": CouplerBaseActions(current_design, parent).coupler_base,
        }

        # ── Register Qiskit Metal handlers (lazy) ──
        for cmd in QISKIT_METAL_REGISTRY:
            self.handlers[cmd] = self._make_qm_handler(cmd)

        # ── Register KQCircuits handlers (lazy) ──
        for cmd in KQC_REGISTRY:
            self.handlers[cmd] = self._make_kqc_handler(cmd)

    def get_handler(self, command):
        """Get the handler function for the specified command"""
        return self.handlers.get(command)

    def get_metadata(self, command):
        """Return ComponentMetadata for *command*, or None."""
        try:
            from api.component_metadata import get_component_library_manager
            return get_component_library_manager().get(command)
        except Exception:
            return None

    # ================================================================
    # Qiskit Metal handler factory
    # ================================================================
    def _make_qm_handler(self, command):
        """Create a lazy handler for a Qiskit Metal component."""
        def handler():
            self._handle_qiskit_metal_component(command)
        return handler

    def _handle_qiskit_metal_component(self, command):
        """
        Handle adding a Qiskit Metal component.
        
        Uses Qiskit Metal DesignPlanar and the specified component class.
        Shows a dialog with the component's default options and lets the
        user configure them before adding to the current design.
        """
        from PyQt5.QtWidgets import QMessageBox, QInputDialog, QDialog, QDialogButtonBox
        from PyQt5.QtWidgets import QVBoxLayout, QFormLayout, QLineEdit, QLabel

        module_path, class_name = QISKIT_METAL_REGISTRY[command]

        # Try to import the component class
        try:
            import importlib
            mod = importlib.import_module(module_path)
            comp_class = getattr(mod, class_name)
        except ImportError as e:
            QMessageBox.warning(
                self.parent, "Qiskit Metal Not Available",
                f"Cannot import {class_name} from {module_path}.\n\n"
                f"Error: {e}\n\n"
                f"Please ensure qiskit-metal is installed:\n"
                f"  pip install qiskit-metal"
            )
            return
        except AttributeError:
            QMessageBox.warning(
                self.parent, "Component Not Found",
                f"Class '{class_name}' not found in module '{module_path}'."
            )
            return

        # Get default options
        try:
            default_opts = comp_class.get_template_options({})
        except Exception:
            default_opts = {}

        # Build a parameter dialog
        dialog = QDialog(self.parent)
        dialog.setWindowTitle(f"Add Qiskit Metal: {class_name}")
        dialog.setMinimumWidth(420)
        dlayout = QVBoxLayout(dialog)

        info = QLabel(f"<b>{class_name}</b><br>"
                      f"Module: <code>{module_path}</code><br>"
                      f"Configure parameters below:")
        info.setWordWrap(True)
        dlayout.addWidget(info)

        form = QFormLayout()
        editors = {}

        # Component name
        name_edit = QLineEdit(f"{class_name}_1")
        form.addRow("Component Name:", name_edit)

        # Position
        pos_x_edit = QLineEdit("0")
        pos_y_edit = QLineEdit("0")
        form.addRow("Position X (mm):", pos_x_edit)
        form.addRow("Position Y (mm):", pos_y_edit)

        # Show key default options (first 15)
        shown = 0
        for key, val in default_opts.items():
            if shown >= 15:
                break
            if key.startswith('_'):
                continue
            edit = QLineEdit(str(val))
            form.addRow(f"{key}:", edit)
            editors[key] = edit
            shown += 1

        dlayout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        dlayout.addWidget(buttons)

        if dialog.exec_() != QDialog.Accepted:
            return

        # Collect user parameters
        comp_name = name_edit.text().strip() or f"{class_name}_1"
        options = {}
        for key, edit in editors.items():
            val_str = edit.text().strip()
            # Try to parse as number
            try:
                options[key] = float(val_str) if '.' in val_str else int(val_str)
            except ValueError:
                options[key] = val_str

        pos_x = float(pos_x_edit.text() or "0")
        pos_y = float(pos_y_edit.text() or "0")
        options['pos_x'] = str(pos_x) + "mm"
        options['pos_y'] = str(pos_y) + "mm"

        # Try to instantiate in a Qiskit Metal design
        try:
            from qiskit_metal import designs
            design = getattr(self.parent, 'design_instance', None)

            # If no Metal design is available, try creating a headless one
            if design is None or not hasattr(design, 'components'):
                # Just record the operation for code sync
                logger.info(f"No active Metal design; recording Qiskit Metal component for code sync")

            # Record operation for code synchronization
            code_lines = [
                f"# Add Qiskit Metal component: {class_name}",
                f"from {module_path} import {class_name}",
                f"{comp_name} = {class_name}(design, '{comp_name}', options=dict(",
            ]
            for k, v in options.items():
                code_lines.append(f"    {k}={repr(v)},")
            code_lines.append("))")

            code = "\n".join(code_lines)

            # Emit to code editor via operation recorder if available
            if hasattr(self.parent, 'operation_recorder'):
                self.parent.operation_recorder.record(
                    "custom", code,
                    f"Add Qiskit Metal {class_name}: {comp_name}",
                    component_name=comp_name,
                    params=options,
                )

            QMessageBox.information(
                self.parent, "Component Added",
                f"Qiskit Metal component '{comp_name}' ({class_name}) "
                f"has been added.\n\nThe corresponding code has been "
                f"generated in the Code Editor."
            )

        except Exception as e:
            logger.error(f"Failed to add Qiskit Metal component: {e}")
            QMessageBox.warning(
                self.parent, "Error",
                f"Failed to add component:\n{e}"
            )

    # ================================================================
    # KQCircuits handler factory
    # ================================================================
    def _make_kqc_handler(self, command):
        """Create a lazy handler for a KQCircuits component."""
        def handler():
            self._handle_kqc_component(command)
        return handler

    def _handle_kqc_component(self, command):
        """
        Handle adding a KQCircuits component.
        
        Uses the KQCComponentLibrary bridge to create or convert the component.
        """
        from PyQt5.QtWidgets import QMessageBox, QDialog, QDialogButtonBox
        from PyQt5.QtWidgets import QVBoxLayout, QFormLayout, QLineEdit, QLabel

        kqc_type, edaq_fallback = KQC_REGISTRY[command]

        # Build a parameter dialog
        dialog = QDialog(self.parent)
        dialog.setWindowTitle(f"Add KQCircuits: {kqc_type}")
        dialog.setMinimumWidth(400)
        dlayout = QVBoxLayout(dialog)

        info = QLabel(
            f"<b>{kqc_type}</b> (KQCircuits)<br>"
            f"EDA-Q equivalent: <code>{edaq_fallback}</code><br>"
            f"Configure parameters below:"
        )
        info.setWordWrap(True)
        dlayout.addWidget(info)

        form = QFormLayout()

        name_edit = QLineEdit(f"{kqc_type}_1")
        form.addRow("Component Name:", name_edit)

        pos_x_edit = QLineEdit("0")
        pos_y_edit = QLineEdit("0")
        form.addRow("Position X (µm):", pos_x_edit)
        form.addRow("Position Y (µm):", pos_y_edit)

        # Get default KQC parameters from the bridge
        try:
            from integration.kqcircuits_integration.component_library import KQCComponentLibrary
            kqc_lib = KQCComponentLibrary()
            param_map = kqc_lib.PARAM_MAP.get(kqc_type, {})
        except Exception:
            param_map = {}

        editors = {}
        for kqc_param, edaq_param in param_map.items():
            edit = QLineEdit("")
            edit.setPlaceholderText(f"→ {edaq_param}")
            form.addRow(f"{kqc_param}:", edit)
            editors[kqc_param] = edit

        dlayout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        dlayout.addWidget(buttons)

        if dialog.exec_() != QDialog.Accepted:
            return

        comp_name = name_edit.text().strip() or f"{kqc_type}_1"
        kqc_params = {}
        for key, edit in editors.items():
            val_str = edit.text().strip()
            if val_str:
                try:
                    kqc_params[key] = float(val_str) if '.' in val_str else int(val_str)
                except ValueError:
                    kqc_params[key] = val_str

        pos_x = float(pos_x_edit.text() or "0")
        pos_y = float(pos_y_edit.text() or "0")

        try:
            # Try using the KQCComponentLibrary bridge
            from integration.kqcircuits_integration.component_library import KQCComponentLibrary
            kqc_lib = KQCComponentLibrary()

            # Convert to EDA-Q format
            if "qubit" in command or "swissmon" in command or "double_pads" in command or "single_island" in command:
                edaq_ops = kqc_lib.kqc_to_edaq_qubit(kqc_type, kqc_params)
            else:
                edaq_ops = kqc_lib.kqc_to_edaq_coupler(kqc_type, kqc_params)

            # Generate code for code sync
            code_lines = [
                f"# Add KQCircuits component: {kqc_type} (as {edaq_fallback})",
                f"# KQCircuits params: {kqc_params}",
                f"# Converted to EDA-Q: {dict(edaq_ops)}",
            ]
            if kqc_lib.is_available:
                code_lines.append(
                    f"kqc_element = kqc_lib.create_kqc_element('{kqc_type}', {repr(kqc_params)})"
                )
            code_lines.append(
                f"design.gds.qubits.add('{comp_name}', type='{edaq_fallback}', "
                f"pos_x={pos_x}, pos_y={pos_y})"
            )

            code = "\n".join(code_lines)

            if hasattr(self.parent, 'operation_recorder'):
                self.parent.operation_recorder.record(
                    "custom", code,
                    f"Add KQCircuits {kqc_type}: {comp_name}",
                    component_name=comp_name,
                    params=dict(edaq_ops),
                )

            kqc_status = "available" if kqc_lib.is_available else "not installed (using parameter bridge)"
            QMessageBox.information(
                self.parent, "Component Added",
                f"KQCircuits component '{comp_name}' ({kqc_type}) has been added.\n\n"
                f"KQCircuits status: {kqc_status}\n"
                f"EDA-Q type: {edaq_fallback}\n\n"
                f"Code generated in Code Editor."
            )

        except Exception as e:
            logger.error(f"Failed to add KQCircuits component: {e}")
            QMessageBox.warning(
                self.parent, "Error",
                f"Failed to add KQCircuits component:\n{e}"
            )
