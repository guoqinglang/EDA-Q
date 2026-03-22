"""
Plugin system for Q-EDA extensibility.

Plugins can extend:
  - Component library (new qubit types, couplers, resonators)
  - Geometry engines (alternative backends)
  - Simulation adapters (new solvers)
  - DRC rules
  - Export formats
  - AI models
"""

from __future__ import annotations

import importlib
import importlib.util
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, TypeVar

from loguru import logger

T = TypeVar("T")


class PluginCategory(str, Enum):
    COMPONENT = "component"
    GEOMETRY_ENGINE = "geometry_engine"
    SIMULATION = "simulation"
    DRC_RULE = "drc_rule"
    EXPORT_FORMAT = "export_format"
    AI_MODEL = "ai_model"
    TOOL = "tool"


@dataclass
class PluginMetadata:
    name: str
    version: str
    category: PluginCategory
    description: str = ""
    author: str = ""
    dependencies: list[str] = field(default_factory=list)


class PluginBase(ABC):
    """Base class for all Q-EDA plugins."""

    @abstractmethod
    def metadata(self) -> PluginMetadata:
        """Return plugin metadata."""

    @abstractmethod
    def activate(self, context: PluginContext) -> None:
        """Called when the plugin is activated."""

    def deactivate(self) -> None:
        """Called when the plugin is deactivated. Override for cleanup."""


@dataclass
class PluginContext:
    """Runtime context passed to plugins during activation."""

    registry: PluginRegistry
    config: dict[str, Any] = field(default_factory=dict)


class PluginRegistry:
    """
    Central registry for discovering, loading, and managing plugins.
    """

    def __init__(self) -> None:
        self._plugins: dict[str, PluginBase] = {}
        self._active: set[str] = set()
        self._extensions: dict[PluginCategory, dict[str, Any]] = {
            cat: {} for cat in PluginCategory
        }

    def register(self, plugin: PluginBase) -> None:
        meta = plugin.metadata()
        if meta.name in self._plugins:
            logger.warning("Plugin '{}' already registered, skipping", meta.name)
            return
        self._plugins[meta.name] = plugin
        logger.info("Registered plugin: {} v{} [{}]", meta.name, meta.version, meta.category)

    def activate(self, name: str, config: dict[str, Any] | None = None) -> None:
        if name not in self._plugins:
            raise KeyError(f"Plugin '{name}' not found")
        if name in self._active:
            return

        plugin = self._plugins[name]
        ctx = PluginContext(registry=self, config=config or {})
        plugin.activate(ctx)
        self._active.add(name)
        logger.info("Activated plugin: {}", name)

    def deactivate(self, name: str) -> None:
        if name not in self._active:
            return
        self._plugins[name].deactivate()
        self._active.discard(name)
        logger.info("Deactivated plugin: {}", name)

    def register_extension(self, category: PluginCategory, key: str, value: Any) -> None:
        """Register an extension point (e.g., a new component type or export format)."""
        self._extensions[category][key] = value

    def get_extensions(self, category: PluginCategory) -> dict[str, Any]:
        return dict(self._extensions.get(category, {}))

    def get_extension(self, category: PluginCategory, key: str) -> Any | None:
        return self._extensions.get(category, {}).get(key)

    def load_from_directory(self, path: Path) -> int:
        """Scan a directory for plugin modules and register them. Returns count loaded."""
        count = 0
        if not path.is_dir():
            return count

        for py_file in path.glob("*.py"):
            if py_file.name.startswith("_"):
                continue
            try:
                spec = importlib.util.spec_from_file_location(
                    f"qeda_plugin_{py_file.stem}", py_file
                )
                if spec and spec.loader:
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    if hasattr(module, "create_plugin"):
                        plugin = module.create_plugin()
                        self.register(plugin)
                        count += 1
            except Exception:
                logger.exception("Failed to load plugin from {}", py_file)

        return count

    @property
    def all_plugins(self) -> dict[str, PluginMetadata]:
        return {name: p.metadata() for name, p in self._plugins.items()}

    @property
    def active_plugins(self) -> set[str]:
        return set(self._active)


_registry: PluginRegistry | None = None


def get_plugin_registry() -> PluginRegistry:
    global _registry
    if _registry is None:
        _registry = PluginRegistry()
    return _registry
