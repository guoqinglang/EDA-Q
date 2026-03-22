"""
EDA-Q 快速生成电路图 - 完整参数版
修改下面的参数即可生成自定义的量子芯片版图
"""

from api.design import Design
from addict import Dict
import os

# =====================================================================
#                           核心参数配置
# =====================================================================

# ==================== 1. 拓扑结构参数 ====================
TOPO_ROWS = 3                # 量子比特行数
TOPO_COLS = 3                # 量子比特列数
TOPO_DISTANCE = 2000         # 量子比特间距 (μm)
TOPO_SHAPE = "grid"          # 拓扑形状: "grid"(方形), "hex"(六边形)
# 如果是六边形，设置: TOPO_SHAPE = "hex", 并设置 TOPO_HEX_NUM
TOPO_HEX_NUM = 7             # 六边形结构的量子比特数量 (仅当 TOPO_SHAPE="hex" 时有效)

# ==================== 2. 量子比特参数 ====================
QUBIT_TYPE = "Transmon"      # 量子比特类型
# 可选: "Transmon", "Xmon", "TransmonCross_1", "TransmonConcentric_1", 
#       "TransmonInterdigitated_1", "Circlemon", "StarQubit_1"

QUBIT_OPTIONS = Dict(
    # --- 主体参数 ---
    width = 455,             # 量子比特主体宽度 (μm)
    height = 200,            # 量子比特主体高度 (μm)
    gap = 30,                # 中心间隙宽度 (μm)
    
    # --- CPW (共面波导) 参数 [6个方向: 上、下、左、右、左上、右上] ---
    cpw_width = [10]*6,      # CPW 线宽 (μm)
    cpw_extend = [100]*6,    # CPW 延伸长度 (μm)
    cpw_pos = [[0,0]]*6,     # CPW 位置偏移
    
    # --- 焊盘参数 [6个方向] ---
    pad_options = [1]*6,     # 焊盘开关 (1=启用, 0=禁用)
    pad_gap = [15]*6,        # 焊盘与主体的间隙 (μm)
    pad_width = [125]*6,     # 焊盘宽度 (μm)
    pad_height = [30]*6,     # 焊盘高度 (μm)
    
    # --- 控制线距离 [4个方向] ---
    control_distance = [10]*4,  # 控制线到量子比特的距离 (μm)
    
    # --- 减除区域参数 (用于蚀刻) ---
    subtract_gap = 20,       # 减除区域间隙 (μm)
    subtract_width = 600,    # 减除区域宽度 (μm)
    subtract_height = 600,   # 减除区域高度 (μm)
)
# 如果使用默认值，设为 None
# QUBIT_OPTIONS = None

# ==================== 3. 芯片参数 ====================
CHIP_NAME = "chip0"          # 芯片名称
CHIP_TYPE = "RecChip"        # 芯片类型: "RecChip"(矩形), "RecChipTwo"(双层)
CHIP_MARGIN = 3000           # 芯片边缘到最外侧量子比特的距离 (μm)

# 手动指定芯片尺寸 (可选，设为 None 则自动计算)
CHIP_MANUAL_SIZE = None      # 例如: Dict(width=20000, height=20000)

# ==================== 4. 耦合线参数 ====================
COUPLING_TYPE = "CouplingLineStraight"  # 耦合线类型
# 可选: "CouplingLineStraight"(直线), "CouplingCavity"(腔耦合)

COUPLING_OPTIONS = Dict(
    width = 10,              # 耦合线宽度 (μm)
    gap = 5,                 # 耦合线间隙 (μm)
)
# 如果使用默认值，设为 None
# COUPLING_OPTIONS = None

# ==================== 5. 读出腔参数 ====================
READOUT_TYPE = "ReadoutArrow"   # 读出腔类型
# 可选: "ReadoutArrow", "ReadoutCavity", "ReadoutCavityPlus", 
#       "ReadoutCavityFlipchip", "ReadoutLineFinger"

READOUT_OPTIONS = Dict(
    # --- 尺寸参数 ---
    width = 10,              # 读出线宽度 (μm)
    gap = 6,                 # 读出线间隙 (μm)
    
    # --- 箭头参数 ---
    arrow_length = 200,      # 箭头长度 (μm)
    start_length = 300,      # 起始段长度 (μm)
    start_r = 90,            # 起始转角半径 (μm)
    
    # --- CPW 参数 ---
    cpw_height = 800,        # CPW 高度 (μm)
    cpw_length = 2000,       # CPW 长度 (μm)
    cpw_r = 90,              # CPW 转角半径 (μm)
    
    # --- 耦合参数 ---
    couple_length = 275,     # 耦合长度 (μm)
    space = 26.5,            # 与量子比特的间距 (μm)
    
    # --- 方向 ---
    orientation = 0,         # 方向角度 (度): 0, 90, 180, 270
)
# 如果使用默认值，设为 None
# READOUT_OPTIONS = None

