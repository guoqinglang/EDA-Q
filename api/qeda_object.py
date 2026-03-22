# -*- coding: utf-8 -*-
"""
QEDAObject — Event-driven base class for design objects
=========================================================
Every design entity (qubit, coupler, resonator, …) that needs
change notifications can inherit from QEDAObject.

Key features:
    - ``__setattr__`` override that fires PropertyChangeEvent on writes
    - Central event bus for decoupled listeners
    - Thread-safe property access
"""

import threading
import weakref
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class PropertyChangeEvent:
    """Notification that a property on a QEDAObject changed."""
    source: "QEDAObject"
    property_name: str
    old_value: Any
    new_value: Any


class _EventBus:
    """Thread-safe in-process pub/sub for PropertyChangeEvents.

    Supports both strong and weak listener references:
        - ``subscribe(cb)`` keeps a strong reference
        - ``subscribe_weak(bound_method)`` stores a weak ref that auto-removes on GC
    """

    def __init__(self):
        self._listeners: List[Callable[[PropertyChangeEvent], None]] = []
        self._weak_listeners: List[weakref.ref] = []
        self._lock = threading.Lock()

    def subscribe(self, callback: Callable[[PropertyChangeEvent], None]):
        with self._lock:
            if callback not in self._listeners:
                self._listeners.append(callback)

    def subscribe_weak(self, callback: Callable):
        """Store a weak reference to *callback*; auto-removed on GC."""
        ref = weakref.ref(callback, lambda r: self._prune_weak(r))
        with self._lock:
            self._weak_listeners.append(ref)

    def unsubscribe(self, callback: Callable):
        with self._lock:
            try:
                self._listeners.remove(callback)
            except ValueError:
                pass

    def _prune_weak(self, dead_ref):
        with self._lock:
            self._weak_listeners = [r for r in self._weak_listeners if r() is not None]

    def publish(self, event: PropertyChangeEvent):
        with self._lock:
            strong = list(self._listeners)
            weak = [r() for r in self._weak_listeners if r() is not None]
        for cb in strong:
            try:
                cb(event)
            except Exception as exc:
                logger.error("EventBus callback error: %s", exc)
        for cb in weak:
            try:
                cb(event)
            except Exception as exc:
                logger.error("EventBus weak callback error: %s", exc)


# ── Global event bus singleton ────────────────────────────────
_GLOBAL_BUS: Optional[_EventBus] = None


def get_event_bus() -> _EventBus:
    global _GLOBAL_BUS
    if _GLOBAL_BUS is None:
        _GLOBAL_BUS = _EventBus()
    return _GLOBAL_BUS


# ── QEDAObject ────────────────────────────────────────────────

class QEDAObject:
    """
    Base class for design objects with automatic change notification.

    Usage::

        class Qubit(QEDAObject):
            def __init__(self, name, freq=5.0):
                super().__init__(name)
                self.freq = freq

        q = Qubit("Q0")
        get_event_bus().subscribe(lambda evt: print(evt))
        q.freq = 5.5  # → prints PropertyChangeEvent(...)
    """

    # Properties that should NOT trigger events
    _SILENT_ATTRS = frozenset({
        '_qeda_name', '_qeda_bus', '_qeda_lock', '_qeda_tracking',
    })

    def __init__(self, name: str = "", bus: Optional[_EventBus] = None):
        # Use object.__setattr__ to bootstrap without triggering __setattr__
        object.__setattr__(self, '_qeda_name', name)
        object.__setattr__(self, '_qeda_bus', bus or get_event_bus())
        object.__setattr__(self, '_qeda_lock', threading.RLock())
        object.__setattr__(self, '_qeda_tracking', True)

    def __setattr__(self, key: str, value: Any):
        if key in QEDAObject._SILENT_ATTRS or key.startswith('_'):
            object.__setattr__(self, key, value)
            return

        with self._qeda_lock:
            old = getattr(self, key, _SENTINEL)
            object.__setattr__(self, key, value)

            if self._qeda_tracking and old is not _SENTINEL and old != value:
                event = PropertyChangeEvent(
                    source=self,
                    property_name=key,
                    old_value=old,
                    new_value=value,
                )
                self._qeda_bus.publish(event)

    @property
    def qeda_name(self) -> str:
        return self._qeda_name

    def enable_tracking(self):
        object.__setattr__(self, '_qeda_tracking', True)

    def disable_tracking(self):
        """Temporarily suppress change events (for bulk updates)."""
        object.__setattr__(self, '_qeda_tracking', False)


_SENTINEL = object()
