"""
设计上下文提供器 (DesignContextProvider)
=========================================

将当前设计的完整状态构建为 AI 可理解的上下文信息。
让 AI 知道当前芯片有哪些 qubits、耦合线、参数等，
从而给出精准的设计建议和代码修改。
"""

import logging
from PyQt5.QtCore import QObject

logger = logging.getLogger(__name__)


class DesignContextProvider(QObject):
    """
    从 Design 对象提取上下文信息，构建 AI 可用的上下文字符串。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._design = None

    def set_design(self, design):
        """设置当前设计对象"""
        self._design = design

    def get_context(self) -> str:
        """
        获取当前设计的完整上下文描述。
        
        Output:
            str, AI 可理解的设计状态描述
        """
        if self._design is None:
            return "当前没有活跃的设计。"

        sections = []
        
        # 基础信息
        sections.append(self._get_basic_info())
        
        # 拓扑信息
        sections.append(self._get_topology_info())
        
        # Qubit 信息
        sections.append(self._get_qubit_info())
        
        # 耦合线信息
        sections.append(self._get_coupling_info())
        
        # 读出线/控制线信息
        sections.append(self._get_readout_control_info())
        
        # 芯片信息
        sections.append(self._get_chip_info())

        return "\n".join(s for s in sections if s)

    def get_brief_context(self) -> str:
        """获取简要上下文 (用于每次 AI 请求)"""
        if self._design is None:
            return "无活跃设计"

        parts = []
        
        try:
            if hasattr(self._design, 'topology') and self._design.topology:
                topo = self._design.topology
                if hasattr(topo, 'type') and topo.type:
                    parts.append(f"拓扑: {topo.type}")
                if hasattr(topo, 'graph') and topo.graph:
                    parts.append(f"节点数: {topo.graph.number_of_nodes()}, 边数: {topo.graph.number_of_edges()}")
        except Exception:
            pass

        try:
            if hasattr(self._design, 'gds') and self._design.gds:
                gds = self._design.gds
                if hasattr(gds, 'qubits') and gds.qubits:
                    q_opts = gds.qubits.options
                    if q_opts:
                        q_names = list(q_opts.keys())
                        parts.append(f"Qubits ({len(q_names)}): {', '.join(q_names[:5])}")
                        if len(q_names) > 5:
                            parts[-1] += f"... 等 {len(q_names)} 个"
                        # 获取类型
                        first_q = q_opts[q_names[0]]
                        if "type" in first_q:
                            parts.append(f"Qubit 类型: {first_q['type']}")

                if hasattr(gds, 'coupling_lines') and gds.coupling_lines:
                    c_opts = gds.coupling_lines.options
                    if c_opts:
                        parts.append(f"耦合线: {len(c_opts)} 条")
        except Exception:
            pass

        return "; ".join(parts) if parts else "设计为空"

    def _get_basic_info(self) -> str:
        lines = ["## 设计概览"]
        lines.append(f"- 设计对象: Design")
        return "\n".join(lines)

    def _get_topology_info(self) -> str:
        try:
            topo = getattr(self._design, 'topology', None)
            if not topo:
                return ""
            
            lines = ["## 拓扑信息"]
            if hasattr(topo, 'type') and topo.type:
                lines.append(f"- 类型: {topo.type}")
            if hasattr(topo, 'graph') and topo.graph:
                g = topo.graph
                lines.append(f"- 节点数: {g.number_of_nodes()}")
                lines.append(f"- 边数: {g.number_of_edges()}")
                nodes = list(g.nodes())
                if nodes:
                    lines.append(f"- 节点列表: {nodes}")
                edges = list(g.edges())
                if edges:
                    lines.append(f"- 边列表: {edges}")
            return "\n".join(lines)
        except Exception as e:
            logger.debug(f"获取拓扑信息失败: {e}")
            return ""

    def _get_qubit_info(self) -> str:
        try:
            gds = getattr(self._design, 'gds', None)
            if not gds or not hasattr(gds, 'qubits') or not gds.qubits:
                return ""

            opts = gds.qubits.options
            if not opts:
                return ""

            lines = [f"## Qubit 信息 ({len(opts)} 个)"]
            for name, params in opts.items():
                param_str = ", ".join(f"{k}={v}" for k, v in params.items() 
                                      if k in ("type", "pos_x", "pos_y", "pad_width", 
                                                "pad_height", "pad_gap"))
                lines.append(f"- {name}: {param_str}")
            return "\n".join(lines)
        except Exception as e:
            logger.debug(f"获取 Qubit 信息失败: {e}")
            return ""

    def _get_coupling_info(self) -> str:
        try:
            gds = getattr(self._design, 'gds', None)
            if not gds or not hasattr(gds, 'coupling_lines') or not gds.coupling_lines:
                return ""

            opts = gds.coupling_lines.options
            if not opts:
                return ""

            lines = [f"## 耦合线信息 ({len(opts)} 条)"]
            for name, params in opts.items():
                q0 = params.get("qubit_name_0", "?")
                q1 = params.get("qubit_name_1", "?")
                cp_type = params.get("type", "?")
                lines.append(f"- {name}: {q0} <-> {q1} (类型: {cp_type})")
            return "\n".join(lines)
        except Exception as e:
            logger.debug(f"获取耦合线信息失败: {e}")
            return ""

    def _get_readout_control_info(self) -> str:
        parts = []
        try:
            gds = getattr(self._design, 'gds', None)
            if not gds:
                return ""

            if hasattr(gds, 'readout_lines') and gds.readout_lines:
                r_opts = gds.readout_lines.options
                if r_opts:
                    parts.append(f"## 读出线 ({len(r_opts)} 条)")
                    for name in r_opts:
                        parts.append(f"- {name}")

            if hasattr(gds, 'control_lines') and gds.control_lines:
                c_opts = gds.control_lines.options
                if c_opts:
                    parts.append(f"## 控制线 ({len(c_opts)} 条)")
                    for name in c_opts:
                        parts.append(f"- {name}")
        except Exception:
            pass
        return "\n".join(parts)

    def _get_chip_info(self) -> str:
        try:
            gds = getattr(self._design, 'gds', None)
            if not gds or not hasattr(gds, 'chips') or not gds.chips:
                return ""

            opts = gds.chips.options
            if not opts:
                return ""

            lines = [f"## 芯片信息"]
            for name, params in opts.items():
                w = params.get("width", "?")
                h = params.get("height", "?")
                lines.append(f"- {name}: {w} x {h} μm")
            return "\n".join(lines)
        except Exception:
            return ""

    def get_component_detail(self, component_name: str) -> str:
        """获取单个组件的详细参数"""
        try:
            gds = self._design.gds
            # 搜索各类组件
            for category in ['qubits', 'coupling_lines', 'readout_lines', 
                            'control_lines', 'chips']:
                comp = getattr(gds, category, None)
                if comp and hasattr(comp, 'options'):
                    opts = comp.options
                    if component_name in opts:
                        params = dict(opts[component_name])
                        lines = [f"组件: {component_name} (类别: {category})"]
                        for k, v in params.items():
                            lines.append(f"  {k}: {v}")
                        return "\n".join(lines)
        except Exception:
            pass
        return f"未找到组件: {component_name}"
