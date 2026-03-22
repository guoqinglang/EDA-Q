# -*- coding: utf-8 -*-
"""
Built-in layout templates for common quantum chip architectures.
"""

import math
from typing import Dict, Any

from api.templates.base_template import (
    QDALayoutTemplate, TemplateSchema, TemplateParameter,
)


class SingleQubitTemplate(QDALayoutTemplate):
    """Single-qubit chip: one Transmon + readout + XY/Z control + launchpads."""

    def get_schema(self) -> TemplateSchema:
        return TemplateSchema(
            template_id="single_qubit_v1",
            display_name="Single Qubit Chip",
            description="One Transmon qubit with readout resonator, XY/Z control lines, and 6 launchpads",
            category="basic",
            parameters=[
                TemplateParameter("chip_width",  "float", 8000,  4000, 20000, "um", "Chip width"),
                TemplateParameter("chip_height", "float", 8000,  4000, 20000, "um", "Chip height"),
                TemplateParameter("qubit_type",  "choice", "Transmon", choices=["Transmon", "Xmon"], description="Qubit type"),
                TemplateParameter("readout_freq","float", 6.5,   4.0,  10.0,  "GHz", "Readout resonator frequency"),
                TemplateParameter("num_pads",    "int",   6,     4,    12,    None,  "Number of launchpads"),
            ],
        )

    def build(self, design, params: Dict[str, Any]) -> None:
        _apply_chip_size(design, params)
        try:
            design.gds.qubits.add("Q0", type=params.get("qubit_type", "Transmon"),
                                  pos_x=0, pos_y=0)
        except Exception:
            pass
        try:
            design.gds.resonators.add("R0", qubit="Q0",
                                      frequency=params.get("readout_freq", 6.5e9))
        except Exception:
            pass
        for tag in ("XY0", "Z0"):
            try:
                design.gds.control_lines.add(tag, qubit="Q0",
                                             line_type=tag[:2].lower())
            except Exception:
                pass
        for i in range(params.get("num_pads", 6)):
            try:
                design.gds.launchpads.add(f"LP{i}")
            except Exception:
                pass


class LinearChainTemplate(QDALayoutTemplate):
    """Linear chain of qubits with nearest-neighbour coupling."""

    def get_schema(self) -> TemplateSchema:
        return TemplateSchema(
            template_id="linear_chain_v1",
            display_name="Linear Chain",
            description="N qubits in a linear chain with nearest-neighbour couplers",
            category="basic",
            parameters=[
                TemplateParameter("chip_width",  "float", 10000, 4000, 30000, "um"),
                TemplateParameter("chip_height", "float", 10000, 4000, 30000, "um"),
                TemplateParameter("n_qubits",    "int",   4,     2,    20,    None, "Number of qubits"),
                TemplateParameter("spacing",     "float", 1500,  500,  5000,  "um", "Qubit spacing"),
                TemplateParameter("qubit_type",  "choice","Transmon", choices=["Transmon","Xmon"]),
            ],
        )

    def build(self, design, params: Dict[str, Any]) -> None:
        _apply_chip_size(design, params)
        n = params.get("n_qubits", 4)
        sp = params.get("spacing", 1500)
        qt = params.get("qubit_type", "Transmon")
        for i in range(n):
            px = (i - (n - 1) / 2) * sp
            try:
                design.gds.qubits.add(f"Q{i}", type=qt, pos_x=px, pos_y=0)
            except Exception:
                pass
        for i in range(n - 1):
            try:
                design.gds.couplers.add(f"C{i}_{i+1}",
                                        qubit_a=f"Q{i}", qubit_b=f"Q{i+1}")
            except Exception:
                pass


