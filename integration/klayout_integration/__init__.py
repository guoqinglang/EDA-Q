"""
KLayout 集成模块
================

提供 EDA-Q 与 KLayout 之间的集成:
    - GDS 布局在 KLayout 中查看和编辑
    - DRC (Design Rule Check) 设计规则检查
    - LVS (Layout vs Schematic) 布局与原理图对比
    - GDS 文件操作 (合并、剪切、布尔运算)
    - 层管理和操作
"""

from integration.klayout_integration.adapter import KLayoutAdapter
from integration.klayout_integration.viewer import KLayoutViewer
from integration.klayout_integration.drc import KLayoutDRC

__all__ = [
    "KLayoutAdapter",
    "KLayoutViewer",
    "KLayoutDRC",
]
