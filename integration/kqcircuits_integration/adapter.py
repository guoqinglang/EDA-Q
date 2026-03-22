"""
KQCircuits 主适配器
==================

提供 EDA-Q 与 KQCircuits 之间的高级集成接口:
    - 组件库访问和转换
    - 设计导入/导出
    - KQCircuits 元件生成
    - 仿真工作流集成
"""

import copy
import logging
from addict import Dict

from integration.kqcircuits_integration.component_library import KQCComponentLibrary

logger = logging.getLogger(__name__)


class KQCircuitsAdapter:
    """
    KQCircuits 集成适配器。
    
    提供 EDA-Q 和 KQCircuits 之间的完整桥接：
    - 导入 KQCircuits 组件到 EDA-Q
    - 将 EDA-Q 设计导出为 KQCircuits 格式
    - 利用 KQCircuits 参数化组件库
    - 访问 KQCircuits 仿真导出功能
    
    使用示例:
        adapter = KQCircuitsAdapter()
        adapter.list_components()
        adapter.import_qubit("Swissmon", {"arm_length": 300})
    """

    def __init__(self):
        """初始化 KQCircuits 适配器"""
        self.library = KQCComponentLibrary()
        self._edaq_design = None
        self._imported_components = {}
        logger.info("KQCircuits 适配器已初始化")

    @property
    def is_available(self) -> bool:
        """KQCircuits 是否可用"""
        return self.library.is_available

    # =====================================================================
    # 组件库访问
    # =====================================================================

    def list_components(self) -> dict:
        """列出所有可用的 KQCircuits 组件"""
        return self.library.list_all_components()

    def list_qubits(self) -> list:
        """列出可用的 qubit 类型"""
        return self.library.list_available_qubits()

    def list_couplers(self) -> list:
        """列出可用的 coupler 类型"""
        return self.library.list_available_couplers()

    # =====================================================================
    # 组件导入 (KQCircuits -> EDA-Q)
    # =====================================================================

    def import_qubit(self, kqc_type: str, params: dict, 
                     name: str = None) -> Dict:
        """
        从 KQCircuits 导入 qubit 到 EDA-Q 格式。
        
        Input:
            kqc_type: str, KQCircuits qubit 类型 (如 "Swissmon")
            params: dict, KQCircuits 参数
            name: str, EDA-Q 中的组件名称
            
        Output:
            Dict, EDA-Q 格式的 qubit 选项
        """
        edaq_ops = self.library.kqc_to_edaq_qubit(kqc_type, params)
        
        if name:
            edaq_ops["name"] = name
        
        comp_name = name or f"kqc_qubit_{len(self._imported_components)}"
        self._imported_components[comp_name] = {
            "category": "qubits",
            "kqc_type": kqc_type,
            "kqc_params": params,
            "edaq_ops": edaq_ops,
        }
        
        logger.info(f"已导入 KQCircuits qubit: {kqc_type} -> {edaq_ops.get('type', 'Transmon')}")
        return edaq_ops

    def import_coupler(self, kqc_type: str, params: dict, 
                       name: str = None) -> Dict:
        """
        从 KQCircuits 导入 coupler 到 EDA-Q 格式。
        
        Input:
            kqc_type: str, KQCircuits coupler 类型
            params: dict, KQCircuits 参数
            name: str, EDA-Q 中的组件名称
            
        Output:
            Dict, EDA-Q 格式的 coupling line 选项
        """
        edaq_ops = self.library.kqc_to_edaq_coupler(kqc_type, params)
        
        if name:
            edaq_ops["name"] = name
        
        comp_name = name or f"kqc_coupler_{len(self._imported_components)}"
        self._imported_components[comp_name] = {
            "category": "coupling_lines",
            "kqc_type": kqc_type,
            "kqc_params": params,
            "edaq_ops": edaq_ops,
        }
        
        logger.info(f"已导入 KQCircuits coupler: {kqc_type}")
        return edaq_ops

    def get_imported_components(self) -> dict:
        """获取所有已导入的组件"""
        return copy.deepcopy(self._imported_components)

    # =====================================================================
    # 设计转换
    # =====================================================================

    def from_edaq_design(self, edaq_design):
        """
        从 EDA-Q Design 初始化。
        
        Input:
            edaq_design: EDA-Q Design 对象
        """
        self._edaq_design = edaq_design
        return self

    def export_to_kqc(self) -> dict:
        """
        将当前 EDA-Q 设计导出为 KQCircuits 格式。
        
        Output:
            dict, KQCircuits 兼容的设计描述
        """
        if self._edaq_design is None:
            raise RuntimeError("未设置 EDA-Q Design")
        
        design_ops = self._edaq_design.extract_options()
        return self.library.convert_edaq_design_to_kqc(design_ops)

    def import_kqc_design(self, kqc_params: dict) -> Dict:
        """
        将 KQCircuits 设计参数导入为 EDA-Q 格式。
        
        Input:
            kqc_params: dict, KQCircuits 设计参数
            
        Output:
            Dict, EDA-Q 格式的设计选项
        """
        return self.library.import_kqc_chip_to_edaq(kqc_params)

    # =====================================================================
    # KQCircuits 元件直接生成
    # =====================================================================

    def create_element(self, element_type: str, params: dict = None,
                       cell_name: str = None):
        """
        直接创建 KQCircuits 元件。
        
        Input:
            element_type: str, KQCircuits 元件类型
            params: dict, 元件参数
            cell_name: str, cell 名称
            
        Output:
            KQCircuits Element 或参数字典
        """
        return self.library.create_kqc_element(element_type, params, cell_name)

    def export_element_gds(self, element_name: str, output_path: str):
        """导出 KQCircuits 元件为 GDS"""
        self.library.export_kqc_to_gds(element_name, output_path)

    # =====================================================================
    # 仿真导出
    # =====================================================================

    def export_for_simulation(self, element_type: str, params: dict,
                               sim_type: str = "eigenmode", 
                               output_dir: str = "./sim_export"):
        """
        导出 KQCircuits 仿真文件。
        
        Input:
            element_type: str, 元件类型
            params: dict, 元件参数
            sim_type: str, 仿真类型 ("eigenmode", "cross-section", "elmer")
            output_dir: str, 输出目录
        """
        self.library.export_simulation(element_type, params, sim_type, output_dir)

    # =====================================================================
    # 工具方法
    # =====================================================================

    def get_type_mapping(self) -> dict:
        """
        获取 KQCircuits <-> EDA-Q 类型映射表。
        
        Output:
            dict, 包含双向映射
        """
        return {
            "kqc_to_edaq": copy.deepcopy(self.library.KQC_TO_EDAQ_MAP),
            "edaq_to_kqc": copy.deepcopy(self.library.EDAQ_TO_KQC_MAP),
        }

    def get_param_mapping(self, kqc_type: str) -> dict:
        """
        获取指定 KQCircuits 类型的参数映射。
        
        Input:
            kqc_type: str, KQCircuits 组件类型
            
        Output:
            dict, 参数映射 {kqc_param: edaq_param}
        """
        return copy.deepcopy(self.library.PARAM_MAP.get(kqc_type, {}))

    def validate_import(self, component_name: str) -> dict:
        """
        验证导入的组件是否兼容。
        
        Input:
            component_name: str, 组件名称
            
        Output:
            dict, 验证结果
        """
        if component_name not in self._imported_components:
            return {"valid": False, "error": f"未找到组件: {component_name}"}

        comp = self._imported_components[component_name]
        result = {
            "valid": True,
            "kqc_type": comp["kqc_type"],
            "edaq_type": comp["edaq_ops"].get("type", "Unknown"),
            "mapped_params": len(comp["edaq_ops"]),
            "warnings": [],
        }

        # 检查是否有未映射的参数
        param_map = self.library.PARAM_MAP.get(comp["kqc_type"], {})
        for kqc_key in comp["kqc_params"]:
            if kqc_key not in param_map:
                result["warnings"].append(f"参数 '{kqc_key}' 无直接映射，已直接传递")

        return result
