# -*- coding: utf-8 -*-
"""
TemplateRegistry — Singleton registry that holds all known layout templates.
Supports registration, discovery, and lookup by template_id.
"""

from typing import Dict, Optional, List
import importlib
import logging
import pkgutil

from api.templates.base_template import QDALayoutTemplate, TemplateSchema

logger = logging.getLogger(__name__)

_GLOBAL_REGISTRY: Optional["TemplateRegistry"] = None


class TemplateRegistry:
    """Central registry for QDA layout templates (singleton)."""

    def __new__(cls):
        global _GLOBAL_REGISTRY
        if _GLOBAL_REGISTRY is None:
            instance = super().__new__(cls)
            instance._templates: Dict[str, QDALayoutTemplate] = {}
            instance._loaded = False
            _GLOBAL_REGISTRY = instance
        return _GLOBAL_REGISTRY

    # ── public API ───────────────────────────────────────────
    def register(self, template: QDALayoutTemplate) -> None:
        """Register a template instance.  Keyed by schema.template_id."""
        schema = template.get_schema()
        self._templates[schema.template_id] = template
        logger.debug("Registered template: %s", schema.template_id)

    def get_template(self, template_id: str) -> Optional[QDALayoutTemplate]:
        self._ensure_loaded()
        return self._templates.get(template_id)

    def list_templates(self) -> List[TemplateSchema]:
        """Return schemas for all registered templates."""
        self._ensure_loaded()
        return [t.get_schema() for t in self._templates.values()]

    def list_by_category(self, category: str) -> List[TemplateSchema]:
        self._ensure_loaded()
        return [s for s in self.list_templates() if s.category == category]

    # ── auto-discovery ───────────────────────────────────────
    def _ensure_loaded(self):
        if not self._loaded:
            self._load_builtins()
            self._loaded = True

    def _load_builtins(self):
        """Import the built-in templates module so they self-register."""
        try:
            from api.templates import builtin_templates  # noqa: F401
            builtin_templates.register_all(self)
        except Exception as exc:
            logger.warning("Failed to load built-in templates: %s", exc)

    def discover_plugins(self, package_path: str = "api.templates.plugins"):
        """Discover and load third-party template plugins."""
        try:
            pkg = importlib.import_module(package_path)
            for finder, name, _ispkg in pkgutil.iter_modules(pkg.__path__):
                mod = importlib.import_module(f"{package_path}.{name}")
                if hasattr(mod, "register"):
                    mod.register(self)
        except Exception as exc:
            logger.debug("Plugin discovery skipped: %s", exc)
