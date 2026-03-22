"""
操作录制器 (OperationRecorder)
===============================

核心思路:
    GUI 上的每一步设计操作 (添加 qubit、修改参数、布线等) 都被录制为
    一条 Python 代码语句。这些语句构成一个有序的操作序列，可以：
    1. 实时生成完整的设计脚本
    2. 回放重建设计
    3. 支持撤销/重做
    4. 当用户在版图上拖拽/修改元器件时自动更新对应代码行
"""

import copy
import time
import logging
from collections import OrderedDict
from PyQt5.QtCore import QObject, pyqtSignal

logger = logging.getLogger(__name__)


class OperationRecord:
    """单条操作记录"""

    def __init__(self, op_id: str, op_type: str, code: str,
                 description: str = "", component_name: str = None,
                 params: dict = None):
        """
        Input:
            op_id: str, 唯一操作 ID
            op_type: str, 操作类型 (如 "add_qubit", "modify_param", "routing")
            code: str, 对应的 Python 代码
            description: str, 人类可读的描述
            component_name: str, 关联的组件名 (用于定位修改)
            params: dict, 操作参数快照
        """
        self.op_id = op_id
        self.op_type = op_type
        self.code = code
        self.description = description
        self.component_name = component_name
        self.params = params or {}
        self.timestamp = time.time()
        self.line_number = -1  # 在生成脚本中的行号

    def __repr__(self):
        return f"Op({self.op_id}: {self.op_type} -> {self.code[:50]}...)"


