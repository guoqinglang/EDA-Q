"""
Base ViewModel for the MVVM architecture.

Provides observable properties that emit Qt signals when changed,
enabling data binding between ViewModels and Views.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QObject, Signal, Property, Slot


class BaseViewModel(QObject):
    """
    Base class for all Q-EDA ViewModels.

    Subclasses define observable properties via Qt signals.
    The MVVM pattern decouples UI views from business logic,
    making both independently testable.
    """

    property_changed = Signal(str, object)  # (property_name, new_value)
    error_occurred = Signal(str)
    busy_changed = Signal(bool)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._is_busy = False
        self._error_message = ""

    @Property(bool, notify=busy_changed)
    def is_busy(self) -> bool:
        return self._is_busy

    @is_busy.setter  # type: ignore[attr-defined]
    def is_busy(self, value: bool) -> None:
        if self._is_busy != value:
            self._is_busy = value
            self.busy_changed.emit(value)

    def set_property(self, name: str, value: Any) -> None:
        """Set a property and emit property_changed signal."""
        old = getattr(self, f"_{name}", None)
        if old != value:
            setattr(self, f"_{name}", value)
            self.property_changed.emit(name, value)

    def report_error(self, message: str) -> None:
        self._error_message = message
        self.error_occurred.emit(message)

    @Slot()
    def clear_error(self) -> None:
        self._error_message = ""
