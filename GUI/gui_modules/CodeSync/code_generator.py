"""
代码生成器 (CodeGenerator)
===========================

从 OperationRecorder 的操作序列生成完整的、可执行的 Python 脚本。
支持：
    - 生成格式化的完整设计脚本
    - 增量更新 (仅修改变化的部分)
    - 代码与操作的行号映射 (支持点击代码跳转到对应操作)
"""

import time
import logging
from PyQt5.QtCore import QObject, pyqtSignal

logger = logging.getLogger(__name__)


class CodeGenerator(QObject):
    """
    将操作序列转换为可执行的 Python 脚本。
    
    信号:
        code_updated: 代码内容更新时发出
    """
    code_updated = pyqtSignal(str)  # 新的完整代码

    # 脚本头部模板
    HEADER_TEMPLATE = '''"""
GJ-QEDA 量子芯片设计脚本
自动生成于: {timestamp}
操作数: {op_count}
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from api.design import Design
from addict import Dict

# ============================================================
# 初始化设计
# ============================================================
design = Design()

'''

    # 脚本尾部模板
    FOOTER_TEMPLATE = '''
# ============================================================
# 绘制并保存
# ============================================================
design.gds.draw_gds()
# design.gds.save_gds("./output/design_output.gds")
# design.gds.show_gds()
'''

    def __init__(self, recorder=None):
        super().__init__()
        self._recorder = recorder
        self._cached_code = ""
        self._line_op_map = {}  # line_number -> op_id (代码行与操作的映射)

        if recorder:
            recorder.code_changed.connect(self._on_code_changed)

    def set_recorder(self, recorder):
        """设置操作录制器"""
        if self._recorder:
            self._recorder.code_changed.disconnect(self._on_code_changed)
        self._recorder = recorder
        recorder.code_changed.connect(self._on_code_changed)

    def _on_code_changed(self):
        """操作序列发生变化时重新生成代码"""
        code = self.generate()
        if code != self._cached_code:
            self._cached_code = code
            self.code_updated.emit(code)

    def generate(self) -> str:
        """
        生成完整的 Python 脚本。
        
        Output:
            str, 可执行的 Python 代码
        """
        if self._recorder is None:
            return "# 未连接操作录制器\n"

        operations = self._recorder.get_all_operations()
        
        # 生成头部
        header = self.HEADER_TEMPLATE.format(
            timestamp=time.strftime("%Y-%m-%d %H:%M:%S"),
            op_count=len(operations),
        )

        # 按操作类型分组生成代码
        sections = self._organize_operations(operations)
        body = self._generate_body(sections)

        # 完整脚本
        full_code = header + body + self.FOOTER_TEMPLATE
        
        # 构建行号映射
        self._build_line_map(full_code, operations)
        
        return full_code

    def _organize_operations(self, operations: list) -> dict:
        """
        将操作按阶段分组。
        
        返回有序字典: {section_name: [operations]}
        """
        from GUI.gui_modules.CodeSync.operation_recorder import OperationRecorder as OR
        
        sections = {
            "拓扑设计": [],
            "芯片与 Qubits": [],
            "耦合线与连线": [],
            "读出线与控制线": [],
            "布线": [],
            "元器件参数调整": [],
            "其他操作": [],
        }

        for op in operations:
            if op.op_type == OR.OP_INIT_DESIGN:
                continue  # 初始化已在头部
            elif op.op_type == OR.OP_GENERATE_TOPOLOGY:
                sections["拓扑设计"].append(op)
            elif op.op_type in (OR.OP_ADD_CHIP, OR.OP_ADD_QUBIT, OR.OP_GENERATE_QUBITS):
                sections["芯片与 Qubits"].append(op)
            elif op.op_type in (OR.OP_ADD_COUPLING, OR.OP_GENERATE_COUPLINGS):
                sections["耦合线与连线"].append(op)
            elif op.op_type in (OR.OP_ADD_READOUT, OR.OP_ADD_CONTROL):
                sections["读出线与控制线"].append(op)
            elif op.op_type == OR.OP_ROUTING:
                sections["布线"].append(op)
            elif op.op_type in (OR.OP_MODIFY_PARAM, OR.OP_MOVE_COMPONENT):
                sections["元器件参数调整"].append(op)
            else:
                sections["其他操作"].append(op)

        return sections

    def _generate_body(self, sections: dict) -> str:
        """从分组操作生成代码体"""
        body_parts = []
        
        for section_name, ops in sections.items():
            if not ops:
                continue
            
            body_parts.append(f"# ============================================================")
            body_parts.append(f"# {section_name}")
            body_parts.append(f"# ============================================================")
            
            for op in ops:
                # 添加操作描述注释
                if op.description:
                    body_parts.append(f"# {op.description}")
                body_parts.append(op.code)
                body_parts.append("")  # 空行分隔
        
        return "\n".join(body_parts)

    def _build_line_map(self, full_code: str, operations: list):
        """构建代码行号到操作 ID 的映射"""
        self._line_op_map.clear()
        lines = full_code.split("\n")
        
        for op in operations:
            op_lines = op.code.split("\n")
            for i, line in enumerate(lines):
                if line.strip() == op_lines[0].strip() and line.strip():
                    for j in range(len(op_lines)):
                        self._line_op_map[i + j + 1] = op.op_id
                    break

    def get_op_for_line(self, line_number: int) -> str:
        """获取代码行对应的操作 ID"""
        return self._line_op_map.get(line_number)

    def get_current_code(self) -> str:
        """获取当前缓存的代码"""
        return self._cached_code

    def generate_minimal_update(self, component_name: str, new_params: dict) -> str:
        """
        生成最小化的参数更新代码片段 (用于增量修改)。
        
        Input:
            component_name: 组件名
            new_params: 新参数
            
        Output:
            str, 更新代码片段
        """
        lines = []
        for key, value in new_params.items():
            if key in ("name", "type", "chip"):
                continue
            lines.append(f'design.gds.qubits.options["{component_name}"]["{key}"] = {repr(value)}')
        return "\n".join(lines)