# ==================== 6. 输出设置 ====================
OUTPUT_GDS = "./output/my_chip.gds"     # GDS 文件输出路径
OUTPUT_SVG = "./output/my_chip.svg"     # SVG 图片输出路径

# ==================== 7. 显示选项 ====================
SHOW_TOPOLOGY = True         # 是否显示拓扑结构图
SHOW_GDS = True              # 是否显示 GDS 版图查看器
SAVE_SVG = True              # 是否保存 SVG 图片

# =====================================================================
#                         以下代码无需修改
# =====================================================================

# 确保输出目录存在
os.makedirs(os.path.dirname(OUTPUT_GDS), exist_ok=True)

# 创建设计
design = Design()

# 1. 生成拓扑结构
if TOPO_SHAPE == "hex":
    print(f"[1/6] 生成六边形拓扑结构 ({TOPO_HEX_NUM} 个量子比特)...")
    design.generate_topology(num=TOPO_HEX_NUM, shape="hex")
    design.topology.generate_hex_full_edges()
else:
    print(f"[1/6] 生成 {TOPO_ROWS}×{TOPO_COLS} 网格拓扑结构...")
    design.generate_topology(topo_col=TOPO_COLS, topo_row=TOPO_ROWS)
    design.topology.generate_full_edges()

# 2. 生成量子比特
total_qubits = TOPO_HEX_NUM if TOPO_SHAPE == "hex" else TOPO_ROWS * TOPO_COLS
print(f"[2/6] 生成 {total_qubits} 个 {QUBIT_TYPE} 量子比特...")
design.gds.generate_qubits_from_topo1(
    topo_positions=design.topology.positions,
    qubits_type=QUBIT_TYPE,
    chip_name=CHIP_NAME,
    dist=TOPO_DISTANCE
)
# 应用自定义几何参数
if QUBIT_OPTIONS is not None:
    design.gds.qubits.change_options(new_options=QUBIT_OPTIONS)

# 3. 生成芯片
print(f"[3/6] 生成芯片 {CHIP_NAME}...")
if CHIP_MANUAL_SIZE is not None:
    design.add_chip(
        chip_name=CHIP_NAME,
        chip_type=CHIP_TYPE,
        geometric_ops=Dict(
            start_pos=(0, 0),
            end_pos=(CHIP_MANUAL_SIZE.width, CHIP_MANUAL_SIZE.height)
        )
    )
else:
    design.gds.generate_chip_from_qubits(chip_name=CHIP_NAME, dist=CHIP_MARGIN)

# 4. 生成耦合线
print(f"[4/6] 生成耦合线 ({COUPLING_TYPE})...")
design.generate_coupling_lines_from_topo_and_qubits1(
    cpls_type=COUPLING_TYPE,
    chip_name=CHIP_NAME
)
# 应用自定义耦合线参数
if COUPLING_OPTIONS is not None:
    design.gds.coupling_lines.change_options(new_options=COUPLING_OPTIONS)

# 5. 生成读出腔
print(f"[5/6] 生成读出腔 ({READOUT_TYPE})...")
design.gds.generate_readout_lines_from_qubits(
    rdls_type=READOUT_TYPE,
    chip_name=CHIP_NAME
)
# 应用自定义读出腔参数
if READOUT_OPTIONS is not None:
    design.gds.readout_lines.change_options(new_options=READOUT_OPTIONS)

# 6. 保存文件
print(f"[6/6] 保存文件...")
design.gds.save_gds(path=OUTPUT_GDS)
print(f"    ✓ GDS: {OUTPUT_GDS}")

if SAVE_SVG:
    design.gds.save_svg(path=OUTPUT_SVG)
    print(f"    ✓ SVG: {OUTPUT_SVG}")

# 显示图形
if SHOW_TOPOLOGY:
    print("\n显示拓扑结构图...")
    design.topology.show_image()

if SHOW_GDS:
    print("显示 GDS 版图...")
    design.gds.show_gds()

# 输出统计信息
print("\n" + "="*60)
print("                    电路生成完成！")
print("="*60)
print(f"  拓扑形状:     {TOPO_SHAPE}")
if TOPO_SHAPE == "hex":
    print(f"  量子比特数:   {TOPO_HEX_NUM} 个")
else:
    print(f"  拓扑结构:     {TOPO_ROWS} 行 × {TOPO_COLS} 列")
    print(f"  量子比特数:   {TOPO_ROWS * TOPO_COLS} 个")
print(f"  量子比特类型: {QUBIT_TYPE}")
print(f"  量子比特间距: {TOPO_DISTANCE} μm")
print(f"  芯片边距:     {CHIP_MARGIN} μm")
print(f"  耦合线类型:   {COUPLING_TYPE}")
print(f"  读出腔类型:   {READOUT_TYPE}")
print("="*60)
