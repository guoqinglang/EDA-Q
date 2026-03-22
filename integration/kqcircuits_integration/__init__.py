"""
KQCircuits 集成模块
===================

提供 EDA-Q 与 KQCircuits (IQM 的超导量子电路库) 之间的集成:
    - 导入 KQCircuits 组件库 (qubits, couplers, capacitors 等)
    - EDA-Q 和 KQCircuits 组件格式互转
    - 利用 KQCircuits 的仿真导出功能
    - 利用 KQCircuits 的参数化组件系统
"""

from integration.kqcircuits_integration.adapter import KQCircuitsAdapter
from integration.kqcircuits_integration.component_library import KQCComponentLibrary

__all__ = [
    "KQCircuitsAdapter",
    "KQCComponentLibrary",
]
