"""
EDA-Q 集成平台使用示例
====================

本示例展示如何使用 EDA-Q 统一量子芯片设计平台 (QDA)，
集成 Qiskit Metal、KLayout 和 KQCircuits。

运行前请确保已进入 EDA-Q 根目录:
    cd e:/work/EDA-Q-main
    python 0_demo/demo_integration_platform.py
"""

import sys
import os

# 确保 EDA-Q 根目录在 Python 路径中
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from api.design import Design
from addict import Dict


def demo_basic_platform():
    """
    示例 1: 基本平台使用 - 创建设计并访问集成功能
    """
    print("\n" + "=" * 60)
    print("  示例 1: 基本平台使用")
    print("=" * 60)

    # 创建 EDA-Q Design
    design = Design()

    # 获取统一设计平台
    platform = design.get_platform()
    
    # 查看后端状态
    status = platform.backend_status
    print("\n后端可用状态:")
    for backend, available in status.items():
        print(f"  {'●' if available else '○'} {backend}: {'可用' if available else '未安装'}")

    # 查看安装说明
    print("\n如需安装缺失后端:")
    platform.install_missing_backends()

    return platform


def demo_topology_and_components():
    """
    示例 2: 拓扑设计 + 组件生成 + 多后端查看
    """
    print("\n" + "=" * 60)
    print("  示例 2: 拓扑设计 + 组件生成")
    print("=" * 60)

    # 创建设计
    design = Design()

    # 生成拓扑 (3x3 网格)
    design.generate_topology(
        type="grid",
        qubits_num=9,
        num_column=3,
        num_row=3
    )

    # 添加芯片
    design.add_chip(
        chip_name="chip0",
        chip_type="RecChip",
        geometric_ops=Dict({"width": 10000, "height": 10000})
    )

    # 从拓扑生成 qubits
    design.generate_qubits_from_topo1(
        qubits_type="Transmon",
        chip_name="chip0",
        dist=2000
    )

    # 生成耦合线
    design.generate_coupling_lines_from_topo_and_qubits1(
        cpls_type="CouplingLineStraight",
        chip_name="chip0"
    )

    # 保存 GDS
    design.gds.save_gds("./output/demo_integration.gds")
    print("已保存 GDS: ./output/demo_integration.gds")

    # 获取设计摘要
    platform = design.get_platform()
    summary = platform.get_design_summary()
    print("\n设计摘要:")
    for key, value in summary.items():
        if key != "backends":
            print(f"  {key}: {value}")

    return design, platform


def demo_klayout_integration(design):
    """
    示例 3: KLayout 集成 - 查看、DRC、布局分析
    """
    print("\n" + "=" * 60)
    print("  示例 3: KLayout 集成")
    print("=" * 60)

    platform = design.get_platform()

    # 在 KLayout 中查看设计 (需要安装 KLayout GUI)
    try:
        # design.view_in_klayout()  # 取消注释以在 KLayout 中打开
        print("  [可用] view_in_klayout() - 在 KLayout GUI 中查看设计")
    except Exception as e:
        print(f"  [跳过] KLayout GUI: {e}")

    # DRC 检查
    try:
        results = design.run_drc()
        print(f"\n  DRC 结果: {'通过' if results['passed'] else '未通过'}")
        print(f"  违规数: {results['total_violations']}")
    except Exception as e:
        print(f"  [跳过] DRC 检查: {e}")

    # 导出 DRC 脚本
    try:
        drc_script = platform.export_drc_script("./output/quantum_chip.lydrc")
        print("  已导出 DRC 脚本: ./output/quantum_chip.lydrc")
    except Exception as e:
        print(f"  [跳过] DRC 脚本: {e}")

    # 布局分析
    try:
        analysis = platform.analyze_layout("./output/demo_integration.gds")
        print(f"\n  布局分析:")
        print(f"    Cell 数量: {analysis.get('cell_count', 'N/A')}")
        print(f"    层数量: {analysis.get('layer_count', 'N/A')}")
        if "chip_size" in analysis:
            cs = analysis["chip_size"]
            print(f"    芯片尺寸: {cs.get('width_mm', 'N/A')} x {cs.get('height_mm', 'N/A')} mm")
    except Exception as e:
        print(f"  [跳过] 布局分析: {e}")


