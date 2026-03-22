"""
KLayout 布局查看器集成
====================

提供通过 KLayout 查看和操作 GDS 布局的功能:
    - 在 KLayout 中打开 GDS 文件
    - 截图和缩略图生成
    - 层可见性控制
    - 交互式编辑支持
"""

import os
import logging
import subprocess
import tempfile
from pathlib import Path
from addict import Dict

logger = logging.getLogger(__name__)


class KLayoutViewer:
    """
    KLayout 查看器集成。
    
    支持两种使用模式:
    1. 独立模式: 启动 KLayout GUI 查看 GDS
    2. 脚本模式: 通过 klayout Python API 进行无头操作
    """

    def __init__(self, klayout_path: str = None):
        """
        初始化 KLayout 查看器。
        
        Input:
            klayout_path: str, KLayout 可执行文件路径 (可选，自动检测)
        """
        self._klayout_path = klayout_path or self._find_klayout()
        self._pya_available = self._check_pya_available()
        self._layout = None
        self._cell = None

    def _find_klayout(self) -> str:
        """自动查找 KLayout 可执行文件"""
        # Windows 常见路径
        common_paths = [
            r"C:\Program Files\KLayout\klayout_app.exe",
            r"C:\Program Files (x86)\KLayout\klayout_app.exe",
            os.path.expanduser(r"~\AppData\Roaming\KLayout\klayout_app.exe"),
            os.path.expanduser(r"~\AppData\Local\Programs\KLayout\klayout_app.exe"),
            r"C:\Program Files\KLayout\klayout.exe",
            r"C:\Program Files (x86)\KLayout\klayout.exe",
        ]

        # Also search typical install dirs for any KLayout exe
        search_dirs = [
            r"C:\Program Files",
            r"C:\Program Files (x86)",
            os.path.expanduser(r"~\AppData\Local\Programs"),
            os.path.expanduser(r"~\AppData\Roaming"),
        ]
        for sdir in search_dirs:
            if os.path.isdir(sdir):
                for entry in os.listdir(sdir):
                    if 'klayout' in entry.lower():
                        candidate = os.path.join(sdir, entry, 'klayout_app.exe')
                        common_paths.append(candidate)
                        candidate2 = os.path.join(sdir, entry, 'klayout.exe')
                        common_paths.append(candidate2)

        # Linux / macOS
        common_paths.extend([
            "/usr/bin/klayout",
            "/usr/local/bin/klayout",
            "/Applications/klayout.app/Contents/MacOS/klayout",
            "/snap/bin/klayout",
        ])

        for path in common_paths:
            if os.path.isfile(path):
                logger.info(f"找到 KLayout: {path}")
                return path

        # 尝试 PATH
        import shutil
        klayout_in_path = shutil.which("klayout") or shutil.which("klayout_app")
        if klayout_in_path:
            return klayout_in_path

        logger.info("未找到 KLayout GUI 可执行文件。"
                     "如已安装，可手动指定路径。"
                     "KLayout Python API (pip install klayout) 可作为替代使用。")
        return None

    def set_klayout_path(self, path: str):
        """手动设置 KLayout 可执行文件路径"""
        if os.path.isfile(path):
            self._klayout_path = path
            logger.info(f"已设置 KLayout 路径: {path}")
            return True
        logger.warning(f"路径不存在: {path}")
        return False

    def _check_pya_available(self) -> bool:
        """检查 KLayout Python API (pya/klayout.db) 是否可用"""
        try:
            import klayout.db as db
            return True
        except ImportError:
            try:
                import pya
                return True
            except ImportError:
                logger.info(
                    "KLayout Python API (klayout package) 未安装。\n"
                    "请运行: pip install klayout\n"
                    "部分脚本功能将不可用，但 GUI 查看功能仍可使用。"
                )
                return False

    @property
    def is_gui_available(self) -> bool:
        """KLayout GUI 是否可用"""
        return self._klayout_path is not None

    @property
    def is_api_available(self) -> bool:
        """KLayout Python API 是否可用"""
        return self._pya_available

    # =====================================================================
    # GUI 查看
    # =====================================================================

    def open_gds(self, gds_path: str, layer_properties: str = None):
        """
        在 KLayout GUI 中打开 GDS 文件。
        
        Input:
            gds_path: str, GDS 文件路径
            layer_properties: str, 层属性文件路径 (.lyp)
        """
        if not self.is_gui_available:
            raise RuntimeError("KLayout GUI 不可用，请安装 KLayout")

        cmd = [self._klayout_path, gds_path]
        if layer_properties:
            cmd.extend(["-ly", layer_properties])

        try:
            subprocess.Popen(cmd)
            logger.info(f"已在 KLayout 中打开: {gds_path}")
        except Exception as e:
            logger.error(f"打开 KLayout 失败: {e}")
            raise

    def open_edaq_gds(self, edaq_gds_object, temp_path: str = None):
        """
        将 EDA-Q GDS 对象直接在 KLayout 中打开。
        
        Input:
            edaq_gds_object: EDA-Q Gds 对象
            temp_path: str, 临时 GDS 文件路径
        """
        if temp_path is None:
            temp_path = os.path.join(tempfile.gettempdir(), "edaq_temp.gds")
        
        # 保存临时 GDS 文件
        edaq_gds_object.save_gds(temp_path)
        self.open_gds(temp_path)

    # =====================================================================
    # Python API 操作
    # =====================================================================

    def load_gds(self, gds_path: str):
        """
        通过 KLayout API 加载 GDS 文件。
        
        Input:
            gds_path: str, GDS 文件路径
            
        Output:
            KLayout Layout 对象
        """
        if not self._pya_available:
            raise RuntimeError("KLayout Python API 不可用")

        try:
            import klayout.db as db
        except ImportError:
            import pya as db

        self._layout = db.Layout()
        self._layout.read(gds_path)
        
        if self._layout.cells() > 0:
            self._cell = self._layout.top_cell()
        
        logger.info(f"已加载 GDS: {gds_path} ({self._layout.cells()} cells)")
        return self._layout

    def save_gds(self, output_path: str):
        """
        通过 KLayout API 保存 GDS 文件。
        
        Input:
            output_path: str, 输出路径
        """
        if self._layout is None:
            raise RuntimeError("未加载 GDS 文件")
        
        self._layout.write(output_path)
        logger.info(f"已保存 GDS: {output_path}")

    def get_layer_info(self) -> list:
        """
        获取 GDS 文件中的所有层信息。
        
        Output:
            list, 层信息列表 [{layer, datatype, name}]
        """
        if self._layout is None:
            raise RuntimeError("未加载 GDS 文件")

        layers = []
        for li in self._layout.layer_indices():
            info = self._layout.get_info(li)
            layers.append({
                "layer": info.layer,
                "datatype": info.datatype,
                "name": info.name if hasattr(info, 'name') else "",
                "index": li,
            })
        return layers

    def get_cell_names(self) -> list:
        """
        获取所有 cell 名称。
        
        Output:
            list, cell 名称列表
        """
        if self._layout is None:
            raise RuntimeError("未加载 GDS 文件")

        names = []
        for i in range(self._layout.cells()):
            cell = self._layout.cell(i)
            names.append(cell.name)
        return names

    def get_bounding_box(self, cell_name: str = None) -> tuple:
        """
        获取 cell 的边界框。
        
        Input:
            cell_name: str, cell 名称 (None 表示 top cell)
            
        Output:
            tuple, (min_x, min_y, max_x, max_y) 以 μm 为单位
        """
        if self._layout is None:
            raise RuntimeError("未加载 GDS 文件")

        if cell_name:
            cell_index = self._layout.cell_by_name(cell_name)
            cell = self._layout.cell(cell_index)
        else:
            cell = self._cell or self._layout.top_cell()

        bbox = cell.bbox()
        dbu = self._layout.dbu  # database unit in μm
        
        return (
            bbox.left * dbu,
            bbox.bottom * dbu,
            bbox.right * dbu,
            bbox.top * dbu,
        )

    def export_png(self, output_path: str, width: int = 2000, height: int = 2000):
        """
        将 GDS 布局导出为 PNG 图片。
        
        Input:
            output_path: str, 输出路径
            width: int, 图片宽度 (像素)
            height: int, 图片高度 (像素)
        """
        if not self.is_gui_available:
            raise RuntimeError("需要 KLayout GUI 来生成 PNG")

        if self._layout is None:
            raise RuntimeError("未加载 GDS 文件")

        # 保存临时文件再通过 KLayout 命令行导出
        temp_gds = os.path.join(tempfile.gettempdir(), "temp_export.gds")
        self._layout.write(temp_gds)

        # 使用 KLayout 命令行导出 PNG
        script = f"""
import pya
layout = pya.Layout()
layout.read("{temp_gds.replace(os.sep, '/')}")
top = layout.top_cell()
options = pya.SaveLayoutOptions()
# 使用 LayoutView 导出图片
view = pya.LayoutView()
view.load_layout(0)
view.max_hier()
view.save_image("{output_path.replace(os.sep, '/')}", {width}, {height})
"""
        script_path = os.path.join(tempfile.gettempdir(), "klayout_export.py")
        with open(script_path, 'w') as f:
            f.write(script)

        subprocess.run([self._klayout_path, "-z", "-r", script_path], check=True)
        logger.info(f"已导出 PNG: {output_path}")

    # =====================================================================
    # 布局操作
    # =====================================================================

    def merge_gds_files(self, gds_paths: list, output_path: str):
        """
        合并多个 GDS 文件。
        
        Input:
            gds_paths: list, GDS 文件路径列表
            output_path: str, 输出路径
        """
        if not self._pya_available:
            raise RuntimeError("KLayout Python API 不可用")

        try:
            import klayout.db as db
        except ImportError:
            import pya as db

        merged = db.Layout()
        top = merged.create_cell("MERGED")

        for gds_path in gds_paths:
            temp = db.Layout()
            temp.read(gds_path)
            
            for i in range(temp.cells()):
                src_cell = temp.cell(i)
                if src_cell.is_top():
                    # 将顶层 cell 的内容复制到合并布局
                    dest_cell = merged.create_cell(src_cell.name)
                    dest_cell.copy_tree(src_cell)
                    top.insert(db.CellInstArray(dest_cell.cell_index(), db.Trans()))

        merged.write(output_path)
        logger.info(f"已合并 {len(gds_paths)} 个 GDS 文件到: {output_path}")

    def boolean_operation(self, gds_path: str, layer_a: tuple, layer_b: tuple,
                          operation: str = "AND", output_layer: tuple = None,
                          output_path: str = None):
        """
        对两个层进行布尔运算。
        
        Input:
            gds_path: str, GDS 文件路径
            layer_a: tuple, (layer, datatype) 层 A
            layer_b: tuple, (layer, datatype) 层 B
            operation: str, 运算类型 ("AND", "OR", "XOR", "NOT", "A-B", "B-A")
            output_layer: tuple, 输出层 (layer, datatype)
            output_path: str, 输出文件路径
        """
        if not self._pya_available:
            raise RuntimeError("KLayout Python API 不可用")

        try:
            import klayout.db as db
        except ImportError:
            import pya as db

        layout = db.Layout()
        layout.read(gds_path)
        top = layout.top_cell()

        li_a = layout.layer(layer_a[0], layer_a[1])
        li_b = layout.layer(layer_b[0], layer_b[1])
        
        if output_layer is None:
            output_layer = (100, 0)
        li_out = layout.layer(output_layer[0], output_layer[1])

        # 获取区域
        region_a = db.Region(top.begin_shapes_rec(li_a))
        region_b = db.Region(top.begin_shapes_rec(li_b))

        # 执行布尔运算
        op_map = {
            "AND": lambda a, b: a & b,
            "OR": lambda a, b: a | b,
            "XOR": lambda a, b: a ^ b,
            "NOT": lambda a, b: a - b,
            "A-B": lambda a, b: a - b,
            "B-A": lambda a, b: b - a,
        }

        if operation.upper() not in op_map:
            raise ValueError(f"不支持的布尔运算: {operation}")

        result = op_map[operation.upper()](region_a, region_b)
        top.shapes(li_out).insert(result)

        out_path = output_path or gds_path.replace(".gds", f"_bool_{operation}.gds")
        layout.write(out_path)
        logger.info(f"布尔运算 {operation} 完成: {out_path}")
        return out_path