class OperationRecorder(QObject):
    """
    操作录制器：记录所有设计操作并转换为 Python 代码。
    
    信号:
        operation_recorded: 新操作被录制时发出
        operation_modified: 操作被修改时发出 (如修改组件参数)
        operation_removed: 操作被移除时发出
        code_changed: 完整代码发生变化时发出
    """
    operation_recorded = pyqtSignal(object)   # OperationRecord
    operation_modified = pyqtSignal(str)      # op_id
    operation_removed = pyqtSignal(str)       # op_id
    code_changed = pyqtSignal()               # 代码有变化

    # 操作类型常量
    OP_INIT_DESIGN = "init_design"
    OP_GENERATE_TOPOLOGY = "generate_topology"
    OP_ADD_CHIP = "add_chip"
    OP_ADD_QUBIT = "add_qubit"
    OP_GENERATE_QUBITS = "generate_qubits"
    OP_ADD_COUPLING = "add_coupling"
    OP_GENERATE_COUPLINGS = "generate_couplings"
    OP_ADD_READOUT = "add_readout"
    OP_GENERATE_READOUTS = "generate_readouts"
    OP_ADD_CONTROL = "add_control"
    OP_ROUTING = "routing"
    OP_ADD_AIR_BRIDGE = "add_air_bridge"
    OP_MODIFY_PARAM = "modify_param"
    OP_DELETE_COMPONENT = "delete_component"
    OP_MOVE_COMPONENT = "move_component"
    OP_SAVE_GDS = "save_gds"
    OP_CUSTOM = "custom"

    def __init__(self):
        super().__init__()
        self._operations = OrderedDict()  # op_id -> OperationRecord
        self._counter = 0
        self._component_op_map = {}  # component_name -> [op_ids]
        self._recording = True  # 是否正在录制

    @property
    def is_recording(self) -> bool:
        return self._recording

    def start_recording(self):
        """开始录制"""
        self._recording = True

    def pause_recording(self):
        """暂停录制 (执行代码回放时暂停，避免循环录制)"""
        self._recording = False

    def clear(self):
        """清空所有录制"""
        self._operations.clear()
        self._component_op_map.clear()
        self._counter = 0
        self.code_changed.emit()

    def _next_id(self) -> str:
        self._counter += 1
        return f"op_{self._counter:04d}"

    # =================================================================
    # 录制各类操作
    # =================================================================

    def record(self, op_type: str, code: str, description: str = "",
               component_name: str = None, params: dict = None) -> str:
        """
        录制一条操作。
        
        Input:
            op_type: 操作类型
            code: Python 代码字符串
            description: 描述
            component_name: 关联组件名
            params: 参数快照
            
        Output:
            str, 操作 ID
        """
        if not self._recording:
            return None

        op_id = self._next_id()
        record = OperationRecord(
            op_id=op_id,
            op_type=op_type,
            code=code,
            description=description,
            component_name=component_name,
            params=params,
        )
        self._operations[op_id] = record

        if component_name:
            self._component_op_map.setdefault(component_name, []).append(op_id)

        self.operation_recorded.emit(record)
        self.code_changed.emit()
        logger.debug(f"录制操作: {op_id} - {description}")
        return op_id

    def record_init(self):
        """录制设计初始化"""
        return self.record(
            self.OP_INIT_DESIGN,
            "from api.design import Design\nfrom addict import Dict\n\ndesign = Design()",
            "初始化设计",
        )

    def record_topology(self, topo_type: str, params: dict):
        """录制拓扑生成"""
        params_str = ", ".join(f"{k}={repr(v)}" for k, v in params.items())
        code = f"design.generate_topology({params_str})"
        return self.record(
            self.OP_GENERATE_TOPOLOGY, code,
            f"生成拓扑: {topo_type}", params=params,
        )

    def record_add_chip(self, chip_name: str, chip_type: str, geometric_ops: dict = None):
        """录制添加芯片"""
        if geometric_ops:
            geo_str = f", geometric_ops=Dict({repr(dict(geometric_ops))})"
        else:
            geo_str = ""
        code = f'design.add_chip(chip_name="{chip_name}", chip_type="{chip_type}"{geo_str})'
        return self.record(
            self.OP_ADD_CHIP, code,
            f"添加芯片: {chip_name}", component_name=chip_name,
            params={"chip_name": chip_name, "chip_type": chip_type},
        )

    def record_generate_qubits(self, qubits_type: str, chip_name: str = "chip0",
                                 dist: float = 2000):
        """录制从拓扑生成 qubits"""
        code = (f'design.generate_qubits_from_topo1('
                f'qubits_type="{qubits_type}", chip_name="{chip_name}", dist={dist})')
        return self.record(
            self.OP_GENERATE_QUBITS, code,
            f"生成 Qubits: {qubits_type}",
            params={"qubits_type": qubits_type, "chip_name": chip_name, "dist": dist},
        )

    def record_generate_couplings(self, cpls_type: str = "CouplingLineStraight",
                                    chip_name: str = "chip0"):
        """录制生成耦合线"""
        code = (f'design.generate_coupling_lines_from_topo_and_qubits1('
                f'cpls_type="{cpls_type}", chip_name="{chip_name}")')
        return self.record(
            self.OP_GENERATE_COUPLINGS, code,
            f"生成耦合线: {cpls_type}",
            params={"cpls_type": cpls_type, "chip_name": chip_name},
        )

    def record_add_coupling(self, q0_name: str, q1_name: str, cp_type: str = "CouplingLineStraight",
                              chip: str = "chip0", **kwargs):
        """录制添加单条耦合线"""
        cpl_name = f"cpl_{q0_name}_{q1_name}"
        code = (f'design.add_cpl(q0_name="{q0_name}", q1_name="{q1_name}", '
                f'cp_type="{cp_type}", chip="{chip}")')
        return self.record(
            self.OP_ADD_COUPLING, code,
            f"添加耦合线: {q0_name}-{q1_name}",
            component_name=cpl_name,
            params={"q0_name": q0_name, "q1_name": q1_name, "cp_type": cp_type},
        )

    def record_routing(self, routing_type: str, params: dict):
        """录制布线操作"""
        params_str = ", ".join(f"{k}={repr(v)}" for k, v in params.items())
        code = f"design.routing({params_str})"
        return self.record(
            self.OP_ROUTING, code,
            f"自动布线: {routing_type}", params=params,
        )

    def record_modify_param(self, component_name: str, param_name: str, 
                              old_value, new_value, component_category: str = "qubits"):
        """
        录制修改组件参数。
        这是实现"版图修改同步到代码"的核心方法。
        """
        code = (f'# 修改 {component_name} 的 {param_name}\n'
                f'ops = design.gds.{component_category}.options\n'
                f'ops["{component_name}"]["{param_name}"] = {repr(new_value)}\n'
                f'design.gds.{component_category}.inject_options(ops)')
        return self.record(
            self.OP_MODIFY_PARAM, code,
            f"修改 {component_name}.{param_name}: {old_value} -> {new_value}",
            component_name=component_name,
            params={"param_name": param_name, "old_value": old_value, "new_value": new_value},
        )

    def record_move_component(self, component_name: str, new_x: float, new_y: float,
                               component_category: str = "qubits"):
        """录制移动元器件（拖拽重组）"""
        code = (f'# 移动 {component_name} 到 ({new_x}, {new_y})\n'
                f'ops = design.gds.{component_category}.options\n'
                f'ops["{component_name}"]["pos_x"] = {new_x}\n'
                f'ops["{component_name}"]["pos_y"] = {new_y}\n'
                f'design.gds.{component_category}.inject_options(ops)')
        return self.record(
            self.OP_MOVE_COMPONENT, code,
            f"移动 {component_name} -> ({new_x}, {new_y})",
            component_name=component_name,
            params={"pos_x": new_x, "pos_y": new_y},
        )

    def record_save_gds(self, path: str):
        """录制保存 GDS"""
        code = f'design.gds.save_gds("{path}")'
        return self.record(self.OP_SAVE_GDS, code, f"保存 GDS: {path}")

    def record_custom(self, code: str, description: str = "自定义操作"):
        """录制自定义代码"""
        return self.record(self.OP_CUSTOM, code, description)

    # =================================================================
    # 操作修改 (当用户在版图上修改元器件)
    # =================================================================

    def update_component_ops(self, component_name: str, new_params: dict, 
                              component_category: str = "qubits"):
        """
        当元器件在版图上被修改时，更新其关联的代码。
        
        这实现了"前端版图改变 → 代码随之改变"的核心逻辑。
        """
        if component_name not in self._component_op_map:
            return

        # 找到该组件最后一个修改参数的操作
        op_ids = self._component_op_map[component_name]
        
        # 生成新的参数设置代码
        params_lines = []
        for param_name, param_value in new_params.items():
            if param_name in ("name", "type", "chip"):
                continue
            params_lines.append(
                f'ops["{component_name}"]["{param_name}"] = {repr(param_value)}'
            )
        
        if not params_lines:
            return

        new_code = (
            f'# 更新 {component_name} 参数\n'
            f'ops = design.gds.{component_category}.options\n'
            + "\n".join(params_lines) + "\n"
            f'design.gds.{component_category}.inject_options(ops)'
        )

        # 查找是否已有该组件的 modify_param 操作
        existing_modify = None
        for op_id in reversed(op_ids):
            if op_id in self._operations:
                op = self._operations[op_id]
                if op.op_type == self.OP_MODIFY_PARAM:
                    existing_modify = op_id
                    break

        if existing_modify:
            # 更新现有操作的代码
            self._operations[existing_modify].code = new_code
            self._operations[existing_modify].params = new_params
            self._operations[existing_modify].timestamp = time.time()
            self.operation_modified.emit(existing_modify)
        else:
            # 添加新的修改操作
            self.record(
                self.OP_MODIFY_PARAM, new_code,
                f"更新 {component_name} 参数",
                component_name=component_name,
                params=new_params,
            )
        
        self.code_changed.emit()

    def remove_component_ops(self, component_name: str):
        """移除组件关联的所有操作"""
        if component_name not in self._component_op_map:
            return
        
        for op_id in self._component_op_map[component_name]:
            if op_id in self._operations:
                del self._operations[op_id]
                self.operation_removed.emit(op_id)
        
        del self._component_op_map[component_name]
        self.code_changed.emit()

    # =================================================================
    # 查询
    # =================================================================

    def get_all_operations(self) -> list:
        """获取所有操作记录 (有序)"""
        return list(self._operations.values())

    def get_operation(self, op_id: str) -> OperationRecord:
        """获取单条操作"""
        return self._operations.get(op_id)

    def get_component_operations(self, component_name: str) -> list:
        """获取某个组件的所有操作"""
        op_ids = self._component_op_map.get(component_name, [])
        return [self._operations[oid] for oid in op_ids if oid in self._operations]

    def get_operations_count(self) -> int:
        return len(self._operations)
