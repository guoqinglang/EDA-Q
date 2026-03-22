"""
代码同步模块 (CodeSync)
========================

实现芯片设计版图与 Python 代码的双向同步:
    - OperationRecorder: 录制 GUI 操作为 Python 代码
    - CodeGenerator: 从操作序列生成完整可执行脚本
    - DesignCodeEditor: 代码编辑面板 (嵌入桌面客户端)
    - DesignSynchronizer: 双向同步控制器
    - PythonASTAnalyzer: AST 解析器，提取组件-代码位置映射
    - CodeRewriter: 基于 AST 的精确代码修改器
"""

from GUI.gui_modules.CodeSync.ast_analyzer import (
    CodeLocation,
    ComponentCodeBinding,
    PythonASTAnalyzer,
)
from GUI.gui_modules.CodeSync.code_rewriter import CodeRewriter

__all__ = [
    "CodeLocation",
    "ComponentCodeBinding",
    "PythonASTAnalyzer",
    "CodeRewriter",
]
