"""
Component Library Configuration
================================
Defines all component categories and items displayed in the Component Library panel.
Includes: EDA-Q native components, Qiskit Metal components, and KQCircuits components.
"""

# ================================================================
# EDA-Q Native Components
# ================================================================
EDAQ_CATEGORIES = [
    {
        "name": "Qubit Structures",
        "components": [
            {"name": "Transmon", "command": "transmon"},
            {"name": "Xmon", "command": "xmon"}
        ]
    },
    {
        "name": "Qubit Coupling Structures",
        "components": [
            {"name": "Coupling Cavity", "command": "coupling_cavity"},
            {"name": "Coupling Line Straight", "command": "coupling_line_straight"}
        ]
    },
    {
        "name": "Readout and Measurement Structures",
        "components": [
            {"name": "Readout Cavity", "command": "readout_cavity"},
            {"name": "Readout Cavity Plus", "command": "readout_cavity_plus"},
            {"name": "Readout Cavity Flipchip", "command": "readout_cavity_flipchip"},
            {"name": "Readout Arrow", "command": "readout_arrow"},
            {"name": "Readout Arrow Plus", "command": "readout_arrow_plus"},
            {"name": "Launch Pad", "command": "launch_pad"}
        ]
    },
    {
        "name": "Control Lines and Signal Transmission",
        "components": [
            {"name": "Control Line Circle", "command": "control_line_circle"},
            {"name": "Control Line Width Diff", "command": "control_line_width_diff"},
            {"name": "Transmission Path", "command": "transmission_path"},
            {"name": "Charge Line", "command": "charge_line"}
        ]
    },
    {
        "name": "Packaging and Interconnect",
        "components": [
            {"name": "AirBridge", "command": "airbridge"},
            {"name": "AirbriageNb", "command": "airbriage_nb"},
            {"name": "Indium Bump", "command": "indium_bump"}
        ]
    },
    {
        "name": "Auxiliary Structures",
        "components": [
            {"name": "Coupler Base", "command": "coupler_base"}
        ]
    },
]

