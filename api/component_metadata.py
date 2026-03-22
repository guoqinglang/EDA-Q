# -*- coding: utf-8 -*-
"""
Component Metadata System
==========================
Provides structured metadata, categorisation, and search for
all components across EDA-Q, Qiskit Metal, and KQCircuits.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Any
import logging
import re

logger = logging.getLogger(__name__)


class ComponentSource(Enum):
    """Origin framework for a component."""
    EDAQ = "EDA-Q"
    QISKIT_METAL = "Qiskit Metal"
    KQCIRCUITS = "KQCircuits"


class ComponentCategory(Enum):
    """Functional category of a component."""
    QUBIT = "Qubit Structures"
    COUPLER = "Qubit Coupling Structures"
    READOUT = "Readout and Measurement Structures"
    CONTROL = "Control Lines and Signal Transmission"
    PACKAGING = "Packaging and Interconnect"
    AUXILIARY = "Auxiliary Structures"
    TERMINATION = "Terminations"
    LUMPED = "Lumped Elements"
    SHAPE = "Sample Shapes"
    TRANSMISSION = "Transmission Lines"
    CAPACITOR = "Capacitors & Waveguides"


@dataclass
class ComponentParameter:
    """Describes a single configurable parameter of a component."""
    name: str
    type: str = "float"        # float, int, str, bool, choice
    default: Any = None
    unit: Optional[str] = None
    description: str = ""
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    choices: Optional[List[str]] = None


@dataclass
class ComponentMetadata:
    """Rich metadata describing a single component."""
    command: str                         # unique identifier / command string
    display_name: str
    source: ComponentSource
    category: ComponentCategory
    description: str = ""
    version: str = "1.0"
    parameters: List[ComponentParameter] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    preview_icon: Optional[str] = None   # path relative to icons dir
    # For Qiskit Metal / KQC: module_path and class_name
    module_path: Optional[str] = None
    class_name: Optional[str] = None


class ComponentLibraryManager:
    """
    Central registry of all component metadata.
    Provides search, filtering, and category-based look-ups.
    """

    def __init__(self):
        self._components: Dict[str, ComponentMetadata] = {}
        self._loaded = False

    # ── registration ─────────────────────────────────────────
    def register_component(self, meta: ComponentMetadata) -> None:
        self._components[meta.command] = meta

    def register_many(self, metas: List[ComponentMetadata]) -> None:
        for m in metas:
            self.register_component(m)

    # ── queries ──────────────────────────────────────────────
    def get(self, command: str) -> Optional[ComponentMetadata]:
        self._ensure_loaded()
        return self._components.get(command)

    def all_components(self) -> List[ComponentMetadata]:
        self._ensure_loaded()
        return list(self._components.values())

    def get_categories(self) -> List[ComponentCategory]:
        """Return all categories that have at least one component."""
        self._ensure_loaded()
        cats = set()
        for m in self._components.values():
            cats.add(m.category)
        return sorted(cats, key=lambda c: c.value)

    def get_by_category(self, category: ComponentCategory) -> List[ComponentMetadata]:
        self._ensure_loaded()
        return [m for m in self._components.values() if m.category == category]

    def get_by_source(self, source: ComponentSource) -> List[ComponentMetadata]:
        self._ensure_loaded()
        return [m for m in self._components.values() if m.source == source]

    def search_components(
        self,
        query: str = "",
        source: Optional[ComponentSource] = None,
        category: Optional[ComponentCategory] = None,
    ) -> List[ComponentMetadata]:
        """
        Full-text search + optional source/category filter.
        Matches against display_name, description, tags, command.
        """
        self._ensure_loaded()
        results = list(self._components.values())

        if source is not None:
            results = [m for m in results if m.source == source]
        if category is not None:
            results = [m for m in results if m.category == category]
        if query:
            pattern = re.compile(re.escape(query), re.IGNORECASE)
            filtered = []
            for m in results:
                haystack = f"{m.display_name} {m.command} {m.description} {' '.join(m.tags)}"
                if pattern.search(haystack):
                    filtered.append(m)
            results = filtered

        return results

    # ── auto-load from existing config ───────────────────────
    def _ensure_loaded(self):
        if not self._loaded:
            self._load_from_config()
            self._loaded = True

    def _load_from_config(self):
        """Build ComponentMetadata from the existing component_config dicts."""
        try:
            from GUI.gui_modules.Component.component_config import (
                EDAQ_CATEGORIES, QISKIT_METAL_CATEGORIES, KQC_CATEGORIES,
            )
        except ImportError:
            logger.warning("Cannot import component_config; metadata will be empty")
            return

        _CAT_MAP_EDAQ = {
            "Qubit Structures": ComponentCategory.QUBIT,
            "Qubit Coupling Structures": ComponentCategory.COUPLER,
            "Readout and Measurement Structures": ComponentCategory.READOUT,
            "Control Lines and Signal Transmission": ComponentCategory.CONTROL,
            "Packaging and Interconnect": ComponentCategory.PACKAGING,
            "Auxiliary Structures": ComponentCategory.AUXILIARY,
        }

        for cat_dict in EDAQ_CATEGORIES:
            cat = _CAT_MAP_EDAQ.get(cat_dict["name"], ComponentCategory.AUXILIARY)
            for comp in cat_dict["components"]:
                self.register_component(ComponentMetadata(
                    command=comp["command"],
                    display_name=comp["name"],
                    source=ComponentSource.EDAQ,
                    category=cat,
                    tags=["edaq", cat.value.lower()],
                ))

        _CAT_MAP_QM = {
            "Qubits": ComponentCategory.QUBIT,
            "Transmission Lines": ComponentCategory.TRANSMISSION,
            "Couplers": ComponentCategory.COUPLER,
            "Terminations": ComponentCategory.TERMINATION,
            "Lumped Elements": ComponentCategory.LUMPED,
            "Sample Shapes": ComponentCategory.SHAPE,
        }

        for cat_dict in QISKIT_METAL_CATEGORIES:
            cat_name = cat_dict["name"]
            cat = ComponentCategory.AUXILIARY
            for key, val in _CAT_MAP_QM.items():
                if key in cat_name:
                    cat = val
                    break
            for comp in cat_dict["components"]:
                self.register_component(ComponentMetadata(
                    command=comp["command"],
                    display_name=comp["name"],
                    source=ComponentSource.QISKIT_METAL,
                    category=cat,
                    tags=["qiskit-metal", cat.value.lower()],
                ))

        _CAT_MAP_KQC = {
            "Qubits": ComponentCategory.QUBIT,
            "Couplers": ComponentCategory.COUPLER,
            "Capacitors & Waveguides": ComponentCategory.CAPACITOR,
            "Airbridge & Flip-Chip": ComponentCategory.PACKAGING,
        }

        for cat_dict in KQC_CATEGORIES:
            cat_name = cat_dict["name"]
            cat = ComponentCategory.AUXILIARY
            for key, val in _CAT_MAP_KQC.items():
                if key in cat_name:
                    cat = val
                    break
            for comp in cat_dict["components"]:
                self.register_component(ComponentMetadata(
                    command=comp["command"],
                    display_name=comp["name"],
                    source=ComponentSource.KQCIRCUITS,
                    category=cat,
                    tags=["kqcircuits", cat.value.lower()],
                ))


# ── Singleton accessor ───────────────────────────────────────
_INSTANCE: Optional[ComponentLibraryManager] = None


def get_component_library_manager() -> ComponentLibraryManager:
    global _INSTANCE
    if _INSTANCE is None:
        _INSTANCE = ComponentLibraryManager()
    return _INSTANCE
