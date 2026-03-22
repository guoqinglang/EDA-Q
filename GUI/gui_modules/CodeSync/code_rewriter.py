# -*- coding: utf-8 -*-
"""
AST-based Code Rewriter
=========================
Applies targeted modifications to a Python design script *without*
reformatting the entire file.  Changes are collected and then
committed back-to-front (by offset) so that earlier offsets remain
valid while later regions are being replaced.

Key design goals:
    - Preserve comments and user formatting
    - Support position updates (pos_x, pos_y) from canvas drag
    - Support arbitrary keyword-parameter edits
    - Fail safely: if AST re-parse after commit has new errors, roll back
"""

import ast
import copy
import logging
from typing import Dict, List, Optional, Tuple

from GUI.gui_modules.CodeSync.ast_analyzer import (
    PythonASTAnalyzer, ComponentCodeBinding, CodeLocation,
)

logger = logging.getLogger(__name__)


class _PendingEdit:
    """A single queued edit (byte-offset range → replacement text)."""
    __slots__ = ("start", "end", "new_text", "description")

    def __init__(self, start: int, end: int, new_text: str, description: str = ""):
        self.start = start
        self.end = end
        self.new_text = new_text
        self.description = description

    def __repr__(self):
        return f"Edit({self.start}:{self.end} → {self.new_text!r})"


class CodeRewriter:
    """
    Accumulates edits against a source string and commits them atomically.

    Usage:
        rw = CodeRewriter()
        rw.load(source)
        rw.update_component_position("Q0", 1500, -800)
        rw.update_component_parameter("Q0", "type", '"Xmon"')
        new_source = rw.commit()
    """

    def __init__(self):
        self._source: str = ""
        self._analyzer = PythonASTAnalyzer()
        self._edits: List[_PendingEdit] = []

    # ── load / commit cycle ──────────────────────────────────

    def load(self, source: str) -> bool:
        """Load source code and parse AST.  Returns True on success."""
        self._source = source
        self._edits = []
        return self._analyzer.parse(source)

    def commit(self) -> str:
        """
        Apply all pending edits to the source and return new source.

        Edits are applied back-to-front so that earlier offsets remain
        valid.  After applying, the result is re-parsed to verify it
        is still valid Python.  On failure the original source is returned.
        """
        if not self._edits:
            return self._source

        # Sort by start offset descending (back-to-front)
        edits = sorted(self._edits, key=lambda e: e.start, reverse=True)

        result = self._source
        for edit in edits:
            result = result[:edit.start] + edit.new_text + result[edit.end:]

        # Sanity check
        try:
            ast.parse(result)
        except SyntaxError as exc:
            logger.error("Rewritten code has syntax error at line %s: %s — rolling back",
                         exc.lineno, exc.msg)
            self._edits.clear()
            return self._source

        self._edits.clear()
        self._source = result
        self._analyzer.parse(result)
        return result

    def discard(self):
        """Discard all pending edits."""
        self._edits.clear()

    # ── high-level edit helpers ───────────────────────────────

    def update_component_position(self, component_name: str,
                                  new_x: float, new_y: float) -> bool:
        """Queue edits to update pos_x and pos_y for *component_name*."""
        binding = self._analyzer.get_binding_for(component_name)
        if binding is None:
            logger.warning("No binding found for %s", component_name)
            return False

        ok_x = self._queue_keyword_edit(binding, "pos_x", str(int(new_x)))
        ok_y = self._queue_keyword_edit(binding, "pos_y", str(int(new_y)))
        return ok_x or ok_y  # at least one update is useful

    def update_component_parameter(self, component_name: str,
                                   param_name: str, new_value_repr: str) -> bool:
        """Queue an edit to change a keyword argument of a component's add() call."""
        binding = self._analyzer.get_binding_for(component_name)
        if binding is None:
            return False
        return self._queue_keyword_edit(binding, param_name, new_value_repr)

    def remove_component(self, component_name: str) -> bool:
        """Queue removal of the entire add() statement for *component_name*."""
        binding = self._analyzer.get_binding_for(component_name)
        if binding is None:
            return False
        loc = binding.location
        if loc is None:
            return False
        lines = self._source.splitlines(True)
        if loc.start_line - 1 >= len(lines):
            return False
        start = sum(len(lines[i]) for i in range(loc.start_line - 1))
        end_line = min(loc.end_line, len(lines))
        end = sum(len(lines[i]) for i in range(end_line))
        self._edits.append(_PendingEdit(start, end, "", f"remove {component_name}"))
        return True

    def update_option(self, option_name: str, new_value_repr: str) -> bool:
        """Update a design.gds.options.<option_name> = ... assignment."""
        for b in self._analyzer.find_options_bindings():
            if b.component_name == option_name and b.location:
                loc = b.location
                lines = self._source.splitlines(True)
                # Reconstruct the line with the new value
                line_idx = loc.start_line - 1
                original_line = lines[line_idx] if line_idx < len(lines) else ""
                eq_pos = original_line.find("=")
                if eq_pos < 0:
                    return False
                # Preserve the part before '=' and the comment at end
                prefix = original_line[:eq_pos + 1]
                # Check for inline comment
                comment = ""
                rest = original_line[eq_pos + 1:]
                hash_pos = rest.find("#")
                if hash_pos >= 0:
                    comment = "  " + rest[hash_pos:].rstrip("\n")
                new_line = f"{prefix} {new_value_repr}{comment}\n"

                start = sum(len(lines[i]) for i in range(line_idx))
                end = start + len(original_line)
                self._edits.append(_PendingEdit(start, end, new_line,
                                                f"option {option_name}"))
                return True
        return False

    # ── internal ─────────────────────────────────────────────

    def _queue_keyword_edit(self, binding: ComponentCodeBinding,
                            keyword: str, new_value_repr: str) -> bool:
        """Queue a single keyword value replacement inside a binding."""
        loc = binding.parameter_locations.get(keyword)
        if loc is None:
            logger.debug("Keyword '%s' not found in %s — cannot rewrite",
                         keyword, binding.component_name)
            return False
        if loc.start_offset < 0 or loc.end_offset < 0:
            return False
        self._edits.append(_PendingEdit(
            loc.start_offset, loc.end_offset, new_value_repr,
            f"{binding.component_name}.{keyword}",
        ))
        return True

    # ── read-only helpers ────────────────────────────────────

    @property
    def bindings(self) -> List[ComponentCodeBinding]:
        return self._analyzer.find_component_bindings()

    @property
    def options_bindings(self) -> List[ComponentCodeBinding]:
        return self._analyzer.find_options_bindings()

    def get_source(self) -> str:
        return self._source
