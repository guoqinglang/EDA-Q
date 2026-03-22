"""
Metal 渲染器桥接: 利用 Qiskit Metal 的渲染系统
===============================================

支持:
    - HFSS 渲染导出 (电磁仿真)
    - Q3D 渲染导出 (电容提取)
    - GDS 渲染导出 (版图生成)
    - Lumped Element Analysis (集总元件分析)
    - EPR Analysis (能量参与比分析)
"""

import logging
from addict import Dict

logger = logging.getLogger(__name__)


class MetalRendererBridge:
    """
    桥接 Qiskit Metal 渲染器系统，用于从 EDA-Q 设计导出到各种仿真工具。
    """

    def __init__(self, metal_design=None):
        """
        初始化 Metal 渲染器桥接。
        
        Input:
            metal_design: Metal Design 对象 (可选，可后续设置)
        """
        self._metal_design = metal_design
        self._renderers = {}
        self._available = self._check_metal_available()

    def _check_metal_available(self) -> bool:
        """检查 Qiskit Metal 是否已安装"""
        try:
            import qiskit_metal
            return True
        except ImportError:
            logger.warning(
                "Qiskit Metal 未安装。请运行: pip install qiskit-metal\n"
                "部分功能将不可用，但转换功能仍可使用。"
            )
            return False

    @property
    def is_available(self) -> bool:
        """Metal 是否可用"""
        return self._available

    @property
    def metal_design(self):
        """获取 Metal Design 对象"""
        return self._metal_design

    @metal_design.setter
    def metal_design(self, design):
        """设置 Metal Design 对象"""
        self._metal_design = design

    def create_metal_design(self, name: str = "EDA-Q_Design") -> object:
        """
        创建新的 Qiskit Metal Design 对象。
        
        Input:
            name: str, 设计名称
            
        Output:
            Metal Design 对象
        """
        if not self._available:
            raise RuntimeError("Qiskit Metal 未安装")
        
        from qiskit_metal import MetalGUI, designs
        
        self._metal_design = designs.DesignPlanar(metadata={"design_name": name})
        logger.info(f"已创建 Metal Design: {name}")
        return self._metal_design

    def add_component_to_metal(self, component_params: dict):
        """
        将转换后的组件参数添加到 Metal Design。
        
        Input:
            component_params: dict, 由 ComponentConverter 转换后的参数
        """
        if not self._available:
            raise RuntimeError("Qiskit Metal 未安装")
        if self._metal_design is None:
            raise RuntimeError("请先创建或设置 Metal Design")

        comp_type = component_params.get("type")
        comp_name = component_params.get("name")
        comp_opts = component_params.get("options", {})

        # 动态导入 Metal 组件类
        component_class = self._resolve_metal_component(comp_type)
        if component_class is None:
            logger.error(f"无法找到 Metal 组件类: {comp_type}")
            return None

        # 添加位置信息到选项
        if "pos_x" in component_params:
            comp_opts["pos_x"] = component_params["pos_x"]
        if "pos_y" in component_params:
            comp_opts["pos_y"] = component_params["pos_y"]
        if "orientation" in component_params:
            comp_opts["orientation"] = component_params["orientation"]

        # 创建 Metal 组件
        try:
            metal_comp = component_class(self._metal_design, comp_name, options=comp_opts)
            logger.info(f"已添加 Metal 组件: {comp_name} ({comp_type})")
            return metal_comp
        except Exception as e:
            logger.error(f"添加 Metal 组件失败: {comp_name} - {e}")
            return None

    def _resolve_metal_component(self, comp_type: str):
        """
        根据类型名解析 Metal 组件类。
        
        Input:
            comp_type: str, Metal 组件类型名
            
        Output:
            Metal 组件类 或 None
        """
        if not self._available:
            return None

        # 尝试从常见模块导入
        search_modules = [
            "qiskit_metal.qlibrary.qubits",
            "qiskit_metal.qlibrary.couplers",
            "qiskit_metal.qlibrary.tlines",
            "qiskit_metal.qlibrary.terminations",
            "qiskit_metal.qlibrary",
        ]

        for module_path in search_modules:
            try:
                import importlib
                module = importlib.import_module(module_path)
                if hasattr(module, comp_type):
                    return getattr(module, comp_type)
            except (ImportError, AttributeError):
                continue

        return None

    # =====================================================================
    # 渲染器操作
    # =====================================================================

    def setup_hfss_renderer(self, **hfss_options):
        """
        配置 HFSS 渲染器。
        
        Input:
            hfss_options: HFSS 渲染器配置参数
        """
        if not self._available or self._metal_design is None:
            raise RuntimeError("Metal 未就绪")

        from qiskit_metal.renderers.renderer_ansys.hfss_renderer import QHFSSRenderer
        
        hfss = self._metal_design.renderers.hfss
        for key, value in hfss_options.items():
            if hasattr(hfss, key):
                setattr(hfss, key, value)
        
        self._renderers["hfss"] = hfss
        logger.info("HFSS 渲染器已配置")
        return hfss

    def setup_q3d_renderer(self, **q3d_options):
        """
        配置 Q3D 渲染器。
        
        Input:
            q3d_options: Q3D 渲染器配置参数
        """
        if not self._available or self._metal_design is None:
            raise RuntimeError("Metal 未就绪")

        q3d = self._metal_design.renderers.q3d
        for key, value in q3d_options.items():
            if hasattr(q3d, key):
                setattr(q3d, key, value)
        
        self._renderers["q3d"] = q3d
        logger.info("Q3D 渲染器已配置")
        return q3d

    def setup_gds_renderer(self, **gds_options):
        """
        配置 GDS 渲染器。
        
        Input:
            gds_options: GDS 渲染器配置参数
        """
        if not self._available or self._metal_design is None:
            raise RuntimeError("Metal 未就绪")

        gds = self._metal_design.renderers.gds
        for key, value in gds_options.items():
            if hasattr(gds, key):
                setattr(gds, key, value)
        
        self._renderers["gds"] = gds
        logger.info("GDS 渲染器已配置")
        return gds

    def render_to_hfss(self, component_names: list = None, open_pins: list = None):
        """
        渲染到 HFSS。
        
        Input:
            component_names: list, 要渲染的组件名列表 (None 表示全部)
            open_pins: list, 开放引脚列表
        """
        if "hfss" not in self._renderers:
            self.setup_hfss_renderer()
        
        hfss = self._renderers["hfss"]
        hfss.render_design(
            selection=component_names or [],
            open_pins=open_pins or []
        )
        logger.info("已渲染到 HFSS")

    def render_to_q3d(self, component_names: list = None, open_pins: list = None):
        """
        渲染到 Q3D。
        
        Input:
            component_names: list, 要渲染的组件名列表
            open_pins: list, 开放引脚列表
        """
        if "q3d" not in self._renderers:
            self.setup_q3d_renderer()
        
        q3d = self._renderers["q3d"]
        q3d.render_design(
            selection=component_names or [],
            open_pins=open_pins or []
        )
        logger.info("已渲染到 Q3D")

    def export_to_gds(self, path: str = "./metal_output.gds"):
        """
        通过 Metal GDS 渲染器导出 GDS。
        
        Input:
            path: str, GDS 文件输出路径
        """
        if "gds" not in self._renderers:
            self.setup_gds_renderer()
        
        gds = self._renderers["gds"]
        gds.export_to_gds(path)
        logger.info(f"已导出 Metal GDS: {path}")
        return path

    # =====================================================================
    # 分析工具
    # =====================================================================

    def run_lom_analysis(self, component_names: list, **analysis_options) -> dict:
        """
        运行 Lumped Oscillator Model (LOM) 分析。
        
        Input:
            component_names: list, 要分析的组件名列表
            analysis_options: 分析配置参数
            
        Output:
            dict, 分析结果 (频率、非谐性、耦合强度等)
        """
        if not self._available or self._metal_design is None:
            raise RuntimeError("Metal 未就绪")

        try:
            from qiskit_metal.analyses.quantization import LOManalysis
            
            lom = LOManalysis(self._metal_design, "q3d")
            
            # 配置仿真参数
            for key, value in analysis_options.items():
                if hasattr(lom.sim, key):
                    setattr(lom.sim, key, value)
            
            # 运行分析
            lom.sim.run(components=component_names)
            lom.sim.lumped_oscillator_all()
            
            results = {
                "capacitance_matrix": lom.sim.get_capacitance_matrix(),
                "frequencies": {},
                "anharmonicities": {},
            }
            
            logger.info("LOM 分析完成")
            return results
            
        except Exception as e:
            logger.error(f"LOM 分析失败: {e}")
            return {"error": str(e)}

    def run_epr_analysis(self, component_names: list, **analysis_options) -> dict:
        """
        运行 Energy Participation Ratio (EPR) 分析。
        
        Input:
            component_names: list, 要分析的组件名列表
            analysis_options: 分析配置参数
            
        Output:
            dict, EPR 分析结果
        """
        if not self._available or self._metal_design is None:
            raise RuntimeError("Metal 未就绪")

        try:
            from qiskit_metal.analyses.quantization import EPRanalysis
            
            epr = EPRanalysis(self._metal_design, "hfss")
            
            for key, value in analysis_options.items():
                if hasattr(epr.sim, key):
                    setattr(epr.sim, key, value)
            
            epr.sim.run(components=component_names)
            epr.sim.run_epr()
            
            results = {
                "frequencies": epr.get_frequencies(),
                "quality_factors": {},
            }
            
            logger.info("EPR 分析完成")
            return results
            
        except Exception as e:
            logger.error(f"EPR 分析失败: {e}")
            return {"error": str(e)}

    def get_metal_gui(self):
        """
        获取 Metal GUI 实例 (用于可视化)。
        
        Output:
            MetalGUI 实例
        """
        if not self._available or self._metal_design is None:
            raise RuntimeError("Metal 未就绪")
        
        from qiskit_metal import MetalGUI
        gui = MetalGUI(self._metal_design)
        return gui
