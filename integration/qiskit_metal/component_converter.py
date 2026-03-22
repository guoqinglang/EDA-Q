"""
组件转换器: EDA-Q 组件 <-> Qiskit Metal QComponent 双向转换
===========================================================

支持的组件映射:
    EDA-Q Transmon       <-> Metal TransmonPocket / TransmonCross
    EDA-Q Xmon           <-> Metal TransmonCross
    EDA-Q CouplingLine   <-> Metal CoupledLineTee / RouteMeander
    EDA-Q ReadoutLine    <-> Metal ReadoutResonator / RouteMeander
    EDA-Q ControlLine    <-> Metal RoutePathfinder
    EDA-Q Chip           <-> Metal Design chip info
"""

import copy
import logging
from addict import Dict

logger = logging.getLogger(__name__)


class ComponentConverter:
    """
    EDA-Q 组件与 Qiskit Metal QComponent 之间的双向转换器。
    
    支持:
    - EDA-Q -> Metal: 将 EDA-Q options 转换为 Metal 的参数格式
    - Metal -> EDA-Q: 将 Metal QComponent 提取参数转换为 EDA-Q options
    """

    # EDA-Q 组件类型到 Metal 组件类型的映射
    EDAQ_TO_METAL_MAP = {
        # Qubits
        "Transmon":        "TransmonPocket",
        "TransmonSingle":  "TransmonPocket",
        "TransmonIBM":     "TransmonPocket",
        "TransmonInterdigital": "TransmonInterdigitated",
        "Xmon":            "TransmonCross",
        "XmonIBM":         "TransmonCross",
        "Circlemon":       "TransmonPocket",
        "StarQubit":       "StarQubit",
        # Coupling
        "CouplingLineStraight": "CoupledLineTee",
        "CouplingCavity":       "RouteMeander",
        "TunableCoupler":       "TunableCoupler01",
        # Readout
        "ReadoutArrow":    "ReadoutResonator",
        "ReadoutCavity":   "RouteMeander",
        # Control
        "ChargeLine":      "RoutePathfinder",
        "ControlLine":     "RoutePathfinder",
    }

    # Metal 组件类型到 EDA-Q 组件类型的反向映射
    METAL_TO_EDAQ_MAP = {v: k for k, v in EDAQ_TO_METAL_MAP.items()}

    # 单位转换: EDA-Q 使用 μm, Metal 使用 mm 字符串 (如 "0.5mm")
    EDAQ_UNIT_UM = 1.0
    METAL_UNIT_MM = 0.001  # 1 μm = 0.001 mm

    def __init__(self):
        """初始化组件转换器"""
        self._custom_mappings = {}

    def register_mapping(self, edaq_type: str, metal_type: str):
        """
        注册自定义组件类型映射。
        
        Input:
            edaq_type: str, EDA-Q 组件类型名
            metal_type: str, Metal 组件类型名
        """
        self._custom_mappings[edaq_type] = metal_type
        logger.info(f"已注册自定义映射: {edaq_type} <-> {metal_type}")

    def get_metal_type(self, edaq_type: str) -> str:
        """
        获取 EDA-Q 类型对应的 Metal 组件类型。
        
        Input:
            edaq_type: str, EDA-Q 组件类型名
            
        Output:
            str, 对应的 Metal 组件类型名
        """
        if edaq_type in self._custom_mappings:
            return self._custom_mappings[edaq_type]
        return self.EDAQ_TO_METAL_MAP.get(edaq_type, None)

    def um_to_metal(self, value_um: float) -> str:
        """
        将 EDA-Q 的 μm 值转换为 Metal 的字符串格式 (如 "0.5mm")。
        
        Input:
            value_um: float, 以 μm 为单位的数值
            
        Output:
            str, Metal 格式的尺寸字符串
        """
        value_mm = value_um * self.METAL_UNIT_MM
        return f"{value_mm}mm"

    def metal_to_um(self, metal_str: str) -> float:
        """
        将 Metal 的字符串格式转换为 μm 值。
        
        Input:
            metal_str: str, Metal 格式的尺寸字符串 (如 "0.5mm", "500um")
            
        Output:
            float, 以 μm 为单位的数值
        """
        metal_str = str(metal_str).strip()
        if metal_str.endswith("mm"):
            return float(metal_str[:-2]) / self.METAL_UNIT_MM
        elif metal_str.endswith("um"):
            return float(metal_str[:-2])
        elif metal_str.endswith("nm"):
            return float(metal_str[:-2]) * 0.001
        else:
            try:
                return float(metal_str)
            except ValueError:
                logger.warning(f"无法解析 Metal 尺寸字符串: {metal_str}")
                return 0.0

    # =====================================================================
    # EDA-Q -> Metal 转换
    # =====================================================================

    def edaq_qubit_to_metal(self, qubit_ops: Dict) -> dict:
        """
        将 EDA-Q qubit 参数转换为 Metal TransmonPocket/TransmonCross 参数。
        
        Input:
            qubit_ops: Dict, EDA-Q qubit 选项
            
        Output:
            dict, Metal 组件参数 {type, name, options, pos}
        """
        edaq_type = qubit_ops.get("type", "Transmon")
        metal_type = self.get_metal_type(edaq_type)
        
        if metal_type is None:
            logger.warning(f"未找到 {edaq_type} 的 Metal 映射，使用 TransmonPocket")
            metal_type = "TransmonPocket"

        # 提取位置信息
        pos_x = qubit_ops.get("pos_x", 0)
        pos_y = qubit_ops.get("pos_y", 0)
        orientation = qubit_ops.get("orientation", 0)

        # 构建 Metal 参数
        metal_options = {}
        
        if metal_type == "TransmonPocket":
            metal_options = self._convert_transmon_to_pocket(qubit_ops)
        elif metal_type == "TransmonCross":
            metal_options = self._convert_xmon_to_cross(qubit_ops)
        elif metal_type == "TransmonInterdigitated":
            metal_options = self._convert_transmon_interdigitated(qubit_ops)
        else:
            metal_options = self._convert_generic_qubit(qubit_ops)

        return {
            "type": metal_type,
            "name": qubit_ops.get("name", "Q0"),
            "options": metal_options,
            "pos_x": self.um_to_metal(pos_x),
            "pos_y": self.um_to_metal(pos_y),
            "orientation": str(orientation),
        }

    def _convert_transmon_to_pocket(self, ops: Dict) -> dict:
        """转换 Transmon 参数到 TransmonPocket 格式"""
        metal_ops = {}
        
        # 几何参数映射
        param_map = {
            "pad_width": "pad_width",
            "pad_height": "pad_height",
            "pad_gap": "pad_gap",
            "pocket_width": "pocket_width",
            "pocket_height": "pocket_height",
            "cross_width": "cross_width",
            "cross_length": "cross_length",
            "cross_gap": "cross_gap",
        }
        
        for edaq_key, metal_key in param_map.items():
            if edaq_key in ops:
                metal_ops[metal_key] = self.um_to_metal(ops[edaq_key])
        
        # 连接引脚
        if "connection_pads" in ops:
            metal_ops["connection_pads"] = ops["connection_pads"]
        
        return metal_ops

    def _convert_xmon_to_cross(self, ops: Dict) -> dict:
        """转换 Xmon 参数到 TransmonCross 格式"""
        metal_ops = {}
        
        param_map = {
            "cross_width": "cross_width",
            "cross_length": "cross_length",
            "cross_gap": "cross_gap",
        }
        
        for edaq_key, metal_key in param_map.items():
            if edaq_key in ops:
                metal_ops[metal_key] = self.um_to_metal(ops[edaq_key])
        
        return metal_ops

    def _convert_transmon_interdigitated(self, ops: Dict) -> dict:
        """转换 TransmonInterdigital 参数"""
        metal_ops = {}
        param_map = {
            "finger_length": "finger_length",
            "finger_count": "finger_count",
            "finger_spacing": "finger_spacing",
        }
        for edaq_key, metal_key in param_map.items():
            if edaq_key in ops:
                if isinstance(ops[edaq_key], (int, float)) and edaq_key != "finger_count":
                    metal_ops[metal_key] = self.um_to_metal(ops[edaq_key])
                else:
                    metal_ops[metal_key] = str(ops[edaq_key])
        return metal_ops

    def _convert_generic_qubit(self, ops: Dict) -> dict:
        """通用 qubit 参数转换"""
        metal_ops = {}
        for key, value in ops.items():
            if key in ("name", "type", "chip", "pos_x", "pos_y", "orientation"):
                continue
            if isinstance(value, (int, float)):
                metal_ops[key] = self.um_to_metal(value)
            else:
                metal_ops[key] = value
        return metal_ops

    def edaq_coupling_to_metal(self, cpl_ops: Dict) -> dict:
        """
        将 EDA-Q coupling line 参数转换为 Metal 路由参数。
        
        Input:
            cpl_ops: Dict, EDA-Q 耦合线选项
            
        Output:
            dict, Metal 组件参数
        """
        edaq_type = cpl_ops.get("type", "CouplingLineStraight")
        metal_type = self.get_metal_type(edaq_type)
        
        if metal_type is None:
            metal_type = "CoupledLineTee"

        metal_options = {}
        
        # 路径/位置转换
        if "pos" in cpl_ops:
            path_points = cpl_ops["pos"]
            if isinstance(path_points, (list, tuple)) and len(path_points) >= 2:
                metal_options["pin_inputs"] = {
                    "start_pin": {"component": "", "pin": ""},
                    "end_pin": {"component": "", "pin": ""}
                }
        
        # 宽度/间距参数
        width_params = ["width", "gap", "coupling_length", "coupling_gap"]
        for param in width_params:
            if param in cpl_ops:
                metal_options[param] = self.um_to_metal(cpl_ops[param])

        return {
            "type": metal_type,
            "name": cpl_ops.get("name", "CPL0"),
            "options": metal_options,
        }

    def edaq_readout_to_metal(self, rdl_ops: Dict) -> dict:
        """
        将 EDA-Q readout line 参数转换为 Metal 谐振腔参数。
        
        Input:
            rdl_ops: Dict, EDA-Q 读出线选项
            
        Output:
            dict, Metal 组件参数
        """
        edaq_type = rdl_ops.get("type", "ReadoutArrow")
        metal_type = self.get_metal_type(edaq_type)
        
        if metal_type is None:
            metal_type = "ReadoutResonator"

        metal_options = {}
        
        length_params = ["total_length", "coupling_length", "readout_width", "readout_gap"]
        for param in length_params:
            if param in rdl_ops:
                metal_options[param] = self.um_to_metal(rdl_ops[param])

        return {
            "type": metal_type,
            "name": rdl_ops.get("name", "RDL0"),
            "options": metal_options,
        }

    # =====================================================================
    # Metal -> EDA-Q 转换
    # =====================================================================

    def metal_qubit_to_edaq(self, metal_component, target_type: str = None) -> Dict:
        """
        将 Metal QComponent 转换为 EDA-Q qubit 参数。
        
        Input:
            metal_component: Metal QComponent 实例或参数字典
            target_type: str, 目标 EDA-Q 类型 (如不指定则自动推断)
            
        Output:
            Dict, EDA-Q qubit 选项
        """
        edaq_ops = Dict()
        
        # 从 Metal 组件提取参数
        if hasattr(metal_component, 'options'):
            metal_opts = dict(metal_component.options)
            component_type = metal_component.__class__.__name__
        elif isinstance(metal_component, dict):
            metal_opts = metal_component.get("options", metal_component)
            component_type = metal_component.get("type", "TransmonPocket")
        else:
            logger.warning("无法识别的 Metal 组件格式")
            return edaq_ops

        # 确定 EDA-Q 类型
        if target_type:
            edaq_ops["type"] = target_type
        else:
            edaq_ops["type"] = self.METAL_TO_EDAQ_MAP.get(component_type, "Transmon")

        # 转换几何参数（Metal 字符串 -> EDA-Q 数值 μm）
        for key, value in metal_opts.items():
            if isinstance(value, str) and any(value.endswith(u) for u in ("mm", "um", "nm")):
                edaq_ops[key] = self.metal_to_um(value)
            elif isinstance(value, (int, float)):
                edaq_ops[key] = value
            else:
                edaq_ops[key] = value

        # 位置信息
        if hasattr(metal_component, 'parse_options'):
            try:
                parsed = metal_component.parse_options()
                if 'pos_x' in parsed:
                    edaq_ops["pos_x"] = self.metal_to_um(parsed['pos_x'])
                if 'pos_y' in parsed:
                    edaq_ops["pos_y"] = self.metal_to_um(parsed['pos_y'])
            except Exception:
                pass

        return edaq_ops

    # =====================================================================
    # 批量转换
    # =====================================================================

    def convert_all_qubits_to_metal(self, qubits_ops: Dict) -> list:
        """
        批量将所有 EDA-Q qubit 转换为 Metal 格式。
        
        Input:
            qubits_ops: Dict, EDA-Q 的所有 qubit 选项 {name: ops}
            
        Output:
            list, Metal 组件参数列表
        """
        metal_components = []
        for name, ops in qubits_ops.items():
            if not isinstance(ops, dict):
                continue
            ops_copy = copy.deepcopy(ops)
            ops_copy["name"] = name
            metal_comp = self.edaq_qubit_to_metal(Dict(ops_copy))
            metal_components.append(metal_comp)
        return metal_components

    def convert_all_couplings_to_metal(self, cpls_ops: Dict) -> list:
        """批量将所有 EDA-Q coupling line 转换为 Metal 格式。"""
        metal_components = []
        for name, ops in cpls_ops.items():
            if not isinstance(ops, dict):
                continue
            ops_copy = copy.deepcopy(ops)
            ops_copy["name"] = name
            metal_comp = self.edaq_coupling_to_metal(Dict(ops_copy))
            metal_components.append(metal_comp)
        return metal_components

    def convert_edaq_design_to_metal(self, design_ops: Dict) -> dict:
        """
        将完整的 EDA-Q 设计转换为 Metal 设计参数。
        
        Input:
            design_ops: Dict, 完整的 EDA-Q 设计选项
            
        Output:
            dict, Metal 设计参数包含所有组件
        """
        metal_design = {
            "chip_info": {},
            "qubits": [],
            "coupling_lines": [],
            "readout_lines": [],
            "control_lines": [],
        }

        # 芯片信息
        gds_ops = design_ops.get("gds", {})
        if "chips" in gds_ops:
            for chip_name, chip_ops in gds_ops["chips"].items():
                metal_design["chip_info"][chip_name] = {
                    "size_x": self.um_to_metal(chip_ops.get("width", 10000)),
                    "size_y": self.um_to_metal(chip_ops.get("height", 10000)),
                }

        # Qubits
        if "qubits" in gds_ops:
            metal_design["qubits"] = self.convert_all_qubits_to_metal(gds_ops["qubits"])

        # Coupling lines
        if "coupling_lines" in gds_ops:
            metal_design["coupling_lines"] = self.convert_all_couplings_to_metal(gds_ops["coupling_lines"])

        # Readout lines
        if "readout_lines" in gds_ops:
            for name, ops in gds_ops["readout_lines"].items():
                if isinstance(ops, dict):
                    ops_copy = copy.deepcopy(ops)
                    ops_copy["name"] = name
                    metal_design["readout_lines"].append(
                        self.edaq_readout_to_metal(Dict(ops_copy))
                    )

        return metal_design