class TransmonGridTemplate(QDALayoutTemplate):
    """Transmon qubits arranged in a rectangular grid (square lattice)."""

    def get_schema(self) -> TemplateSchema:
        return TemplateSchema(
            template_id="transmon_grid_v1",
            display_name="Transmon Grid",
            description="Rectangular grid of Transmon qubits with nearest-neighbour coupling",
            category="advanced",
            parameters=[
                TemplateParameter("chip_width",  "float", 20000, 8000, 40000, "um"),
                TemplateParameter("chip_height", "float", 20000, 8000, 40000, "um"),
                TemplateParameter("cols",        "int",   4,     2,    10,    None, "Columns"),
                TemplateParameter("rows",        "int",   5,     2,    10,    None, "Rows"),
                TemplateParameter("spacing_x",   "float", 1500,  500,  5000,  "um", "Column spacing"),
                TemplateParameter("spacing_y",   "float", 1500,  500,  5000,  "um", "Row spacing"),
                TemplateParameter("qubit_type",  "choice","Transmon", choices=["Transmon","Xmon"]),
                TemplateParameter("add_readout", "bool",  True,  description="Add readout resonators"),
                TemplateParameter("add_control", "bool",  True,  description="Add XY/Z control lines"),
                TemplateParameter("num_pads",    "int",   48,    8,    96,    None, "Number of launchpads"),
            ],
        )

    def build(self, design, params: Dict[str, Any]) -> None:
        _apply_chip_size(design, params)
        cols = params.get("cols", 4)
        rows = params.get("rows", 5)
        sx = params.get("spacing_x", 1500)
        sy = params.get("spacing_y", 1500)
        qt = params.get("qubit_type", "Transmon")

        n = cols * rows
        # Place qubits
        for r in range(rows):
            for c in range(cols):
                qi = r * cols + c
                px = (c - (cols - 1) / 2) * sx
                py = (r - (rows - 1) / 2) * sy
                try:
                    design.gds.qubits.add(f"Q{qi}", type=qt, pos_x=px, pos_y=py)
                except Exception:
                    pass

        # Nearest-neighbour couplers
        for r in range(rows):
            for c in range(cols):
                qi = r * cols + c
                if c < cols - 1:
                    qj = qi + 1
                    try:
                        design.gds.couplers.add(f"C{qi}_{qj}",
                                                qubit_a=f"Q{qi}", qubit_b=f"Q{qj}")
                    except Exception:
                        pass
                if r < rows - 1:
                    qj = qi + cols
                    try:
                        design.gds.couplers.add(f"C{qi}_{qj}",
                                                qubit_a=f"Q{qi}", qubit_b=f"Q{qj}")
                    except Exception:
                        pass

        # Readout resonators
        if params.get("add_readout", True):
            for i in range(n):
                try:
                    design.gds.resonators.add(f"R{i}", qubit=f"Q{i}")
                except Exception:
                    pass

        # Control lines
        if params.get("add_control", True):
            for i in range(n):
                for tag in (f"XY{i}", f"Z{i}"):
                    try:
                        design.gds.control_lines.add(tag, qubit=f"Q{i}",
                                                     line_type=tag[:2].lower())
                    except Exception:
                        pass

        # Launchpads
        for i in range(params.get("num_pads", 48)):
            try:
                design.gds.launchpads.add(f"LP{i}")
            except Exception:
                pass


class CustomTemplate(QDALayoutTemplate):
    """Fully custom template — user specifies qubit count and lattice type."""

    def get_schema(self) -> TemplateSchema:
        return TemplateSchema(
            template_id="custom_v1",
            display_name="Custom Design",
            description="Flexible template with configurable qubit count and lattice arrangement",
            category="advanced",
            parameters=[
                TemplateParameter("chip_width",  "float", 10000, 4000, 40000, "um"),
                TemplateParameter("chip_height", "float", 10000, 4000, 40000, "um"),
                TemplateParameter("n_qubits",    "int",   4,     1,    200,   None),
                TemplateParameter("lattice",     "choice","square", choices=["square","linear","hexagonal"]),
                TemplateParameter("spacing",     "float", 1500,  500,  5000,  "um"),
                TemplateParameter("qubit_type",  "choice","Transmon", choices=["Transmon","Xmon","Fluxonium"]),
            ],
        )

    def build(self, design, params: Dict[str, Any]) -> None:
        _apply_chip_size(design, params)
        n = params.get("n_qubits", 4)
        sp = params.get("spacing", 1500)
        qt = params.get("qubit_type", "Transmon")
        lattice = params.get("lattice", "square")

        positions = _compute_positions(n, sp, lattice)
        for i, (px, py) in enumerate(positions):
            try:
                design.gds.qubits.add(f"Q{i}", type=qt, pos_x=px, pos_y=py)
            except Exception:
                pass


# ── helpers ──────────────────────────────────────────────────

def _apply_chip_size(design, params: Dict[str, Any]):
    try:
        if hasattr(design, 'gds') and hasattr(design.gds, 'options'):
            design.gds.options.chip_width = params.get("chip_width", 10000)
            design.gds.options.chip_height = params.get("chip_height", 10000)
    except Exception:
        pass


def _compute_positions(n, spacing, lattice):
    """Return list of (x, y) positions for *n* qubits."""
    if lattice == "linear":
        return [((i - (n - 1) / 2) * spacing, 0) for i in range(n)]
    elif lattice == "hexagonal":
        cols = max(1, math.ceil(math.sqrt(n)))
        positions = []
        for idx in range(n):
            row, col = divmod(idx, cols)
            px = (col - (cols - 1) / 2) * spacing
            py = (row - (cols - 1) / 2) * spacing * math.sqrt(3) / 2
            if row % 2 == 1:
                px += spacing / 2
            positions.append((px, py))
        return positions
    else:  # square
        cols = max(1, math.ceil(math.sqrt(n)))
        rows = math.ceil(n / cols)
        positions = []
        for idx in range(n):
            row, col = divmod(idx, cols)
            px = (col - (cols - 1) / 2) * spacing
            py = (row - (rows - 1) / 2) * spacing
            positions.append((px, py))
        return positions


def register_all(registry):
    """Called by TemplateRegistry._load_builtins()."""
    registry.register(SingleQubitTemplate())
    registry.register(LinearChainTemplate())
    registry.register(TransmonGridTemplate())
    registry.register(CustomTemplate())
