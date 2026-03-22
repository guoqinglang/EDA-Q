# -*- coding: utf-8 -*-
"""
QDA Layout Template Framework
==============================
Decouples topology logic from design parameters, enabling
template-driven, parameter-standardised quantum chip design.
"""

from api.templates.base_template import QDALayoutTemplate
from api.templates.template_registry import TemplateRegistry

__all__ = ["QDALayoutTemplate", "TemplateRegistry"]