# ================================================================
# Qiskit Metal Components
# ================================================================
QISKIT_METAL_CATEGORIES = [
    {
        "name": "◆ Qiskit Metal – Qubits",
        "components": [
            {"name": "TransmonPocket",       "command": "qm_transmon_pocket"},
            {"name": "TransmonPocketCL",     "command": "qm_transmon_pocket_cl"},
            {"name": "TransmonPocketTeeth",  "command": "qm_transmon_pocket_teeth"},
            {"name": "TransmonPocket6",      "command": "qm_transmon_pocket_6"},
            {"name": "TransmonCross",        "command": "qm_transmon_cross"},
            {"name": "TransmonCrossFL",      "command": "qm_transmon_cross_fl"},
            {"name": "TransmonConcentric",   "command": "qm_transmon_concentric"},
            {"name": "TransmonConcentricType2", "command": "qm_transmon_concentric_type2"},
            {"name": "TransmonInterdigitated", "command": "qm_transmon_interdigitated"},
            {"name": "StarQubit",            "command": "qm_star_qubit"},
            {"name": "SQUID Loop",           "command": "qm_squid_loop"},
            {"name": "JJ Manhattan",         "command": "qm_jj_manhattan"},
            {"name": "JJ Dolan",             "command": "qm_jj_dolan"},
        ]
    },
    {
        "name": "◆ Qiskit Metal – Transmission Lines",
        "components": [
            {"name": "RouteStraight",    "command": "qm_route_straight"},
            {"name": "RouteMeander",     "command": "qm_route_meander"},
            {"name": "RouteFramed",      "command": "qm_route_framed"},
            {"name": "RouteAnchors",     "command": "qm_route_anchors"},
            {"name": "RoutePathfinder",  "command": "qm_route_pathfinder"},
            {"name": "RouteMixed",       "command": "qm_route_mixed"},
        ]
    },
    {
        "name": "◆ Qiskit Metal – Couplers",
        "components": [
            {"name": "CoupledLineTee",     "command": "qm_coupled_line_tee"},
            {"name": "LineTee",            "command": "qm_line_tee"},
            {"name": "CapNInterdigitalTee", "command": "qm_cap_n_interdigital_tee"},
            {"name": "TunableCoupler01",   "command": "qm_tunable_coupler_01"},
            {"name": "TunableCoupler02",   "command": "qm_tunable_coupler_02"},
        ]
    },
    {
        "name": "◆ Qiskit Metal – Terminations",
        "components": [
            {"name": "OpenToGround",           "command": "qm_open_to_ground"},
            {"name": "ShortToGround",          "command": "qm_short_to_ground"},
            {"name": "LaunchpadWirebond",      "command": "qm_launchpad_wb"},
            {"name": "LaunchpadWirebondDriven", "command": "qm_launchpad_wb_driven"},
            {"name": "LaunchpadWirebondCoupled", "command": "qm_launchpad_wb_coupled"},
        ]
    },
    {
        "name": "◆ Qiskit Metal – Lumped Elements",
        "components": [
            {"name": "CapNInterdigital",    "command": "qm_cap_n_interdigital"},
            {"name": "Cap3Interdigital",    "command": "qm_cap_3_interdigital"},
            {"name": "ResonatorCoilRect",   "command": "qm_resonator_coil_rect"},
        ]
    },
    {
        "name": "◆ Qiskit Metal – Sample Shapes",
        "components": [
            {"name": "Rectangle",         "command": "qm_rectangle"},
            {"name": "RectangleHollow",   "command": "qm_rectangle_hollow"},
            {"name": "NGon",              "command": "qm_ngon"},
            {"name": "NSquareSpiral",     "command": "qm_n_square_spiral"},
            {"name": "CircleRaster",      "command": "qm_circle_raster"},
            {"name": "CircleCaterpillar", "command": "qm_circle_caterpillar"},
        ]
    },
]

# ================================================================
# KQCircuits Components
# ================================================================
KQC_CATEGORIES = [
    {
        "name": "◇ KQCircuits – Qubits",
        "components": [
            {"name": "Swissmon",            "command": "kqc_swissmon"},
            {"name": "DoublePads",          "command": "kqc_double_pads"},
            {"name": "SingleIslandQubit",   "command": "kqc_single_island"},
        ]
    },
    {
        "name": "◇ KQCircuits – Couplers",
        "components": [
            {"name": "CouplerSimple",     "command": "kqc_coupler_simple"},
            {"name": "CouplerTwinLine",   "command": "kqc_coupler_twin_line"},
            {"name": "CouplerFluxLobe",   "command": "kqc_coupler_flux_lobe"},
        ]
    },
    {
        "name": "◇ KQCircuits – Capacitors & Waveguides",
        "components": [
            {"name": "FingerCapacitor",      "command": "kqc_finger_capacitor"},
            {"name": "GapCapacitor",         "command": "kqc_gap_capacitor"},
            {"name": "WaveguideCoplanar",    "command": "kqc_waveguide_coplanar"},
            {"name": "WaveguideComposite",   "command": "kqc_waveguide_composite"},
        ]
    },
    {
        "name": "◇ KQCircuits – Airbridge & Flip-Chip",
        "components": [
            {"name": "Airbridge",            "command": "kqc_airbridge"},
            {"name": "AirbridgeConnection",  "command": "kqc_airbridge_connection"},
            {"name": "FlipChipConnector",    "command": "kqc_flip_chip_connector"},
        ]
    },
]


# ================================================================
# Aggregated config getter
# ================================================================
DEFAULT_CATEGORIES = EDAQ_CATEGORIES + QISKIT_METAL_CATEGORIES + KQC_CATEGORIES


def get_component_config():
    """Get the full component categories configuration
    (EDA-Q native + Qiskit Metal + KQCircuits)."""
    return DEFAULT_CATEGORIES
