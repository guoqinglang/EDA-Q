"""
Bidirectional code-canvas synchronization engine.

Implements the three-model sync architecture described in the V7 spec:
  Canvas Model ↔ Design Model ↔ Code Model

Uses libcst for lossless (comment/whitespace-preserving) Python AST
transformations when propagating changes from canvas→code.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Callable, Optional

from loguru import logger

from qeda.core.events import CanvasDrivenCodeUpdate, CodeChangedEvent, get_event_bus
from qeda.models.design import Design


class SyncSource(str, Enum):
    CANVAS = "canvas"
    CODE = "code"
    AGENT = "agent"
    API = "api"


class CodeSynchronizer:
    """
    Manages bidirectional synchronization between the Python code editor,
    the visual canvas, and the in-memory Design model.

    Sync flow:
      Canvas edit → JSON action msg → update Design Model → rewrite Code (libcst)
      Code edit  → parse with libcst → update Design Model → repaint Canvas
      Agent call → update Design Model → update both Canvas & Code
    """

    def __init__(self, design: Design) -> None:
        self._design = design
        self._current_code: str = ""
        self._suppressing = False
        self._debounce_ms: int = 500
        self._code_template: str = ""
        self._on_code_changed: list[Callable[[str, SyncSource], None]] = []
        self._on_canvas_changed: list[Callable[[dict[str, Any], SyncSource], None]] = []

    @property
    def design(self) -> Design:
        return self._design

    @design.setter
    def design(self, value: Design) -> None:
        self._design = value

    @property
    def current_code(self) -> str:
        return self._current_code

    def refresh_code_from_design(self) -> str:
        """Regenerate code from current Design model. Returns the new code."""
        new_code = self._regenerate_code()
        self._current_code = new_code
        return new_code

    def on_code_changed(self, callback: Callable[[str, SyncSource], None]) -> None:
        """Register a callback for when the code model changes."""
        self._on_code_changed.append(callback)

    def on_canvas_changed(self, callback: Callable[[dict[str, Any], SyncSource], None]) -> None:
        """Register a callback for when the canvas model should be updated."""
        self._on_canvas_changed.append(callback)

    def apply_canvas_action(self, action: dict[str, Any]) -> None:
        """
        Process a canvas interaction (drag, rotate, param edit).

        Updates the Design Model and regenerates the Code Model.
        """
        if self._suppressing:
            return

        action_type = action.get("action", "")
        target = action.get("target", "")
        params = action.get("params", {})

        logger.debug("Canvas action: {} on '{}' with {}", action_type, target, params)

        comp = self._design.get_component_by_name(target)
        if comp is None:
            logger.warning("Component '{}' not found in design", target)
            return

        if action_type == "update_position":
            if "pos_x" in params:
                comp.position_x = float(params["pos_x"])
            if "pos_y" in params:
                comp.position_y = float(params["pos_y"])
        elif action_type == "update_parameter":
            comp.parameters.update(params)
        elif action_type == "rotate":
            comp.rotation = float(params.get("angle", comp.rotation))
        elif action_type == "mirror":
            axis = params.get("axis", "x")
            if axis == "x":
                comp.mirror_x = not comp.mirror_x
            else:
                comp.mirror_y = not comp.mirror_y

        # 不在此处发布 ComponentModifiedEvent，避免与画布事件形成循环：
        # 画布拖拽 -> ComponentModifiedEvent -> handler -> apply_canvas_action -> (原)再发事件 -> 无限循环
        new_code = self._regenerate_code()
        self._current_code = new_code
        self._notify_code_changed(new_code, SyncSource.CANVAS)

    def apply_code_change(self, new_code: str) -> None:
        """
        Process a code editor change.

        Parses the code, extracts parameter changes, and updates the
        Design Model and Canvas Model.
        """
        if self._suppressing:
            return

        self._current_code = new_code
        changes = self._parse_code_changes(new_code)

        if changes:
            self._suppressing = True
            try:
                for change in changes:
                    self._notify_canvas_changed(change, SyncSource.CODE)
            finally:
                self._suppressing = False

    def apply_agent_action(self, tool_name: str, params: dict[str, Any]) -> None:
        """
        Process an AetherQ agent tool call.

        Updates Design Model, then propagates to both Canvas and Code.
        """
        logger.info("Agent action: {} with {}", tool_name, params)

        get_event_bus().publish(CanvasDrivenCodeUpdate(
            target=params.get("name", ""),
            action=tool_name,
            params=params,
            source=SyncSource.AGENT,
        ))

        new_code = self._regenerate_code()
        self._current_code = new_code
        self._notify_code_changed(new_code, SyncSource.AGENT)
        self._notify_canvas_changed({"action": tool_name, **params}, SyncSource.AGENT)

    def _regenerate_code(self) -> str:
        """
        Regenerate the full Python script from the Design Model.

        TODO: Use libcst for incremental updates that preserve user formatting.
        Currently generates from template as a baseline implementation.
        """
        lines: list[str] = []
        lines.append("# === Section 1: Initialization ===")
        lines.append("from qeda.models.design import Design")
        lines.append("")
        lines.append(f'design = Design(name="{self._design.name}")')
        lines.append("")

        if self._design.components:
            lines.append("# === Section 2: Component Definition ===")
            for comp in self._design.components:
                params_str = ", ".join(f'{k}="{v}"' if isinstance(v, str) else f"{k}={v}"
                                        for k, v in comp.parameters.items())
                lines.append(
                    f'# {comp.name}: position=({comp.position_x}, {comp.position_y}), '
                    f'params={{{params_str}}}'
                )
            lines.append("")

        if self._design.routing_segments:
            lines.append("# === Section 3: Routing ===")
            for seg in self._design.routing_segments:
                lines.append(
                    f"# Route: {seg.source_instance_id}:{seg.source_port} → "
                    f"{seg.target_instance_id}:{seg.target_port}"
                )
            lines.append("")

        lines.append("# === Section 5: Export ===")
        lines.append(f'# Export format: {self._design.export_config.format}')
        lines.append("")

        return "\n".join(lines)

    def _parse_code_changes(self, code: str) -> list[dict[str, Any]]:
        """
        Parse code to extract design parameter changes.

        TODO: Full libcst implementation for robust parsing.
        Current stub returns empty list.
        """
        return []

    def _notify_code_changed(self, code: str, source: SyncSource) -> None:
        get_event_bus().publish(CodeChangedEvent(code=code, change_source=source.value))
        for cb in self._on_code_changed:
            try:
                cb(code, source)
            except Exception:
                logger.exception("Error in code-changed callback")

    def _notify_canvas_changed(self, changes: dict[str, Any], source: SyncSource) -> None:
        for cb in self._on_canvas_changed:
            try:
                cb(changes, source)
            except Exception:
                logger.exception("Error in canvas-changed callback")
