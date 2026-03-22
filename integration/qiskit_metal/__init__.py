"""
Qiskit Metal 集成模块
====================

提供 EDA-Q 与 Qiskit Metal 之间的双向桥接:
    - 将 EDA-Q 组件转换为 Metal QComponent
    - 将 Metal 设计导入到 EDA-Q
    - 利用 Metal 的渲染器进行仿真导出
    - 利用 Metal 的分析工具进行参数提取
"""

from integration.qiskit_metal.adapter import QiskitMetalAdapter
from integration.qiskit_metal.component_converter import ComponentConverter
from integration.qiskit_metal.metal_renderer import MetalRendererBridge

__all__ = [
    "QiskitMetalAdapter",
    "ComponentConverter", 
    "MetalRendererBridge",
]
