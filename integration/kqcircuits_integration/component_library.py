"""
KQCircuits 组件库桥接
====================

提供对 KQCircuits 超导量子电路组件库的访问和转换:
    - Qubit 类型 (Swissmon, Double Pads, etc.)
    - Coupler 类型
    - 电容器
    - 传输线
    - Airbridge
    - Flip-chip 组件
"""

import copy
import logging
from addict import Dict

logger = logging.getLogger(__name__)


class KQCComponentLibrary:
    """
    KQCircuits 组件库的 EDA-Q 桥接。
    
    提供对 KQCircuits 中所有组件的访问，并支持与 EDA-Q 格式的互转。
    """

    # KQCircuits 组件类型到 EDA-Q 组件类型的映射
    KQC_TO_EDAQ_MAP = {
        # Qubits
        "Swissmon":              "Transmon",
        "DoublePads":            "Transmon",
        "SingleIslandQubit":     "TransmonSingle",
        # Couplers
        "CouplerSimple":         "CouplingLineStraight",
        "CouplerTwinLine":       "CouplingCavity",
        "CouplerFluxLobe":       "TunableCoupler",
        # Capacitors
        "FingerCapacitor":       "Capacitor",
        "GapCapacitor":          "Capacitor",
        # Airbridge
        "Airbridge":             "AirBridge",
        "AirbridgeConnection":   "AirBridge",
        # Flip-chip
        "FlipChipConnector":     "IndiumBump",
        # Transmission lines
        "WaveguideCoplanar":     "TransmissionLine",
        "WaveguideComposite":    "TransmissionLine",
    }

    # EDA-Q 到 KQCircuits 的反向映射
    EDAQ_TO_KQC_MAP = {
        "Transmon":              "Swissmon",
        "TransmonSingle":        "SingleIslandQubit",
        "Xmon":                  "Swissmon",
        "CouplingLineStraight":  "CouplerSimple",
        "CouplingCavity":        "CouplerTwinLine",
        "TunableCoupler":        "CouplerFluxLobe",
        "AirBridge":             "Airbridge",
        "IndiumBump":            "FlipChipConnector",
    }

    # KQCircuits 组件参数到 EDA-Q 参数的映射
    PARAM_MAP = {
        # Swissmon 参数 -> Transmon 参数
        "Swissmon": {
            "arm_length":        "cross_length",
            "arm_width":         "cross_width",
            "gap":               "cross_gap",
            "island_r":          "island_radius",
            "cpl_width":         "coupling_width",
            "cpl_length":        "coupling_length",
            "cpl_gap":           "coupling_gap",
            "port_width":        "port_width",
        },
        # DoublePads 参数 -> Transmon 参数
        "DoublePads": {
            "pad_a_width":       "pad_width",
            "pad_a_height":      "pad_height",
            "pad_b_width":       "pad_width_b",
            "pad_b_height":      "pad_height_b",
            "pad_gap":           "pad_gap",
        },
        # CouplerSimple 参数
        "CouplerSimple": {
            "finger_length":     "coupling_length",
            "finger_gap":        "coupling_gap",
            "finger_width":      "width",
        },
    }

    def __init__(self):
        """初始化组件库桥接"""
        self._kqc_available = self._check_kqc_available()
        self._custom_mappings = {}
        self._cached_components = {}

    def _check_kqc_available(self) -> bool:
        """检查 KQCircuits 是否已安装"""
        try:
            from kqcircuits.elements.element import Element
            return True
        except ImportError:
            logger.info(
                "KQCircuits 未安装。请参考: https://github.com/iqm-finland/KQCircuits\n"
                "安装: pip install kqcircuits\n"
                "组件转换功能仍可使用，但无法直接生成 KQCircuits 元件。"
            )
            return False

    @property
    def is_available(self) -> bool:
        """KQCircuits 是否可用"""
        return self._kqc_available

    # =====================================================================
    # 组件列表
    # =====================================================================

    def list_available_qubits(self) -> list:
        """
        列出 KQCircuits 中可用的 qubit 类型。
        
        Output:
            list, qubit 类型名列表及描述
        """
        if not self._kqc_available:
            return self._list_known_qubits()

        try:
            from kqcircuits.qubits import qubit_classes
            return [
                {"name": name, "class": cls.__name__, "module": cls.__module__}
                for name, cls in qubit_classes.items()
            ]
        except Exception as e:
            logger.warning(f"获取 KQCircuits qubit 列表失败: {e}")
            return self._list_known_qubits()

    def _list_known_qubits(self) -> list:
        """返回已知的 KQCircuits qubit 类型列表"""
        return [
            {"name": "Swissmon", "description": "IQM 标准 Transmon qubit"},
            {"name": "DoublePads", "description": "双焊盘 Transmon qubit"},
            {"name": "SingleIslandQubit", "description": "单岛 qubit"},
        ]

    def list_available_couplers(self) -> list:
        """列出可用的 coupler 类型"""
        return [
            {"name": "CouplerSimple", "description": "简单耦合器"},
            {"name": "CouplerTwinLine", "description": "双线耦合器"},
            {"name": "CouplerFluxLobe", "description": "磁通耦合器"},
        ]

    def list_all_components(self) -> dict:
        """
        列出所有可用组件。
        
        Output:
            dict, 按类别分组的组件列表
        """
        return {
            "qubits": self.list_available_qubits(),
            "couplers": self.list_available_couplers(),
            "others": [
                {"name": "Airbridge", "description": "气桥"},
                {"name": "AirbridgeConnection", "description": "气桥连接"},
                {"name": "FlipChipConnector", "description": "翻转芯片连接器"},
                {"name": "FingerCapacitor", "description": "指状电容"},
                {"name": "WaveguideCoplanar", "description": "共面波导"},
            ],
        }

    # =====================================================================
    # KQCircuits -> EDA-Q 转换
    # =====================================================================

    def kqc_to_edaq_qubit(self, kqc_type: str, kqc_params: dict) -> Dict:
        """
        将 KQCircuits qubit 参数转换为 EDA-Q 格式。
        
        Input:
            kqc_type: str, KQCircuits qubit 类型
            kqc_params: dict, KQCircuits 参数
            
        Output:
            Dict, EDA-Q qubit 选项
        """
        edaq_ops = Dict()
        
        # 确定 EDA-Q 类型
        edaq_type = self.KQC_TO_EDAQ_MAP.get(kqc_type, "Transmon")
        edaq_ops["type"] = edaq_type

        # 参数映射
        param_map = self.PARAM_MAP.get(kqc_type, {})
        
        for kqc_key, kqc_value in kqc_params.items():
            if kqc_key in param_map:
                edaq_key = param_map[kqc_key]
                edaq_ops[edaq_key] = self._convert_kqc_value(kqc_value)
            else:
                # 未映射的参数直接传递
                edaq_ops[kqc_key] = self._convert_kqc_value(kqc_value)

        return edaq_ops

    def kqc_to_edaq_coupler(self, kqc_type: str, kqc_params: dict) -> Dict:
        """
        将 KQCircuits coupler 参数转换为 EDA-Q 格式。
        
        Input:
            kqc_type: str, KQCircuits coupler 类型
            kqc_params: dict, KQCircuits 参数
            
        Output:
            Dict, EDA-Q coupling line 选项
        """
        edaq_ops = Dict()
        edaq_type = self.KQC_TO_EDAQ_MAP.get(kqc_type, "CouplingLineStraight")
        edaq_ops["type"] = edaq_type

        param_map = self.PARAM_MAP.get(kqc_type, {})
        
        for kqc_key, kqc_value in kqc_params.items():
            if kqc_key in param_map:
                edaq_key = param_map[kqc_key]
                edaq_ops[edaq_key] = self._convert_kqc_value(kqc_value)
            else:
                edaq_ops[kqc_key] = self._convert_kqc_value(kqc_value)

        return edaq_ops

    def _convert_kqc_value(self, value):
        """
        转换 KQCircuits 参数值到 EDA-Q 格式。
        KQCircuits 使用 μm 单位，与 EDA-Q 一致。
        """
        if isinstance(value, (int, float)):
            return float(value)
        return value

    # =====================================================================
    # EDA-Q -> KQCircuits 转换
    # =====================================================================

    def edaq_to_kqc_qubit(self, edaq_ops: Dict) -> dict:
        """
        将 EDA-Q qubit 参数转换为 KQCircuits 格式。
        
        Input:
            edaq_ops: Dict, EDA-Q qubit 选项
            
        Output:
            dict, {type, params} KQCircuits 格式参数
        """
        edaq_type = edaq_ops.get("type", "Transmon")
        kqc_type = self.EDAQ_TO_KQC_MAP.get(edaq_type, "Swissmon")
        
        # 反向参数映射
        param_map = self.PARAM_MAP.get(kqc_type, {})
        reverse_map = {v: k for k, v in param_map.items()}
        
        kqc_params = {}
        for edaq_key, edaq_value in edaq_ops.items():
            if edaq_key in ("type", "name", "chip"):
                continue
            if edaq_key in reverse_map:
                kqc_params[reverse_map[edaq_key]] = edaq_value
            else:
                kqc_params[edaq_key] = edaq_value

        return {
            "type": kqc_type,
            "params": kqc_params,
        }

    # =====================================================================
    # 直接使用 KQCircuits 生成
    # =====================================================================

    def create_kqc_element(self, element_type: str, params: dict = None, 
                            cell_name: str = None):
        """
        直接创建 KQCircuits 元件。
        
        Input:
            element_type: str, KQCircuits 元件类型
            params: dict, 元件参数
            cell_name: str, cell 名称
            
        Output:
            KQCircuits Element 实例或参数字典 (如 KQC 不可用)
        """
        if not self._kqc_available:
            logger.warning("KQCircuits 不可用，返回参数字典")
            return {"type": element_type, "params": params or {}}

        try:
            import klayout.db as db
            from kqcircuits.util.layout_to_code import get_element_class
            
            layout = db.Layout()
            element_class = get_element_class(element_type)
            
            if element_class is None:
                raise ValueError(f"未找到 KQCircuits 元件: {element_type}")
            
            cell = element_class.create(layout, **(params or {}))
            
            if cell_name:
                cell.name = cell_name
            
            self._cached_components[cell_name or element_type] = cell
            return cell
            
        except Exception as e:
            logger.error(f"创建 KQCircuits 元件失败: {e}")
            return {"type": element_type, "params": params or {}, "error": str(e)}

    def export_kqc_to_gds(self, element_name: str, output_path: str):
        """
        将 KQCircuits 元件导出为 GDS。
        
        Input:
            element_name: str, 已创建的元件名称
            output_path: str, GDS 输出路径
        """
        if element_name not in self._cached_components:
            raise ValueError(f"未找到元件: {element_name}")

        cell = self._cached_components[element_name]
        
        if hasattr(cell, 'layout'):
            cell.layout().write(output_path)
            logger.info(f"已导出 KQCircuits GDS: {output_path}")
        else:
            raise RuntimeError("无法获取 layout 对象")

    # =====================================================================
    # 仿真导出
    # =====================================================================

    def export_simulation(self, element_type: str, params: dict, 
                          sim_type: str = "eigenmode", output_dir: str = "./sim_export"):
        """
        利用 KQCircuits 的仿真导出功能。
        
        Input:
            element_type: str, 元件类型
            params: dict, 元件参数
            sim_type: str, 仿真类型 ("eigenmode", "cross-section", "elmer")
            output_dir: str, 输出目录
        """
        if not self._kqc_available:
            raise RuntimeError("KQCircuits 不可用")

        try:
            if sim_type == "eigenmode":
                from kqcircuits.simulations.export.ansys.ansys_export import export_ansys
            elif sim_type == "elmer":
                from kqcircuits.simulations.export.elmer.elmer_export import export_elmer
            else:
                raise ValueError(f"不支持的仿真类型: {sim_type}")

            logger.info(f"正在导出 {sim_type} 仿真...")
            # 具体导出逻辑取决于 KQCircuits 版本
            
        except Exception as e:
            logger.error(f"仿真导出失败: {e}")
            raise

    # =====================================================================
    # 批量操作
    # =====================================================================

    def convert_edaq_design_to_kqc(self, design_ops: Dict) -> dict:
        """
        将完整 EDA-Q 设计转换为 KQCircuits 兼容格式。
        
        Input:
            design_ops: Dict, EDA-Q 完整设计选项
            
        Output:
            dict, KQCircuits 兼容的设计描述
        """
        kqc_design = {
            "qubits": [],
            "couplers": [],
            "waveguides": [],
            "airbridges": [],
        }

        gds_ops = design_ops.get("gds", {})

        # 转换 Qubits
        if "qubits" in gds_ops:
            for name, ops in gds_ops["qubits"].items():
                if isinstance(ops, dict):
                    kqc_qubit = self.edaq_to_kqc_qubit(Dict(ops))
                    kqc_qubit["name"] = name
                    kqc_design["qubits"].append(kqc_qubit)

        # 转换 Coupling Lines
        if "coupling_lines" in gds_ops:
            for name, ops in gds_ops["coupling_lines"].items():
                if isinstance(ops, dict):
                    kqc_type = self.EDAQ_TO_KQC_MAP.get(ops.get("type", ""), "CouplerSimple")
                    kqc_design["couplers"].append({
                        "name": name,
                        "type": kqc_type,
                        "params": dict(ops),
                    })

        return kqc_design

    def import_kqc_chip_to_edaq(self, kqc_chip_params: dict) -> Dict:
        """
        将 KQCircuits Chip 参数导入 EDA-Q。
        
        Input:
            kqc_chip_params: dict, KQCircuits Chip 参数
            
        Output:
            Dict, EDA-Q 兼容的设计选项
        """
        edaq_ops = Dict()
        edaq_ops.gds.qubits = Dict()
        edaq_ops.gds.coupling_lines = Dict()

        # 转换 qubits
        for qubit in kqc_chip_params.get("qubits", []):
            name = qubit.get("name", f"Q{len(edaq_ops.gds.qubits)}")
            edaq_ops.gds.qubits[name] = self.kqc_to_edaq_qubit(
                qubit.get("type", "Swissmon"),
                qubit.get("params", {})
            )
            edaq_ops.gds.qubits[name]["name"] = name

        # 转换 couplers
        for coupler in kqc_chip_params.get("couplers", []):
            name = coupler.get("name", f"CPL{len(edaq_ops.gds.coupling_lines)}")
            edaq_ops.gds.coupling_lines[name] = self.kqc_to_edaq_coupler(
                coupler.get("type", "CouplerSimple"),
                coupler.get("params", {})
            )
            edaq_ops.gds.coupling_lines[name]["name"] = name

        return edaq_ops
