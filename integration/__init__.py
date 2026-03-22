"""
EDA-Q Integration Module
========================

集成 Qiskit Metal、KLayout 和 KQCircuits 到 EDA-Q 量子芯片设计平台。

子模块:
    - qiskit_metal: Qiskit Metal 适配器，提供组件转换和 Metal 设计桥接
    - klayout_integration: KLayout 适配器，提供布局查看、DRC 和 GDS 操作
    - kqcircuits_integration: KQCircuits 适配器，提供组件库导入和格式转换
    - unified: 统一接口层，协调三个后端
"""

__version__ = "1.0.0"

# 延迟导入，避免未安装可选依赖时报错
def get_metal_adapter():
    """获取 Qiskit Metal 适配器"""
    from integration.qiskit_metal.adapter import QiskitMetalAdapter
    return QiskitMetalAdapter

def get_klayout_adapter():
    """获取 KLayout 适配器"""
    from integration.klayout_integration.adapter import KLayoutAdapter
    return KLayoutAdapter

def get_kqcircuits_adapter():
    """获取 KQCircuits 适配器"""
    from integration.kqcircuits_integration.adapter import KQCircuitsAdapter
    return KQCircuitsAdapter

def get_unified_platform():
    """获取统一量子芯片设计平台"""
    from integration.unified import UnifiedQuantumDesignPlatform
    return UnifiedQuantumDesignPlatform
