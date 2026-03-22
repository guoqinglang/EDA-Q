# -*- coding: utf-8 -*-
"""
AST-based Python Code Analyzer for Design Scripts
===================================================
Parses Python design scripts into an AST and extracts component-level
bindings: which source-code locations correspond to which design
components (qubits, couplers, resonators, etc.).

This enables the bidirectional sync to:
    - Highlight the code region when a component is selected in the canvas
    - Precisely rewrite only the relevant code when a component is moved / edited
"""

import ast
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


@dataclass
class CodeLocation:
    """Byte-offset and line/col span of a code fragment."""
    start_line: int          # 1-based
    start_col: int           # 0-based
    end_line: int
    end_col: int
    start_offset: int = -1   # byte offset from file start (populated lazily)
    end_offset: int = -1


@dataclass
class ComponentCodeBinding:
    """Associates a design component with the code that creates/configures it."""
    component_name: str              # e.g. "Q0", "C01", "R0"
    component_category: str = ""     # e.g. "qubits", "couplers", "resonators"
    location: Optional[CodeLocation] = None
    parameter_locations: Dict[str, CodeLocation] = field(default_factory=dict)
    raw_source: str = ""             # the exact source text of the statement


class PythonASTAnalyzer:
    """
    Parse a Python design script and extract ComponentCodeBindings.

    Supported patterns:
        design.gds.qubits.add("Q0", type="Transmon", pos_x=0, pos_y=0)
        design.gds.couplers.add("C01", qubit_a="Q0", qubit_b="Q1")
        design.gds.resonators.add("R0", qubit="Q0")
        design.gds.control_lines.add("XY0", ...)
        design.gds.launchpads.add("LP0")
        design.gds.readout_lines.add(...)
        design.topology.options.num_qubits = N
        design.gds.options.chip_width = ...

    Also detects assignment-based patterns:
        Q0 = design.add_qubit("Q0", ...)
    """

    CATEGORY_ALIASES = {
        "qubits": "qubits",
        "couplers": "couplers",
        "coupling_lines": "couplers",
        "resonators": "resonators",
        "readout_lines": "readout",
        "control_lines": "control",
        "launchpads": "launchpads",
    }

    # design.XXX(...) method names that create or configure components
    DESIGN_METHOD_CATEGORY = {
        "add_chip": "chip",
        "add_qubit": "qubits",
        "add_cpl": "couplers",
        "add_resonator": "resonators",
        "add_control_line": "control",
        "add_readout_line": "readout",
        "add_launchpad": "launchpads",
        "generate_qubits_from_topo1": "qubits",
        "generate_coupling_lines_from_topo_and_qubits1": "couplers",
        "generate_topology": "topology",
        "routing": "routing",
    }

    def __init__(self):
        self._source: str = ""
        self._lines: List[str] = []
        self._tree: Optional[ast.Module] = None
        self._bindings: List[ComponentCodeBinding] = []
        self._options_bindings: List[ComponentCodeBinding] = []
        self._errors: List[str] = []

    # ── public API ───────────────────────────────────────────

    def parse(self, source: str) -> bool:
        """Parse *source* and populate bindings.  Returns True on success."""
        self._source = source
        self._lines = source.splitlines(True)
        self._bindings = []
        self._options_bindings = []
        self._errors = []

        try:
            self._tree = ast.parse(source)
        except SyntaxError as exc:
            self._errors.append(f"SyntaxError at line {exc.lineno}: {exc.msg}")
            return False

        self._walk()
        return True

    def find_component_bindings(self) -> List[ComponentCodeBinding]:
        """Return bindings for all detected component add() calls."""
        return list(self._bindings)

    def find_options_bindings(self) -> List[ComponentCodeBinding]:
        """Return bindings for design.gds.options.* assignments."""
        return list(self._options_bindings)

    def get_binding_for(self, component_name: str) -> Optional[ComponentCodeBinding]:
        for b in self._bindings:
            if b.component_name == component_name:
                return b
        return None

    def get_errors(self) -> List[str]:
        return list(self._errors)

    def get_line_range(self, component_name: str) -> Optional[Tuple[int, int]]:
        """Return (start_line, end_line) for a component, or None."""
        b = self.get_binding_for(component_name)
        if b and b.location:
            return (b.location.start_line, b.location.end_line)
        return None

    # ── AST walking ──────────────────────────────────────────

    def _walk(self):
        if self._tree is None:
            return
        for node in ast.walk(self._tree):
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                self._analyze_call_statement(node, node.value)
            elif isinstance(node, ast.Assign):
                self._analyze_assignment(node)

    def _analyze_call_statement(self, stmt_node, call_node: ast.Call):
        """
        Detect component-creating calls.  Supported forms:
            design.gds.<category>.add("name", ...)
            design.add_chip(chip_name="chip0", ...)
            design.generate_qubits_from_topo1(qubits_type="Transmon", ...)
        """
        func = call_node.func
        if not isinstance(func, ast.Attribute):
            return

        method_name = func.attr
        chain = self._get_attr_chain(func.value)

        # --- Pattern 1: design.gds.<category>.add(...) ---
        if method_name == "add" and len(chain) >= 2 and ("gds" in chain or "topology" in chain):
            category_raw = chain[-1] if chain[-1] != "gds" else ""
            category = self.CATEGORY_ALIASES.get(category_raw, category_raw)
            comp_name = self._extract_string_arg(call_node, 0)
            if not comp_name:
                return
            loc = self._node_location(stmt_node)
            raw = self._extract_source(loc)
            param_locs = self._extract_keyword_locations(call_node)
            self._bindings.append(ComponentCodeBinding(
                component_name=comp_name,
                component_category=category,
                location=loc,
                parameter_locations=param_locs,
                raw_source=raw,
            ))
            return

        # --- Pattern 2: design.<method>(...) where method is a known API ---
        if method_name in self.DESIGN_METHOD_CATEGORY and len(chain) >= 1:
            category = self.DESIGN_METHOD_CATEGORY[method_name]
            comp_name = (
                self._extract_string_arg(call_node, 0)
                or self._extract_keyword_string(call_node, "chip_name")
                or self._extract_keyword_string(call_node, "q0_name")
                or method_name
            )
            loc = self._node_location(stmt_node)
            raw = self._extract_source(loc)
            param_locs = self._extract_keyword_locations(call_node)
            self._bindings.append(ComponentCodeBinding(
                component_name=comp_name,
                component_category=category,
                location=loc,
                parameter_locations=param_locs,
                raw_source=raw,
            ))

    def _analyze_assignment(self, node: ast.Assign):
        """
        Detect:
            design.gds.options.chip_width = 10000
            design.topology.options.num_qubits = 4
        """
        if len(node.targets) != 1:
            return
        target = node.targets[0]
        if not isinstance(target, ast.Attribute):
            return
        chain = self._get_attr_chain(target.value) + [target.attr]
        # e.g. ["design", "gds", "options", "chip_width"]
        if "options" in chain and ("gds" in chain or "topology" in chain):
            loc = self._node_location(node)
            raw = self._extract_source(loc)
            self._options_bindings.append(ComponentCodeBinding(
                component_name=chain[-1],  # param name as "component"
                component_category="options",
                location=loc,
                raw_source=raw,
            ))

    # ── helpers ───────────────────────────────────────────────

    @staticmethod
    def _get_attr_chain(node) -> List[str]:
        """Unwind nested Attribute nodes into a list of names."""
        parts = []
        while isinstance(node, ast.Attribute):
            parts.append(node.attr)
            node = node.value
        if isinstance(node, ast.Name):
            parts.append(node.id)
        parts.reverse()
        return parts

    @staticmethod
    def _extract_string_arg(call_node: ast.Call, index: int) -> Optional[str]:
        if index < len(call_node.args):
            arg = call_node.args[index]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                return arg.value
        return None

    @staticmethod
    def _extract_keyword_string(call_node: ast.Call, kwname: str) -> Optional[str]:
        """Extract the string value of a named keyword argument."""
        for kw in call_node.keywords:
            if kw.arg == kwname:
                if isinstance(kw.value, ast.Constant) and isinstance(kw.value, str):
                    return kw.value
                if isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                    return kw.value.value
        return None

    def _extract_keyword_locations(self, call_node: ast.Call) -> Dict[str, CodeLocation]:
        locs = {}
        for kw in call_node.keywords:
            if kw.arg:
                locs[kw.arg] = self._node_location(kw.value)
        return locs

    def _node_location(self, node) -> CodeLocation:
        sl = getattr(node, "lineno", 1)
        sc = getattr(node, "col_offset", 0)
        el = getattr(node, "end_lineno", sl)
        ec = getattr(node, "end_col_offset", sc)
        so = self._line_col_to_offset(sl, sc)
        eo = self._line_col_to_offset(el, ec)
        return CodeLocation(sl, sc, el, ec, so, eo)

    def _line_col_to_offset(self, line: int, col: int) -> int:
        """Convert 1-based line + 0-based col to byte offset."""
        offset = 0
        for i, ln in enumerate(self._lines):
            if i + 1 == line:
                return offset + col
            offset += len(ln)
        return offset + col

    def _extract_source(self, loc: CodeLocation) -> str:
        if loc.start_offset >= 0 and loc.end_offset >= 0:
            return self._source[loc.start_offset:loc.end_offset]
        # fallback
        lines = self._lines[loc.start_line - 1:loc.end_line]
        return "".join(lines).rstrip("\n")