def demo_metal_integration(design):
    """
    示例 4: Qiskit Metal 集成 - 同步设计、仿真
    """
    print("\n" + "=" * 60)
    print("  示例 4: Qiskit Metal 集成")
    print("=" * 60)

    platform = design.get_platform()

    # 同步到 Metal
    try:
        metal_design = design.sync_to_metal("Demo_Design")
        print("  已同步到 Qiskit Metal")
        
        # 查看 Metal 中的组件
        components = platform.metal.get_component_list()
        print(f"  Metal 中的组件: {len(components)} 个")
        for comp in components[:5]:
            print(f"    - {comp}")
        
    except RuntimeError as e:
        print(f"  [跳过] Metal 同步: {e}")
    except Exception as e:
        print(f"  [跳过] Metal 同步: {e}")

    # 参数转换演示 (不需要 Metal 安装)
    print("\n  参数转换演示 (无需 Metal 安装):")
    from integration.qiskit_metal.component_converter import ComponentConverter
    converter = ComponentConverter()

    # EDA-Q -> Metal 转换
    edaq_qubit = Dict({
        "type": "Transmon",
        "name": "Q0",
        "pos_x": 0,
        "pos_y": 0,
        "pad_width": 450,
        "pad_height": 90,
        "pad_gap": 30,
    })
    
    metal_params = converter.edaq_qubit_to_metal(edaq_qubit)
    print(f"  EDA-Q Transmon -> Metal {metal_params['type']}:")
    for key, value in metal_params.get("options", {}).items():
        print(f"    {key}: {value}")


def demo_kqcircuits_integration(design):
    """
    示例 5: KQCircuits 集成 - 组件库、导入导出
    """
    print("\n" + "=" * 60)
    print("  示例 5: KQCircuits 集成")
    print("=" * 60)

    platform = design.get_platform()

    # 列出可用组件
    components = platform.list_kqc_components()
    print("\n  KQCircuits 可用组件:")
    for category, items in components.items():
        print(f"  [{category}]")
        for item in items:
            print(f"    - {item['name']}: {item.get('description', '')}")

    # 导入 KQCircuits qubit
    swissmon_ops = platform.import_kqc_qubit(
        "Swissmon", 
        {"arm_length": 300, "arm_width": 24, "gap": 12},
        name="kqc_Q0"
    )
    print(f"\n  导入 Swissmon qubit (EDA-Q 格式):")
    print(f"    类型: {swissmon_ops.get('type', 'N/A')}")
    for key, value in swissmon_ops.items():
        if key != "type":
            print(f"    {key}: {value}")

    # 导出当前设计到 KQCircuits
    try:
        kqc_design = design.export_to_kqcircuits()
        print(f"\n  导出到 KQCircuits:")
        print(f"    Qubits: {len(kqc_design.get('qubits', []))} 个")
        print(f"    Couplers: {len(kqc_design.get('couplers', []))} 个")
    except Exception as e:
        print(f"  [跳过] KQCircuits 导出: {e}")

    # 类型映射表
    mapping = platform.get_component_type_mapping()
    print("\n  组件类型映射 (EDA-Q -> Metal):")
    for edaq_type, metal_type in list(mapping.get("edaq_to_metal", {}).items())[:5]:
        print(f"    {edaq_type} -> {metal_type}")
    print("  组件类型映射 (EDA-Q -> KQC):")
    for edaq_type, kqc_type in list(mapping.get("edaq_to_kqc", {}).items())[:5]:
        print(f"    {edaq_type} -> {kqc_type}")


def demo_cross_platform_export(design):
    """
    示例 6: 跨平台导出
    """
    print("\n" + "=" * 60)
    print("  示例 6: 跨平台导出")
    print("=" * 60)

    results = design.cross_platform_export("./output/cross_platform")
    
    print("\n  导出结果:")
    for key, value in results.items():
        if "error" not in key:
            if isinstance(value, str):
                print(f"    {key}: {value}")
            elif isinstance(value, dict):
                print(f"    {key}: [dict with {len(value)} entries]")


# =================================================================
# 主程序
# =================================================================

if __name__ == "__main__":
    print("╔" + "═" * 58 + "╗")
    print("║  EDA-Q 统一量子芯片设计平台 (QDA) 演示                  ║")
    print("║  集成: Qiskit Metal | KLayout | KQCircuits              ║")
    print("╚" + "═" * 58 + "╝")

    # 示例 1: 基本平台
    platform = demo_basic_platform()

    # 示例 2: 拓扑和组件
    try:
        design, platform = demo_topology_and_components()
    except Exception as e:
        print(f"\n示例 2 跳过: {e}")
        design = None

    if design is not None:
        # 示例 3: KLayout
        demo_klayout_integration(design)

        # 示例 4: Metal
        demo_metal_integration(design)

        # 示例 5: KQCircuits
        demo_kqcircuits_integration(design)

        # 示例 6: 跨平台导出
        demo_cross_platform_export(design)

    print("\n" + "=" * 60)
    print("  演示完成！")
    print("=" * 60)
