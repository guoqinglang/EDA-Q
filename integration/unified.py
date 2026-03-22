"""
统一量子芯片设计平台
===================

UnifiedQuantumDesignPlatform 将 EDA-Q、Qiskit Metal、KLayout 和 KQCircuits 
整合为一个统一的量子芯片设计自动化 (QDA) 平台。

核心能力:
    1. 统一设计流程: 从拓扑设计到物理版图，使用最优后端
    2. 多后端组件库: 同时访问 EDA-Q、Metal、KQCircuits 的组件
    3. 增强的版图操作: 利用 KLayout 进行 DRC、布尔运算等
    4. 灵活的仿真管线: 通过 Metal 渲染器或 KQCircuits 导出到各种仿真器
    5. 跨平台格式互转: 在三个系统之间无缝转换设计数据
"""

import os
import copy
import logging
from addict import Dict

logger = logging.getLogger(__name__)


class UnifiedQuantumDesignPlatform:
    """
    统一量子芯片设计平台 (QDA - Quantum Design Automation)。
    
    整合 EDA-Q 原生功能与三大外部框架:
    - Qiskit Metal: IBM 的量子硬件设计工具
    - KLayout: 高性能版图编辑和 DRC
    - KQCircuits: IQM 的超导量子电路组件库
    
    使用示例:
    
        from integration.unified import UnifiedQuantumDesignPlatform
        
        # 创建统一平台
        platform = UnifiedQuantumDesignPlatform()
        
        # 从 EDA-Q Design 初始化
        platform.load_edaq_design(my_design)
        
        # 在 KLayout 中查看
        platform.view_in_klayout()
        
        # 执行 DRC
        results = platform.run_drc()
        
        # 同步到 Metal 进行仿真
        platform.sync_to_metal()
        platform.run_metal_lom_analysis(["Q0", "Q1"])
        
        # 使用 KQCircuits 组件
        platform.import_kqc_qubit("Swissmon", {"arm_length": 300})
    """

    def __init__(self, klayout_path: str = None):
        """
        初始化统一量子芯片设计平台。
        
        Input:
            klayout_path: str, KLayout 可执行文件路径 (可选)
        """
        # 延迟导入适配器
        self._metal_adapter = None
        self._klayout_adapter = None
        self._kqc_adapter = None
        self._klayout_path = klayout_path
        
        # 设计状态
        self._edaq_design = None
        self._design_ops = None
        
        # 可用性检查
        self._backend_status = {}
        self._check_backends()
        
        logger.info("统一量子芯片设计平台 (QDA) 已初始化")
        self._print_backend_status()

    def _check_backends(self):
        """检查各后端的可用性"""
        # Qiskit Metal
        try:
            import qiskit_metal
            self._backend_status["qiskit_metal"] = True
        except ImportError:
            self._backend_status["qiskit_metal"] = False

        # KLayout
        try:
            import klayout.db
            self._backend_status["klayout_api"] = True
        except ImportError:
            self._backend_status["klayout_api"] = False

        # KQCircuits
        try:
            from kqcircuits.elements.element import Element
            self._backend_status["kqcircuits"] = True
        except ImportError:
            self._backend_status["kqcircuits"] = False

        # EDA-Q (总是可用)
        self._backend_status["edaq"] = True

    def _print_backend_status(self):
        """打印后端状态"""
        status_map = {True: "可用", False: "未安装"}
        lines = [
            "━" * 50,
            "  QDA 量子芯片设计平台 - 后端状态",
            "━" * 50,
        ]
        for backend, available in self._backend_status.items():
            icon = "●" if available else "○"
            lines.append(f"  {icon} {backend}: {status_map[available]}")
        lines.append("━" * 50)
        
        status_text = "\n".join(lines)
        logger.info(status_text)
        print(status_text)

    # =====================================================================
    # 适配器懒加载
    # =====================================================================

    @property
    def metal(self):
        """获取 Metal 适配器"""
        if self._metal_adapter is None:
            from integration.qiskit_metal.adapter import QiskitMetalAdapter
            self._metal_adapter = QiskitMetalAdapter()
        return self._metal_adapter

    @property
    def klayout(self):
        """获取 KLayout 适配器"""
        if self._klayout_adapter is None:
            from integration.klayout_integration.adapter import KLayoutAdapter
            self._klayout_adapter = KLayoutAdapter(self._klayout_path)
        return self._klayout_adapter

    @property
    def kqc(self):
        """获取 KQCircuits 适配器"""
        if self._kqc_adapter is None:
            from integration.kqcircuits_integration.adapter import KQCircuitsAdapter
            self._kqc_adapter = KQCircuitsAdapter()
        return self._kqc_adapter

    @property
    def backend_status(self) -> dict:
        """获取后端可用状态"""
        return copy.deepcopy(self._backend_status)

    # =====================================================================
    # 设计管理
    # =====================================================================

    def load_edaq_design(self, edaq_design):
        """
        加载 EDA-Q Design 到平台。
        
        Input:
            edaq_design: EDA-Q Design 对象
        """
        self._edaq_design = edaq_design
        self._design_ops = edaq_design.extract_options()
        logger.info("已加载 EDA-Q Design")
        return self

    def load_design_options(self, design_ops: Dict):
        """
        从选项字典加载设计。
        
        Input:
            design_ops: Dict, EDA-Q Design 选项
        """
        self._design_ops = copy.deepcopy(design_ops)
        logger.info("已加载设计选项")
        return self

    def get_design_summary(self) -> dict:
        """
        获取当前设计摘要。
        
        Output:
            dict, 设计摘要信息
        """
        if self._design_ops is None:
            return {"status": "未加载设计"}

        gds = self._design_ops.get("gds", {})
        summary = {
            "qubits": len(gds.get("qubits", {})),
            "coupling_lines": len(gds.get("coupling_lines", {})),
            "readout_lines": len(gds.get("readout_lines", {})),
            "control_lines": len(gds.get("control_lines", {})),
            "chips": len(gds.get("chips", {})),
            "backends": self._backend_status,
        }

        if "topology" in self._design_ops:
            topo = self._design_ops["topology"]
            summary["topology_nodes"] = len(topo.get("positions", {}))
            summary["topology_edges"] = len(topo.get("edges", []))

        return summary

    # =====================================================================
    # KLayout 集成功能
    # =====================================================================

    def view_in_klayout(self, gds_path: str = None):
        """
        在 KLayout 中查看当前设计。
        
        Input:
            gds_path: str, GDS 文件路径 (可选，默认从 EDA-Q Design 生成)
        """
        if gds_path:
            self.klayout.view_gds(gds_path)
        elif self._edaq_design is not None:
            self.klayout.view_edaq_design(self._edaq_design)
        else:
            raise RuntimeError("请先加载设计或提供 GDS 路径")

    def run_drc(self, rules: list = None, custom_rules: dict = None) -> dict:
        """
        执行 DRC 设计规则检查。
        
        Input:
            rules: list, 要检查的规则名称列表
            custom_rules: dict, 自定义规则
            
        Output:
            dict, DRC 检查结果
        """
        if custom_rules:
            for name, rule in custom_rules.items():
                self.klayout.drc.add_rule(
                    name=name,
                    description=rule.get("description", name),
                    value=rule.get("value", 0),
                    layers=rule.get("layers"),
                    rule_type=rule.get("type", "min_dimension"),
                )

        if self._edaq_design is not None:
            results = self.klayout.run_drc(self._edaq_design, rules)
        else:
            raise RuntimeError("请先加载 EDA-Q Design")

        # 打印报告
        self.klayout.print_drc_report(results)
        return results

    def export_drc_script(self, output_path: str = "./quantum_chip.lydrc") -> str:
        """导出 KLayout DRC 脚本"""
        return self.klayout.export_drc_script(output_path)

    def analyze_layout(self, gds_path: str = None) -> dict:
        """
        分析布局。
        
        Input:
            gds_path: str, GDS 文件路径
            
        Output:
            dict, 布局分析结果
        """
        if gds_path:
            return self.klayout.analyze_layout(gds_path)
        elif self._edaq_design is not None:
            import tempfile
            temp = os.path.join(tempfile.gettempdir(), "edaq_analyze.gds")
            self._edaq_design.gds.save_gds(temp)
            return self.klayout.analyze_layout(temp)
        else:
            raise RuntimeError("请先加载设计或提供 GDS 路径")

    # =====================================================================
    # Qiskit Metal 集成功能
    # =====================================================================

    def sync_to_metal(self, design_name: str = "QDA_Design"):
        """
        将 EDA-Q 设计同步到 Qiskit Metal。
        
        Input:
            design_name: str, Metal Design 名称
            
        Output:
            Metal Design 对象
        """
        if self._edaq_design is not None:
            self.metal.from_edaq_design(self._edaq_design)
        elif self._design_ops is not None:
            self.metal.from_edaq_options(self._design_ops)
        else:
            raise RuntimeError("请先加载设计")

        return self.metal.sync_to_metal(design_name)

    def sync_from_metal(self) -> Dict:
        """
        从 Metal Design 同步回 EDA-Q。
        
        Output:
            Dict, EDA-Q 格式的设计选项
        """
        return self.metal.sync_from_metal()

    def import_metal_design(self, metal_design) -> Dict:
        """导入外部 Metal Design"""
        return self.metal.import_metal_design(metal_design)

    def run_metal_lom_analysis(self, component_names: list, **options) -> dict:
        """
        通过 Metal 运行 LOM 分析。
        
        Input:
            component_names: list, 要分析的组件名列表
            options: 分析参数
            
        Output:
            dict, 分析结果
        """
        return self.metal.run_lom_analysis(component_names, **options)

    def run_metal_epr_analysis(self, component_names: list, **options) -> dict:
        """通过 Metal 运行 EPR 分析"""
        return self.metal.run_epr_analysis(component_names, **options)

    def render_to_hfss(self, component_names: list = None, **options):
        """通过 Metal 渲染到 HFSS"""
        return self.metal.render_to_hfss(component_names, **options)

    def render_to_q3d(self, component_names: list = None, **options):
        """通过 Metal 渲染到 Q3D"""
        return self.metal.render_to_q3d(component_names, **options)

    def show_metal_gui(self):
        """打开 Metal GUI"""
        return self.metal.show_metal_gui()

    # =====================================================================
    # KQCircuits 集成功能
    # =====================================================================

    def list_kqc_components(self) -> dict:
        """列出所有 KQCircuits 可用组件"""
        return self.kqc.list_components()

    def import_kqc_qubit(self, kqc_type: str, params: dict, 
                          name: str = None) -> Dict:
        """
        从 KQCircuits 导入 qubit。
        
        Input:
            kqc_type: str, KQCircuits qubit 类型
            params: dict, 参数
            name: str, 组件名称
            
        Output:
            Dict, EDA-Q 格式的 qubit 选项
        """
        return self.kqc.import_qubit(kqc_type, params, name)

    def import_kqc_coupler(self, kqc_type: str, params: dict,
                            name: str = None) -> Dict:
        """从 KQCircuits 导入 coupler"""
        return self.kqc.import_coupler(kqc_type, params, name)

    def export_to_kqc(self) -> dict:
        """将 EDA-Q 设计导出为 KQCircuits 格式"""
        if self._edaq_design is not None:
            self.kqc.from_edaq_design(self._edaq_design)
        return self.kqc.export_to_kqc()

    def import_kqc_design(self, kqc_params: dict) -> Dict:
        """从 KQCircuits 设计参数导入"""
        return self.kqc.import_kqc_design(kqc_params)

    # =====================================================================
    # 跨平台工作流
    # =====================================================================

    def full_design_flow(self, topology_ops: dict = None, 
                          qubit_type: str = "Transmon",
                          backend: str = "edaq",
                          run_drc: bool = True,
                          export_gds: str = None) -> dict:
        """
        执行完整设计流程。
        
        Input:
            topology_ops: dict, 拓扑参数
            qubit_type: str, qubit 类型
            backend: str, 使用的后端 ("edaq", "metal", "kqc")
            run_drc: bool, 是否执行 DRC
            export_gds: str, GDS 输出路径 (None 表示不导出)
            
        Output:
            dict, 设计流程结果
        """
        results = {
            "backend": backend,
            "steps_completed": [],
        }

        # 步骤 1: 拓扑设计 (始终使用 EDA-Q)
        if topology_ops and self._edaq_design is not None:
            self._edaq_design.generate_topology(**topology_ops)
            results["steps_completed"].append("topology")

        # 步骤 2: 生成组件
        if backend == "edaq" and self._edaq_design is not None:
            self._edaq_design.generate_qubits_from_topo1(qubits_type=qubit_type)
            self._edaq_design.generate_coupling_lines_from_topo_and_qubits1()
            results["steps_completed"].append("components_edaq")
            
        elif backend == "metal":
            self.sync_to_metal()
            results["steps_completed"].append("components_metal")
            
        elif backend == "kqc":
            kqc_design = self.export_to_kqc()
            results["kqc_design"] = kqc_design
            results["steps_completed"].append("components_kqc")

        # 步骤 3: DRC 检查
        if run_drc and self._edaq_design is not None:
            try:
                drc_results = self.run_drc()
                results["drc"] = drc_results
                results["steps_completed"].append("drc")
            except Exception as e:
                results["drc_error"] = str(e)

        # 步骤 4: 导出 GDS
        if export_gds and self._edaq_design is not None:
            self._edaq_design.gds.save_gds(export_gds)
            results["gds_path"] = export_gds
            results["steps_completed"].append("gds_export")

        return results

    def cross_platform_export(self, output_dir: str = "./export") -> dict:
        """
        跨平台导出: 同时导出到 EDA-Q GDS、Metal、KQCircuits 格式。
        
        Input:
            output_dir: str, 输出目录
            
        Output:
            dict, 导出结果
        """
        os.makedirs(output_dir, exist_ok=True)
        results = {"output_dir": output_dir}

        # EDA-Q GDS
        if self._edaq_design is not None:
            gds_path = os.path.join(output_dir, "edaq_design.gds")
            try:
                self._edaq_design.gds.save_gds(gds_path)
                results["edaq_gds"] = gds_path
            except Exception as e:
                results["edaq_gds_error"] = str(e)

        # Metal 参数
        try:
            metal_params = self.metal._sync_params_only() if self._edaq_design else {}
            results["metal_params"] = metal_params
        except Exception as e:
            results["metal_params_error"] = str(e)

        # KQCircuits 参数
        try:
            if self._edaq_design:
                self.kqc.from_edaq_design(self._edaq_design)
                kqc_params = self.kqc.export_to_kqc()
                results["kqc_params"] = kqc_params
        except Exception as e:
            results["kqc_params_error"] = str(e)

        # KLayout 层属性文件
        try:
            lyp_path = os.path.join(output_dir, "quantum_chip.lyp")
            self.klayout.setup_quantum_chip_layers(lyp_path)
            results["layer_properties"] = lyp_path
        except Exception as e:
            results["lyp_error"] = str(e)

        # DRC 脚本
        try:
            drc_path = os.path.join(output_dir, "quantum_chip.lydrc")
            self.klayout.export_drc_script(drc_path)
            results["drc_script"] = drc_path
        except Exception as e:
            results["drc_script_error"] = str(e)

        logger.info(f"跨平台导出完成: {output_dir}")
        return results

    # =====================================================================
    # GDS 操作 (通过 KLayout)
    # =====================================================================

    def merge_gds(self, gds_paths: list, output_path: str):
        """合并多个 GDS 文件"""
        self.klayout.merge_gds(gds_paths, output_path)

    def boolean_op(self, gds_path: str, layer_a: tuple, layer_b: tuple,
                   operation: str = "AND", **kwargs):
        """对 GDS 层执行布尔运算"""
        return self.klayout.boolean_op(gds_path, layer_a, layer_b, operation, **kwargs)

    # =====================================================================
    # 配置和工具
    # =====================================================================

    def configure_drc_rules(self, rules: dict):
        """
        配置 DRC 规则。
        
        Input:
            rules: dict, 规则配置 {name: {description, value, layers, type}}
        """
        for name, rule in rules.items():
            self.klayout.drc.add_rule(
                name=name,
                description=rule.get("description", name),
                value=rule.get("value", 0),
                layers=rule.get("layers"),
                rule_type=rule.get("type", "min_dimension"),
            )

    def get_component_type_mapping(self) -> dict:
        """
        获取三个平台之间的组件类型映射。
        
        Output:
            dict, 映射表
        """
        return {
            "edaq_to_metal": self.metal.converter.EDAQ_TO_METAL_MAP,
            "metal_to_edaq": self.metal.converter.METAL_TO_EDAQ_MAP,
            "kqc_to_edaq": self.kqc.library.KQC_TO_EDAQ_MAP,
            "edaq_to_kqc": self.kqc.library.EDAQ_TO_KQC_MAP,
        }

    def install_missing_backends(self):
        """
        打印安装缺失后端的说明。
        """
        instructions = []
        
        if not self._backend_status.get("qiskit_metal"):
            instructions.append(
                "Qiskit Metal:\n"
                "  pip install qiskit-metal\n"
                "  或参考: https://qiskit.org/documentation/metal/"
            )
        
        if not self._backend_status.get("klayout_api"):
            instructions.append(
                "KLayout Python API:\n"
                "  pip install klayout\n"
                "  KLayout GUI: https://www.klayout.de/build.html"
            )
        
        if not self._backend_status.get("kqcircuits"):
            instructions.append(
                "KQCircuits:\n"
                "  pip install kqcircuits\n"
                "  或参考: https://github.com/iqm-finland/KQCircuits"
            )

        if not instructions:
            print("所有后端均已安装！")
        else:
            print("以下后端需要安装:\n")
            for inst in instructions:
                print(inst)
                print()
