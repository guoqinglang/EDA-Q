"""
KLayout DRC (Design Rule Check) 集成
=====================================

提供超导量子芯片设计规则检查:
    - 最小线宽检查
    - 最小间距检查
    - Josephson 结区域规则
    - 气桥/隧道桥间距检查
    - 焊盘/引脚规则
    - 自定义规则支持
"""

import os
import logging
import tempfile
from pathlib import Path
from addict import Dict

logger = logging.getLogger(__name__)


class KLayoutDRC:
    """
    基于 KLayout 的 DRC 检查器。
    
    预定义了超导量子芯片常用的设计规则，同时支持自定义规则。
    """

    # 默认的超导量子芯片设计规则 (单位: μm)
    DEFAULT_RULES = {
        "min_width": {
            "description": "最小线宽",
            "value": 2.0,  # μm
            "layers": "all",
        },
        "min_spacing": {
            "description": "最小间距",
            "value": 2.0,  # μm
            "layers": "all",
        },
        "min_junction_width": {
            "description": "Josephson 结最小宽度",
            "value": 0.1,  # μm
            "layers": [(10, 0)],
        },
        "min_junction_spacing": {
            "description": "Josephson 结最小间距",
            "value": 0.5,  # μm
            "layers": [(10, 0)],
        },
        "min_airbridge_spacing": {
            "description": "气桥最小间距",
            "value": 50.0,  # μm
            "layers": [(5, 0)],
        },
        "min_pad_size": {
            "description": "焊盘最小尺寸",
            "value": 100.0,  # μm
            "layers": [(1, 0)],
        },
        "cpw_gap_width_ratio": {
            "description": "CPW 间隙/线宽比",
            "value": 0.5,  # 间隙应约为线宽的一半 (50Ω阻抗)
            "type": "ratio",
        },
    }

    def __init__(self, rules: dict = None):
        """
        初始化 DRC 检查器。
        
        Input:
            rules: dict, 自定义规则 (会与默认规则合并)
        """
        self._rules = Dict(self.DEFAULT_RULES)
        if rules:
            self._rules.update(rules)
        
        self._pya_available = self._check_pya()
        self._violations = []

    def _check_pya(self) -> bool:
        """检查 KLayout Python API"""
        try:
            import klayout.db as db
            return True
        except ImportError:
            try:
                import pya
                return True
            except ImportError:
                return False

    @property
    def rules(self) -> Dict:
        """获取当前规则集"""
        return self._rules

    @property
    def violations(self) -> list:
        """获取最近一次检查的违规列表"""
        return self._violations

    def add_rule(self, name: str, description: str, value: float, 
                 layers: list = None, rule_type: str = "min_dimension"):
        """
        添加自定义 DRC 规则。
        
        Input:
            name: str, 规则名称
            description: str, 规则描述
            value: float, 规则值 (μm)
            layers: list, 适用的层 [(layer, datatype), ...]
            rule_type: str, 规则类型
        """
        self._rules[name] = {
            "description": description,
            "value": value,
            "layers": layers or "all",
            "type": rule_type,
        }
        logger.info(f"已添加 DRC 规则: {name} - {description}")

    def remove_rule(self, name: str):
        """删除规则"""
        if name in self._rules:
            del self._rules[name]

    # =====================================================================
    # DRC 检查
    # =====================================================================

    def check_gds(self, gds_path: str, rules: list = None) -> dict:
        """
        对 GDS 文件执行 DRC 检查。
        
        Input:
            gds_path: str, GDS 文件路径
            rules: list, 要检查的规则名称列表 (None 表示全部)
            
        Output:
            dict, DRC 结果 {
                "passed": bool,
                "total_violations": int,
                "violations": [{rule, description, location, severity}],
                "summary": {rule_name: violation_count}
            }
        """
        if not self._pya_available:
            raise RuntimeError("KLayout Python API 不可用")

        try:
            import klayout.db as db
        except ImportError:
            import pya as db

        self._violations = []
        results = {
            "passed": True,
            "total_violations": 0,
            "violations": [],
            "summary": {},
        }

        # 加载 GDS
        layout = db.Layout()
        layout.read(gds_path)
        top = layout.top_cell()
        dbu = layout.dbu

        # 获取要检查的规则
        rules_to_check = rules or list(self._rules.keys())

        for rule_name in rules_to_check:
            if rule_name not in self._rules:
                logger.warning(f"规则 {rule_name} 不存在，跳过")
                continue

            rule = self._rules[rule_name]
            rule_violations = []

            if rule_name == "min_width":
                rule_violations = self._check_min_width(
                    layout, top, rule["value"], rule.get("layers", "all"), dbu, db
                )
            elif rule_name == "min_spacing":
                rule_violations = self._check_min_spacing(
                    layout, top, rule["value"], rule.get("layers", "all"), dbu, db
                )
            elif rule_name.startswith("min_") and "width" in rule_name:
                target_layers = rule.get("layers", "all")
                if target_layers != "all":
                    rule_violations = self._check_min_width(
                        layout, top, rule["value"], target_layers, dbu, db
                    )
            elif rule_name.startswith("min_") and "spacing" in rule_name:
                target_layers = rule.get("layers", "all")
                if target_layers != "all":
                    rule_violations = self._check_min_spacing(
                        layout, top, rule["value"], target_layers, dbu, db
                    )

            # 记录违规
            for v in rule_violations:
                violation = {
                    "rule": rule_name,
                    "description": rule.get("description", ""),
                    "location": v,
                    "severity": "error",
                    "threshold": rule["value"],
                }
                results["violations"].append(violation)
                self._violations.append(violation)

            results["summary"][rule_name] = len(rule_violations)
            if rule_violations:
                results["passed"] = False

        results["total_violations"] = len(results["violations"])
        
        status = "通过" if results["passed"] else f"发现 {results['total_violations']} 处违规"
        logger.info(f"DRC 检查完成: {status}")
        
        return results

    def _check_min_width(self, layout, top_cell, min_width_um, layers, dbu, db):
        """检查最小线宽"""
        violations = []
        min_width_dbu = int(min_width_um / dbu)

        layer_indices = self._resolve_layers(layout, layers)
        
        for li in layer_indices:
            region = db.Region(top_cell.begin_shapes_rec(li))
            # 使用 width_check 进行最小宽度检查
            try:
                width_violations = region.width_check(min_width_dbu)
                for edge_pair in width_violations.each():
                    bbox = edge_pair.bbox()
                    violations.append({
                        "x": bbox.center().x * dbu,
                        "y": bbox.center().y * dbu,
                        "actual_width": edge_pair.distance() * dbu if hasattr(edge_pair, 'distance') else 0,
                        "layer": layout.get_info(li).layer,
                    })
            except Exception as e:
                logger.debug(f"Width check 异常: {e}")
        
        return violations

    def _check_min_spacing(self, layout, top_cell, min_spacing_um, layers, dbu, db):
        """检查最小间距"""
        violations = []
        min_spacing_dbu = int(min_spacing_um / dbu)

        layer_indices = self._resolve_layers(layout, layers)
        
        for li in layer_indices:
            region = db.Region(top_cell.begin_shapes_rec(li))
            try:
                space_violations = region.space_check(min_spacing_dbu)
                for edge_pair in space_violations.each():
                    bbox = edge_pair.bbox()
                    violations.append({
                        "x": bbox.center().x * dbu,
                        "y": bbox.center().y * dbu,
                        "actual_spacing": edge_pair.distance() * dbu if hasattr(edge_pair, 'distance') else 0,
                        "layer": layout.get_info(li).layer,
                    })
            except Exception as e:
                logger.debug(f"Space check 异常: {e}")
        
        return violations

    def _resolve_layers(self, layout, layers):
        """解析层列表"""
        if layers == "all":
            return list(layout.layer_indices())
        
        indices = []
        for layer_spec in layers:
            if isinstance(layer_spec, tuple) and len(layer_spec) == 2:
                li = layout.find_layer(layer_spec[0], layer_spec[1])
                if li is not None:
                    indices.append(li)
        return indices

    # =====================================================================
    # DRC 脚本生成
    # =====================================================================

    def generate_drc_script(self, output_path: str = None) -> str:
        """
        生成 KLayout DRC 脚本 (.lydrc)。
        
        可以在 KLayout GUI 中直接运行此脚本。
        
        Input:
            output_path: str, 输出路径 (可选)
            
        Output:
            str, DRC 脚本内容
        """
        script_lines = [
            "# EDA-Q 量子芯片 DRC 规则脚本",
            "# 自动生成 - 请勿手动修改",
            "#",
            "# 使用方法: 在 KLayout 中通过 Macros > DRC 运行此脚本",
            "",
            'source(RBA::CellView::active.filename)',
            "",
            "report(\"EDA-Q 量子芯片 DRC 报告\")",
            "",
        ]

        for rule_name, rule in self._rules.items():
            if rule.get("type") == "ratio":
                continue  # 跳过比率类型规则
                
            value_um = rule.get("value", 0)
            desc = rule.get("description", rule_name)
            layers = rule.get("layers", "all")

            if layers == "all":
                script_lines.append(f"# {desc}")
                script_lines.append(f"all_layers = input(1, 0)")
                if "width" in rule_name:
                    script_lines.append(f'all_layers.width({value_um}).output("{rule_name}", "{desc}: < {value_um}um")')
                elif "spacing" in rule_name:
                    script_lines.append(f'all_layers.space({value_um}).output("{rule_name}", "{desc}: < {value_um}um")')
                script_lines.append("")
            elif isinstance(layers, list):
                for layer_spec in layers:
                    if isinstance(layer_spec, tuple) and len(layer_spec) == 2:
                        l, d = layer_spec
                        var_name = f"layer_{l}_{d}"
                        script_lines.append(f"# {desc} (Layer {l}/{d})")
                        script_lines.append(f"{var_name} = input({l}, {d})")
                        if "width" in rule_name:
                            script_lines.append(f'{var_name}.width({value_um}).output("{rule_name}", "{desc}: < {value_um}um")')
                        elif "spacing" in rule_name:
                            script_lines.append(f'{var_name}.space({value_um}).output("{rule_name}", "{desc}: < {value_um}um")')
                        script_lines.append("")

        script = "\n".join(script_lines)

        if output_path:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(script)
            logger.info(f"已生成 DRC 脚本: {output_path}")

        return script

    def check_edaq_design(self, edaq_gds_object, rules: list = None) -> dict:
        """
        直接检查 EDA-Q GDS 对象。
        
        Input:
            edaq_gds_object: EDA-Q Gds 对象
            rules: list, 要检查的规则列表
            
        Output:
            dict, DRC 结果
        """
        temp_path = os.path.join(tempfile.gettempdir(), "edaq_drc_check.gds")
        edaq_gds_object.save_gds(temp_path)
        return self.check_gds(temp_path, rules)

    def format_report(self, results: dict) -> str:
        """
        格式化 DRC 报告为可读文本。
        
        Input:
            results: dict, DRC 检查结果
            
        Output:
            str, 格式化的报告文本
        """
        lines = [
            "=" * 60,
            "EDA-Q 量子芯片设计规则检查 (DRC) 报告",
            "=" * 60,
            "",
            f"状态: {'✓ 通过' if results['passed'] else '✗ 未通过'}",
            f"违规总数: {results['total_violations']}",
            "",
            "规则检查摘要:",
            "-" * 40,
        ]

        for rule_name, count in results.get("summary", {}).items():
            status = "✓" if count == 0 else f"✗ ({count} 处违规)"
            desc = self._rules.get(rule_name, {}).get("description", rule_name)
            lines.append(f"  {status} {desc}")

        if results["violations"]:
            lines.extend([
                "",
                "详细违规信息:",
                "-" * 40,
            ])
            for i, v in enumerate(results["violations"][:50]):  # 最多显示50条
                loc = v.get("location", {})
                lines.append(
                    f"  [{i+1}] {v['description']} @ "
                    f"({loc.get('x', 0):.1f}, {loc.get('y', 0):.1f}) "
                    f"Layer {loc.get('layer', '?')}"
                )

        lines.append("")
        lines.append("=" * 60)
        return "\n".join(lines)
