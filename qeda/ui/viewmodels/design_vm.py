"""
Design ViewModel: manages the state of the active design for the UI.
"""

from __future__ import annotations

from typing import Any, Optional

from PySide6.QtCore import Signal, Slot

from qeda.models.design import Design, DesignState
from qeda.models.component import ComponentInstance
from qeda.ui.viewmodels.base import BaseViewModel


class DesignViewModel(BaseViewModel):
    """
    ViewModel for the active chip design.

    Exposes design state to the UI and translates user interactions
    into service calls. Listens to events from the event bus to
    keep the UI synchronized with background changes (e.g., agent actions).
    """

    design_loaded = Signal(str)
    design_state_changed = Signal(str)
    components_changed = Signal()
    topology_changed = Signal()
    selection_changed = Signal(list)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._design: Optional[Design] = None
        self._selected_ids: list[str] = []

    @property
    def design(self) -> Design | None:
        return self._design

    @property
    def design_name(self) -> str:
        return self._design.name if self._design else ""

    @property
    def design_state(self) -> str:
        return self._design.state.value if self._design else ""

    @property
    def num_components(self) -> int:
        return self._design.num_components if self._design else 0

    @property
    def num_qubits(self) -> int:
        return self._design.topology.num_qubits if self._design else 0

    @property
    def selected_ids(self) -> list[str]:
        return list(self._selected_ids)

    def load_design(self, design: Design) -> None:
        self._design = design
        self._selected_ids.clear()
        self.design_loaded.emit(design.name)
        self.components_changed.emit()
        self.topology_changed.emit()

    def set_selection(self, ids: list[str]) -> None:
        self._selected_ids = list(ids)
        self.selection_changed.emit(self._selected_ids)

    @Slot(str)
    def select_component(self, instance_id: str) -> None:
        self._selected_ids = [instance_id]
        self.selection_changed.emit(self._selected_ids)

    @Slot()
    def clear_selection(self) -> None:
        self._selected_ids.clear()
        self.selection_changed.emit(self._selected_ids)

    def get_selected_component(self) -> ComponentInstance | None:
        if not self._design or not self._selected_ids:
            return None
        return self._design.get_component(self._selected_ids[0])

    def get_component_properties(self, instance_id: str) -> dict[str, Any]:
        """Get component properties for the property panel."""
        if not self._design:
            return {}
        comp = self._design.get_component(instance_id)
        if comp is None:
            return {}
        return {
            "instance_id": comp.instance_id,
            "name": comp.name,
            "position_x": comp.position_x,
            "position_y": comp.position_y,
            "rotation": comp.rotation,
            "parameters": dict(comp.parameters),
            "locked": comp.locked,
        }
