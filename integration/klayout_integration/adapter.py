"""
KLayout 主适配器
================

提供 EDA-Q 与 KLayout 之间的高级集成接口:
    - GDS 文件操作 (通过 KLayout 引擎)
    - 布局查看和编辑
    - DRC 设计规则检查
    - 层管理
    - gdspy/gdstk <-> KLayout 格式转换
"""

import os
import copy
import logging
import tempfile
from addict import Dict

from integration.klayout_integration.viewer import KLayoutViewer
from integration.klayout_integration.drc import KLayoutDRC

logger = logging.getLogger(__name__)


class KLayoutAdapter:
    """
    KLayout 集成适配器。
    
    提供 EDA-Q 和 KLayout 之间的完整桥接：
    - 将 EDA-Q 的 gdspy GDS 转换为 KLayout 格式
    - 在 KLayout 中查看 EDA-Q 设计
    - 执行 DRC 检查
    - 利用 KLayout 的布局操作能力
    
    使用示例:
        adapter = KLayoutAdapter()
        adapter.view_edaq_design(edaq_design)
        drc_results = adapter.run_drc(edaq_design)
    """

    def __init__(self, klayout_path: str = None):
        """
        初始化 KLayout 适配器。
        
        Input:
            klayout_path: str, KLayout 可执行文件路径 (可选)
        """
        self.viewer = KLayoutViewer(klayout_path)
        self.drc = KLayoutDRC()
        self._temp_dir = tempfile.mkdtemp(prefix="edaq_klayout_")
        logger.info("KLayout 适配器已初始化")

    @property
    def is_available(self) -> bool:
        """KLayout 是否可用 (GUI 或 API)"""
        return self.viewer.is_gui_available or self.viewer.is_api_available

    # =====================================================================
    # 查看功能
    # =====================================================================

    def view_gds(self, gds_path: str):
        """在 KLayout 中查看 GDS 文件"""
        self.viewer.open_gds(gds_path)

    def view_edaq_design(self, edaq_design):
        """
        在 KLayout 中查看 EDA-Q 设计。
        
        Input:
            edaq_design: EDA-Q Design 对象
        """
        temp_gds = os.path.join(self._temp_dir, "edaq_view.gds")
        edaq_design.gds.save_gds(temp_gds)
        self.viewer.open_gds(temp_gds)

    def view_edaq_gds(self, edaq_gds):
        """
        在 KLayout 中查看 EDA-Q Gds 对象。
        
        Input:
            edaq_gds: EDA-Q Gds 对象
        """
        temp_gds = os.path.join(self._temp_dir, "edaq_gds_view.gds")
        edaq_gds.save_gds(temp_gds)
        self.viewer.open_gds(temp_gds)

    # =====================================================================
    # DRC 检查
    # =====================================================================

    def run_drc(self, edaq_design_or_gds, rules: list = None) -> dict:
        """
        对 EDA-Q 设计执行 DRC 检查。
        
        Input:
            edaq_design_or_gds: EDA-Q Design 或 Gds 对象，或 GDS 文件路径
            rules: list, 要检查的规则列表
            
        Output:
            dict, DRC 检查结果
        """
        if isinstance(edaq_design_or_gds, str):
            # 直接是文件路径
            return self.drc.check_gds(edaq_design_or_gds, rules)
        
        # EDA-Q 对象
        temp_gds = os.path.join(self._temp_dir, "edaq_drc.gds")
        
        if hasattr(edaq_design_or_gds, 'gds'):
            # Design 对象
            edaq_design_or_gds.gds.save_gds(temp_gds)
        elif hasattr(edaq_design_or_gds, 'save_gds'):
            # Gds 对象
            edaq_design_or_gds.save_gds(temp_gds)
        else:
            raise TypeError("不支持的输入类型")

        return self.drc.check_gds(temp_gds, rules)

    def print_drc_report(self, results: dict):
        """打印格式化的 DRC 报告"""
        print(self.drc.format_report(results))

    def export_drc_script(self, output_path: str = None) -> str:
        """导出 KLayout DRC 脚本"""
        return self.drc.generate_drc_script(output_path)

    # =====================================================================
    # GDS 操作
    # =====================================================================

    def convert_gdspy_to_klayout(self, gdspy_lib, output_path: str = None):
        """
        将 gdspy GdsLibrary 转换为 KLayout 格式。
        
        Input:
            gdspy_lib: gdspy.GdsLibrary 对象
            output_path: str, 输出路径 (可选)
            
        Output:
            KLayout Layout 对象 (如果 API 可用)
        """
        # 通过中间 GDS 文件进行转换
        temp_gds = output_path or os.path.join(self._temp_dir, "gdspy_to_klayout.gds")
        gdspy_lib.write_gds(temp_gds)
        
        if self.viewer.is_api_available:
            return self.viewer.load_gds(temp_gds)
        
        return temp_gds

    def convert_klayout_to_gdspy(self, klayout_layout_or_path):
        """
        将 KLayout Layout 转换为 gdspy GdsLibrary。
        
        Input:
            klayout_layout_or_path: KLayout Layout 对象或 GDS 文件路径
            
        Output:
            gdspy.GdsLibrary 对象
        """
        import gdspy
        
        if isinstance(klayout_layout_or_path, str):
            gds_path = klayout_layout_or_path
        else:
            # 保存 KLayout layout 到临时文件
            gds_path = os.path.join(self._temp_dir, "klayout_to_gdspy.gds")
            klayout_layout_or_path.write(gds_path)
        
        # 用 gdspy 读取
        gdspy_lib = gdspy.GdsLibrary(infile=gds_path)
        return gdspy_lib

    def merge_gds(self, gds_paths: list, output_path: str):
        """合并多个 GDS 文件"""
        self.viewer.merge_gds_files(gds_paths, output_path)

    def boolean_op(self, gds_path: str, layer_a: tuple, layer_b: tuple,
                   operation: str = "AND", **kwargs):
        """执行布尔运算"""
        return self.viewer.boolean_operation(gds_path, layer_a, layer_b, operation, **kwargs)

    # =====================================================================
    # 层管理
    # =====================================================================

    def get_layer_map(self, gds_path: str) -> dict:
        """
        获取 GDS 文件的层映射信息。
        
        Input:
            gds_path: str, GDS 文件路径
            
        Output:
            dict, 层映射 {(layer, datatype): name}
        """
        if not self.viewer.is_api_available:
            raise RuntimeError("KLayout API 不可用")

        self.viewer.load_gds(gds_path)
        layers = self.viewer.get_layer_info()
        
        layer_map = {}
        for li in layers:
            key = (li["layer"], li["datatype"])
            layer_map[key] = li.get("name", f"Layer_{li['layer']}_{li['datatype']}")
        
        return layer_map

    def create_layer_properties_file(self, layer_config: dict, output_path: str):
        """
        创建 KLayout 层属性文件 (.lyp)。
        
        Input:
            layer_config: dict, 层配置 {(layer, datatype): {color, fill, name}}
            output_path: str, 输出路径
        """
        lines = ['<?xml version="1.0" encoding="utf-8"?>',
                 '<layer-properties>']
        
        for (layer, dt), config in layer_config.items():
            color = config.get("color", "#ff0000")
            fill = config.get("fill", "solid")
            name = config.get("name", f"Layer {layer}/{dt}")
            visible = "true" if config.get("visible", True) else "false"
            
            lines.extend([
                ' <properties>',
                f'  <frame-color>{color}</frame-color>',
                f'  <fill-color>{color}</fill-color>',
                f'  <visible>{visible}</visible>',
                f'  <name>{name}</name>',
                f'  <source>{layer}/{dt}@1</source>',
                ' </properties>',
            ])
        
        lines.append('</layer-properties>')
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))
        
        logger.info(f"已创建层属性文件: {output_path}")

    # =====================================================================
    # 量子芯片专用层配置
    # =====================================================================

    def get_quantum_chip_layer_config(self) -> dict:
        """
        获取超导量子芯片的标准层配置。
        
        Output:
            dict, 标准层配置
        """
        return {
            (1, 0): {"color": "#0000ff", "name": "Metal - Ground Plane", "visible": True},
            (2, 0): {"color": "#ff0000", "name": "Metal - Wiring", "visible": True},
            (3, 0): {"color": "#00ff00", "name": "Junction Layer", "visible": True},
            (4, 0): {"color": "#ffff00", "name": "Air Bridge - Base", "visible": True},
            (5, 0): {"color": "#ff00ff", "name": "Air Bridge - Top", "visible": True},
            (6, 0): {"color": "#00ffff", "name": "Indium Bump", "visible": True},
            (7, 0): {"color": "#ff8800", "name": "Flip Chip - Top", "visible": True},
            (8, 0): {"color": "#8800ff", "name": "Flip Chip - Bottom", "visible": True},
            (10, 0): {"color": "#888888", "name": "Annotation", "visible": True},
            (100, 0): {"color": "#cccccc", "name": "DRC Markers", "visible": True},
        }

    def setup_quantum_chip_layers(self, output_path: str = None) -> str:
        """
        创建量子芯片标准层属性文件。
        
        Input:
            output_path: str, 输出路径
            
        Output:
            str, 层属性文件路径
        """
        if output_path is None:
            output_path = os.path.join(self._temp_dir, "quantum_chip.lyp")
        
        config = self.get_quantum_chip_layer_config()
        self.create_layer_properties_file(config, output_path)
        return output_path

    # =====================================================================
    # 分析功能
    # =====================================================================

    def analyze_layout(self, gds_path: str) -> dict:
        """
        分析 GDS 布局，提供统计信息。
        
        Input:
            gds_path: str, GDS 文件路径
            
        Output:
            dict, 布局分析结果
        """
        if not self.viewer.is_api_available:
            raise RuntimeError("KLayout API 不可用")

        self.viewer.load_gds(gds_path)
        
        analysis = {
            "cells": self.viewer.get_cell_names(),
            "cell_count": len(self.viewer.get_cell_names()),
            "layers": self.viewer.get_layer_info(),
            "layer_count": len(self.viewer.get_layer_info()),
            "bounding_box": self.viewer.get_bounding_box(),
        }

        bbox = analysis["bounding_box"]
        analysis["chip_size"] = {
            "width_um": bbox[2] - bbox[0],
            "height_um": bbox[3] - bbox[1],
            "width_mm": (bbox[2] - bbox[0]) / 1000,
            "height_mm": (bbox[3] - bbox[1]) / 1000,
        }

        return analysis
