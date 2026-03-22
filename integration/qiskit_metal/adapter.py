"""
Qiskit Metal 主适配器
====================

提供 EDA-Q 与 Qiskit Metal 之间的高级接口:
    - 完整设计的双向转换
    - Metal Design 创建和管理
    - 组件同步
    - 仿真渲染管线
"""

import copy
import logging
from addict import Dict

from integration.qiskit_metal.component_converter import ComponentConverter
from integration.qiskit_metal.metal_renderer import MetalRendererBridge

logger = logging.getLogger(__name__)


class QiskitMetalAdapter:
    """
    Qiskit Metal 集成适配器。
    
    提供 EDA-Q 和 Qiskit Metal 之间的完整桥接：
    - 将 EDA-Q Design 转换为 Metal Design
    - 将 Metal Design 导入回 EDA-Q
    - 利用 Metal 的渲染器和分析工具
    - 同步两个系统的组件状态
    
    使用示例:
        adapter = QiskitMetalAdapter()
        adapter.from_edaq_design(edaq_design)
        adapter.sync_to_metal()
        adapter.render_to_hfss(["Q0", "Q1"])
    """

    def __init__(self):
        """初始化 Qiskit Metal 适配器"""
        self.converter = ComponentConverter()
        self.renderer = MetalRendererBridge()
        self._edaq_design = None
        self._metal_design = None
        self._metal_components = {}  # name -> Metal QComponent
        self._sync_state = {}  # 同步状态追踪
        logger.info("Qiskit Metal 适配器已初始化")

    @property
    def is_metal_available(self) -> bool:
        """Metal 是否可用"""
        return self.renderer.is_available

    @property
    def metal_design(self):
        """获取当前 Metal Design"""
        return self._metal_design

    # =====================================================================
    # EDA-Q -> Metal 转换
    # =====================================================================

    def from_edaq_design(self, edaq_design):
        """
        从 EDA-Q Design 对象初始化。
        
        Input:
            edaq_design: EDA-Q Design 对象
        """
        self._edaq_design = edaq_design
        logger.info("已加载 EDA-Q Design")
        return self

    def from_edaq_options(self, design_ops: Dict):
        """
        从 EDA-Q Design 选项字典初始化。
        
        Input:
            design_ops: Dict, EDA-Q Design 选项
        """
        self._edaq_options = copy.deepcopy(design_ops)
        logger.info("已加载 EDA-Q Design 选项")
        return self

    def sync_to_metal(self, design_name: str = "EDA-Q_Design"):
        """
        将 EDA-Q 设计同步到 Metal Design。
        
        创建 Metal Design 并添加所有已转换的组件。
        
        Input:
            design_name: str, Metal Design 名称
            
        Output:
            Metal Design 对象
        """
        if not self.renderer.is_available:
            logger.warning("Metal 不可用，仅执行参数转换")
            return self._sync_params_only()

        # 创建 Metal Design
        self._metal_design = self.renderer.create_metal_design(design_name)
        self.renderer.metal_design = self._metal_design

        # 获取 EDA-Q 设计参数
        if self._edaq_design is not None:
            design_ops = self._edaq_design.extract_options()
        else:
            design_ops = getattr(self, '_edaq_options', Dict())

        # 转换并添加组件
        metal_params = self.converter.convert_edaq_design_to_metal(design_ops)

        # 设置芯片大小
        for chip_name, chip_info in metal_params.get("chip_info", {}).items():
            if hasattr(self._metal_design, 'chips'):
                self._metal_design.chips.main.size.size_x = chip_info.get("size_x", "10mm")
                self._metal_design.chips.main.size.size_y = chip_info.get("size_y", "10mm")

        # 添加 Qubits
        for qubit_params in metal_params.get("qubits", []):
            comp = self.renderer.add_component_to_metal(qubit_params)
            if comp:
                self._metal_components[qubit_params["name"]] = comp

        # 添加 Coupling Lines
        for cpl_params in metal_params.get("coupling_lines", []):
            comp = self.renderer.add_component_to_metal(cpl_params)
            if comp:
                self._metal_components[cpl_params["name"]] = comp

        # 添加 Readout Lines
        for rdl_params in metal_params.get("readout_lines", []):
            comp = self.renderer.add_component_to_metal(rdl_params)
            if comp:
                self._metal_components[rdl_params["name"]] = comp

        logger.info(f"已同步 {len(self._metal_components)} 个组件到 Metal")
        return self._metal_design

    def _sync_params_only(self) -> dict:
        """仅同步参数（Metal 不可用时的降级方案）"""
        if self._edaq_design is not None:
            design_ops = self._edaq_design.extract_options()
        else:
            design_ops = getattr(self, '_edaq_options', Dict())
        
        return self.converter.convert_edaq_design_to_metal(design_ops)

    # =====================================================================
    # Metal -> EDA-Q 转换
    # =====================================================================

    def sync_from_metal(self) -> Dict:
        """
        从 Metal Design 同步回 EDA-Q 格式。
        
        Output:
            Dict, EDA-Q 兼容的设计选项
        """
        if not self.renderer.is_available or self._metal_design is None:
            raise RuntimeError("Metal Design 未就绪")

        edaq_ops = Dict()
        edaq_ops.gds.qubits = Dict()
        edaq_ops.gds.coupling_lines = Dict()
        edaq_ops.gds.readout_lines = Dict()

        # 遍历 Metal Design 中的所有组件
        for comp_name, comp in self._metal_design.components.items():
            comp_type = comp.__class__.__name__
            
            if comp_type in ("TransmonPocket", "TransmonCross", "TransmonInterdigitated"):
                edaq_ops.gds.qubits[comp_name] = self.converter.metal_qubit_to_edaq(comp)
            elif comp_type in ("CoupledLineTee", "RouteMeander"):
                edaq_ops.gds.coupling_lines[comp_name] = self.converter.metal_qubit_to_edaq(comp)

        logger.info(f"已从 Metal 同步回 {len(edaq_ops.gds.qubits)} 个 qubits")
        return edaq_ops

    def import_metal_design(self, metal_design) -> Dict:
        """
        导入外部 Metal Design。
        
        Input:
            metal_design: Qiskit Metal Design 对象
            
        Output:
            Dict, EDA-Q 兼容的设计选项
        """
        self._metal_design = metal_design
        self.renderer.metal_design = metal_design
        return self.sync_from_metal()

    # =====================================================================
    # 仿真接口
    # =====================================================================

    def render_to_hfss(self, component_names: list = None, **options):
        """渲染到 HFSS 进行电磁仿真"""
        return self.renderer.render_to_hfss(component_names, **options)

    def render_to_q3d(self, component_names: list = None, **options):
        """渲染到 Q3D 进行电容提取"""
        return self.renderer.render_to_q3d(component_names, **options)

    def export_metal_gds(self, path: str = "./metal_output.gds"):
        """通过 Metal 导出 GDS"""
        return self.renderer.export_to_gds(path)

    def run_lom_analysis(self, component_names: list, **options) -> dict:
        """运行 LOM 分析"""
        return self.renderer.run_lom_analysis(component_names, **options)

    def run_epr_analysis(self, component_names: list, **options) -> dict:
        """运行 EPR 分析"""
        return self.renderer.run_epr_analysis(component_names, **options)

    # =====================================================================
    # 工具方法
    # =====================================================================

    def show_metal_gui(self):
        """打开 Metal GUI 查看设计"""
        return self.renderer.get_metal_gui()

    def get_component_list(self) -> list:
        """获取已同步的组件列表"""
        return list(self._metal_components.keys())

    def get_conversion_report(self) -> dict:
        """
        获取转换报告，显示映射状态。
        
        Output:
            dict, 包含转换统计和状态
        """
        report = {
            "metal_available": self.is_metal_available,
            "total_components": len(self._metal_components),
            "components": {},
            "unmapped_types": [],
        }
        
        for name, comp in self._metal_components.items():
            report["components"][name] = {
                "metal_type": comp.__class__.__name__ if hasattr(comp, '__class__') else "unknown",
                "status": "synced",
            }
        
        return report
