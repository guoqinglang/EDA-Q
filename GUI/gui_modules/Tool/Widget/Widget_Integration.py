"""
集成平台 GUI 对话框
===================

提供 Qiskit Metal / KLayout / KQCircuits 集成操作的桌面客户端界面。
遵循 EDA-Q 现有 PyQt5 对话框模式 (designUpdated 信号、global_state 管理)。
"""

import os
import sys
import logging

from PyQt5.QtCore import pyqtSignal, Qt, QThread
from PyQt5.QtGui import QFont, QIcon
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QGroupBox, QTextEdit, QComboBox, QLineEdit, QFileDialog,
    QMessageBox, QProgressBar, QTabWidget, QWidget, QGridLayout,
    QCheckBox, QSpinBox, QDoubleSpinBox, QListWidget, QListWidgetItem,
    QScrollArea, QFrame, QSplitter, QTableWidget, QTableWidgetItem,
    QHeaderView, QApplication
)

# 路径设置
current_path = os.path.dirname(os.path.abspath(__file__))
GUI_PATH = os.path.dirname(os.path.dirname(os.path.dirname(current_path)))
PROJ_PATH = os.path.dirname(GUI_PATH)
sys.path.append(GUI_PATH)
sys.path.append(PROJ_PATH)

from GUI.gui_modules.Global.global_state import global_state

logger = logging.getLogger(__name__)


# =================================================================
# 后台工作线程
# =================================================================

class DRCWorker(QThread):
    """DRC 检查后台线程"""
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)
    progress = pyqtSignal(str)

    def __init__(self, gds_path, rules=None):
        super().__init__()
        self.gds_path = gds_path
        self.rules = rules

    def run(self):
        try:
            self.progress.emit("正在加载 DRC 检查器...")
            from integration.klayout_integration.drc import KLayoutDRC
            drc = KLayoutDRC()
            self.progress.emit("正在执行 DRC 检查...")
            results = drc.check_gds(self.gds_path, self.rules)
            self.finished.emit(results)
        except Exception as e:
            self.error.emit(str(e))


class MetalSyncWorker(QThread):
    """Metal 同步后台线程"""
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)
    progress = pyqtSignal(str)

    def __init__(self, design):
        super().__init__()
        self.design = design

    def run(self):
        try:
            self.progress.emit("正在转换组件参数...")
            from integration.qiskit_metal.adapter import QiskitMetalAdapter
            adapter = QiskitMetalAdapter()
            adapter.from_edaq_design(self.design)
            
            self.progress.emit("正在同步到 Metal...")
            result = adapter._sync_params_only()
            
            summary = {
                "qubits": len(result.get("qubits", [])),
                "coupling_lines": len(result.get("coupling_lines", [])),
                "readout_lines": len(result.get("readout_lines", [])),
                "chip_info": result.get("chip_info", {}),
                "metal_params": result,
            }
            self.finished.emit(summary)
        except Exception as e:
            self.error.emit(str(e))


# =================================================================
# 集成主面板对话框
# =================================================================

class Dialog_Integration(QDialog):
    """
    集成平台主对话框。
    
    提供一个 Tab 面板，包含:
    - 平台概览: 后端状态、设计摘要
    - KLayout 集成: 查看、DRC、布局分析
    - Qiskit Metal 集成: 参数转换、仿真
    - KQCircuits 集成: 组件导入、格式转换
    """
    designUpdated = pyqtSignal(object)

    def __init__(self, design=None, parent=None):
        super().__init__(parent)
        self.design = design
        self.setWindowTitle("集成平台 - Qiskit Metal / KLayout / KQCircuits")
        self.setMinimumSize(900, 650)
        self.setFont(QFont("Segoe UI", 10))
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)

        # 标题
        title = QLabel("量子芯片设计集成平台")
        title.setFont(QFont("Segoe UI", 16, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("color: #2C4A6B; padding: 8px;")
        layout.addWidget(title)

        # Tab 面板
        self.tabs = QTabWidget()
        self.tabs.addTab(self._create_overview_tab(), "平台概览")
        self.tabs.addTab(self._create_klayout_tab(), "KLayout")
        self.tabs.addTab(self._create_metal_tab(), "Qiskit Metal")
        self.tabs.addTab(self._create_kqc_tab(), "KQCircuits")
        self.tabs.addTab(self._create_simulation_tab(), "仿真服务")
        self.tabs.addTab(self._create_collaboration_tab(), "协同设计")
        layout.addWidget(self.tabs)

        # 底部关闭按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.close)
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)

    # =================================================================
    # Tab 1: 平台概览
    # =================================================================
    def _create_overview_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 后端状态
        status_group = QGroupBox("后端可用状态")
        status_layout = QGridLayout(status_group)
        
        backends = [
            ("EDA-Q 原生", True, "核心设计引擎，始终可用"),
            ("Qiskit Metal", self._check_backend("qiskit_metal"), "IBM 量子硬件设计 (pip install qiskit-metal)"),
            ("KLayout API", self._check_backend("klayout"), "布局查看/DRC (pip install klayout)"),
            ("KQCircuits", self._check_backend("kqcircuits"), "IQM 超导量子电路库 (pip install kqcircuits)"),
        ]

        for row, (name, available, desc) in enumerate(backends):
            icon = "●" if available else "○"
            color = "#27ae60" if available else "#e74c3c"
            status_layout.addWidget(
                QLabel(f'<span style="color:{color}; font-size:14pt">{icon}</span>  {name}'), 
                row, 0
            )
            status_layout.addWidget(QLabel(desc), row, 1)

        layout.addWidget(status_group)

        # 设计摘要
        summary_group = QGroupBox("当前设计摘要")
        self.summary_text = QTextEdit()
        self.summary_text.setReadOnly(True)
        self.summary_text.setMaximumHeight(200)
        summary_layout = QVBoxLayout(summary_group)
        summary_layout.addWidget(self.summary_text)
        
        refresh_btn = QPushButton("刷新摘要")
        refresh_btn.clicked.connect(self._refresh_summary)
        summary_layout.addWidget(refresh_btn)
        
        layout.addWidget(summary_group)

        # 安装说明
        install_group = QGroupBox("安装缺失后端")
        install_layout = QVBoxLayout(install_group)
        install_text = QTextEdit()
        install_text.setReadOnly(True)
        install_text.setMaximumHeight(120)
        install_text.setHtml(
            "<b>Qiskit Metal:</b> pip install qiskit-metal<br>"
            "<b>KLayout:</b> pip install klayout  |  GUI: <a href='https://www.klayout.de'>klayout.de</a><br>"
            "<b>KQCircuits:</b> pip install kqcircuits  |  "
            "<a href='https://github.com/iqm-finland/KQCircuits'>GitHub</a>"
        )
        install_layout.addWidget(install_text)
        layout.addWidget(install_group)

        layout.addStretch()
        self._refresh_summary()
        return widget

    def _refresh_summary(self):
        if self.design is None:
            self.summary_text.setPlainText("未加载设计")
            return
        try:
            ops = self.design.extract_options()
            gds = ops.get("gds", {})
            topo = ops.get("topology", {})
            lines = [
                f"Qubits: {len(gds.get('qubits', {}))} 个",
                f"耦合线: {len(gds.get('coupling_lines', {}))} 个",
                f"读出线: {len(gds.get('readout_lines', {}))} 个",
                f"控制线: {len(gds.get('control_lines', {}))} 个",
                f"芯片: {len(gds.get('chips', {}))} 个",
                f"拓扑节点: {len(topo.get('positions', {}))} 个",
            ]
            self.summary_text.setPlainText("\n".join(lines))
        except Exception as e:
            self.summary_text.setPlainText(f"获取摘要失败: {e}")

    # =================================================================
    # Tab 2: KLayout 集成
    # =================================================================
    def _create_klayout_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # Status banner
        status_group = QGroupBox("KLayout 状态")
        status_layout = QVBoxLayout(status_group)
        try:
            from integration.klayout_integration.viewer import KLayoutViewer
            _viewer = KLayoutViewer()
            gui_ok = _viewer.is_gui_available
            api_ok = _viewer.is_api_available
            gui_txt = f"✅ GUI: {_viewer._klayout_path}" if gui_ok else "❌ GUI: 未找到可执行文件"
            api_txt = "✅ Python API (klayout.db): 已安装" if api_ok else "❌ Python API: 未安装 (pip install klayout)"
        except Exception:
            gui_txt = "❌ GUI: 检测失败"
            api_txt = "❌ Python API: 检测失败"
        status_label = QLabel(f"{gui_txt}\n{api_txt}")
        status_label.setStyleSheet("padding: 6px; font-size: 12px;")
        status_label.setWordWrap(True)
        status_layout.addWidget(status_label)
        layout.addWidget(status_group)

        # 查看功能
        view_group = QGroupBox("布局查看")
        view_layout = QHBoxLayout(view_group)
        
        btn_view_klayout = QPushButton("在 KLayout 中打开当前设计")
        btn_view_klayout.setMinimumHeight(40)
        btn_view_klayout.clicked.connect(self._open_in_klayout)
        view_layout.addWidget(btn_view_klayout)
        
        btn_view_gds = QPushButton("在 KLayout 中打开 GDS 文件...")
        btn_view_gds.setMinimumHeight(40)
        btn_view_gds.clicked.connect(self._open_gds_in_klayout)
        view_layout.addWidget(btn_view_gds)
        
        layout.addWidget(view_group)

        # DRC 检查
        drc_group = QGroupBox("DRC 设计规则检查")
        drc_layout = QVBoxLayout(drc_group)
        
        drc_btn_layout = QHBoxLayout()
        btn_run_drc = QPushButton("执行 DRC 检查")
        btn_run_drc.setMinimumHeight(40)
        btn_run_drc.clicked.connect(self._run_drc)
        drc_btn_layout.addWidget(btn_run_drc)
        
        btn_export_drc = QPushButton("导出 DRC 脚本")
        btn_export_drc.clicked.connect(self._export_drc_script)
        drc_btn_layout.addWidget(btn_export_drc)
        drc_layout.addLayout(drc_btn_layout)
        
        # DRC 进度
        self.drc_progress = QProgressBar()
        self.drc_progress.setVisible(False)
        drc_layout.addWidget(self.drc_progress)
        
        # DRC 结果
        self.drc_result_text = QTextEdit()
        self.drc_result_text.setReadOnly(True)
        self.drc_result_text.setPlaceholderText("DRC 检查结果将在这里显示...")
        self.drc_result_text.setMinimumHeight(150)
        drc_layout.addWidget(self.drc_result_text)
        
        layout.addWidget(drc_group)

        # GDS 操作
        gds_group = QGroupBox("GDS 布局操作")
        gds_layout = QHBoxLayout(gds_group)
        
        btn_merge = QPushButton("合并 GDS 文件")
        btn_merge.clicked.connect(self._merge_gds)
        gds_layout.addWidget(btn_merge)
        
        btn_analyze = QPushButton("分析布局")
        btn_analyze.clicked.connect(self._analyze_layout)
        gds_layout.addWidget(btn_analyze)
        
        btn_layer_setup = QPushButton("生成层属性文件")
        btn_layer_setup.clicked.connect(self._setup_layers)
        gds_layout.addWidget(btn_layer_setup)
        
        layout.addWidget(gds_group)
        layout.addStretch()
        return widget

    def _open_in_klayout(self):
        if self.design is None:
            QMessageBox.warning(self, "警告", "未加载设计")
            return
        try:
            import tempfile
            temp_gds = os.path.join(tempfile.gettempdir(), "edaq_klayout_view.gds")
            self.design.gds.save_gds(temp_gds)
            self._try_open_klayout(temp_gds)
        except Exception as e:
            QMessageBox.critical(self, "错误", f"无法打开 KLayout:\n{e}")

    def _open_gds_in_klayout(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择 GDS 文件", "", "GDSII Files (*.gds);;All Files (*)"
        )
        if not path:
            return
        try:
            self._try_open_klayout(path)
        except Exception as e:
            QMessageBox.critical(self, "错误", f"无法打开 KLayout:\n{e}")

    def _try_open_klayout(self, gds_path):
        """Try to open a GDS file in KLayout, with fallback options."""
        from integration.klayout_integration.viewer import KLayoutViewer
        viewer = KLayoutViewer()

        if viewer.is_gui_available:
            viewer.open_gds(gds_path)
            self.statusBar_msg("已在 KLayout 中打开设计")
            return

        # KLayout GUI not found — offer to browse or use API
        api_status = "KLayout Python API 已安装" if viewer.is_api_available else "KLayout Python API 未安装"
        reply = QMessageBox.question(
            self, "KLayout GUI 未找到",
            f"KLayout GUI 可执行文件未自动检测到。\n\n"
            f"状态: {api_status}\n\n"
            f"请选择操作:\n"
            f"  • [Yes] 手动浏览 KLayout 可执行文件位置\n"
            f"  • [No]  使用内置 2D 编辑器打开 GDS\n\n"
            f"如需安装 KLayout GUI，请访问:\n"
            f"  https://www.klayout.de/build.html",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            exe_filter = "Executables (*.exe);;All Files (*)" if os.name == 'nt' else "All Files (*)"
            exe_path, _ = QFileDialog.getOpenFileName(
                self, "选择 KLayout 可执行文件", "", exe_filter
            )
            if exe_path and os.path.isfile(exe_path):
                viewer.set_klayout_path(exe_path)
                viewer.open_gds(gds_path)
                self.statusBar_msg(f"已在 KLayout 中打开: {exe_path}")
                return

        # Fallback: load into built-in 2D editor
        main_win = self.parent() if callable(getattr(self, 'parent', None)) else self.parent
        if main_win and hasattr(main_win, 'display_area'):
            display = main_win.display_area
            if hasattr(display, 'interactive_editor'):
                editor = display.interactive_editor
                ok = editor.scene.load_gds_file(gds_path)
                if ok:
                    editor._fit_view()
                    display.setCurrentWidget(editor)
                    self.statusBar_msg("设计已加载到内置 2D 编辑器")
                    return

        # Final fallback with API
        if viewer.is_api_available:
            try:
                layout = viewer.load_gds(gds_path)
                cell_names = viewer.get_cell_names()
                layers = viewer.get_layer_info()
                bbox = viewer.get_bounding_box()
                QMessageBox.information(
                    self, "GDS 已通过 KLayout API 加载",
                    f"GDS 文件已通过 KLayout Python API 成功解析:\n\n"
                    f"  Cells: {len(cell_names)}\n"
                    f"  Layers: {len(layers)}\n"
                    f"  Bounding box: {bbox}\n\n"
                    f"Cell 列表: {', '.join(cell_names[:10])}"
                )
                self.statusBar_msg("GDS 已通过 KLayout API 解析")
            except Exception as e:
                QMessageBox.warning(self, "错误", f"KLayout API 解析失败:\n{e}")
        else:
            QMessageBox.warning(
                self, "KLayout 不可用",
                "KLayout GUI 和 Python API 均不可用。\n\n"
                "请安装:\n"
                "  • KLayout GUI: https://www.klayout.de\n"
                "  • 或 Python API: pip install klayout"
            )

    def _run_drc(self):
        if self.design is None:
            QMessageBox.warning(self, "警告", "未加载设计")
            return
        
        try:
            import tempfile
            temp_gds = os.path.join(tempfile.gettempdir(), "edaq_drc_check.gds")
            self.design.gds.save_gds(temp_gds)
            
            self.drc_progress.setVisible(True)
            self.drc_progress.setRange(0, 0)  # 不确定进度
            self.drc_result_text.setPlainText("正在执行 DRC 检查...")
            
            self._drc_worker = DRCWorker(temp_gds)
            self._drc_worker.finished.connect(self._on_drc_finished)
            self._drc_worker.error.connect(self._on_drc_error)
            self._drc_worker.progress.connect(
                lambda msg: self.drc_result_text.setPlainText(msg)
            )
            self._drc_worker.start()
        except Exception as e:
            self.drc_progress.setVisible(False)
            QMessageBox.critical(self, "错误", f"DRC 检查失败:\n{e}")

    def _on_drc_finished(self, results):
        self.drc_progress.setVisible(False)
        try:
            from integration.klayout_integration.drc import KLayoutDRC
            drc = KLayoutDRC()
            report = drc.format_report(results)
            self.drc_result_text.setPlainText(report)
        except Exception:
            status = "通过" if results.get("passed") else "未通过"
            text = f"DRC 状态: {status}\n违规数: {results.get('total_violations', 0)}\n"
            for rule, count in results.get("summary", {}).items():
                text += f"  {rule}: {count} 处违规\n"
            self.drc_result_text.setPlainText(text)

    def _on_drc_error(self, error_msg):
        self.drc_progress.setVisible(False)
        self.drc_result_text.setPlainText(f"DRC 检查出错:\n{error_msg}")

    def _export_drc_script(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "保存 DRC 脚本", "quantum_chip.lydrc", 
            "KLayout DRC Script (*.lydrc);;All Files (*)"
        )
        if not path:
            return
        try:
            from integration.klayout_integration.drc import KLayoutDRC
            drc = KLayoutDRC()
            drc.generate_drc_script(path)
            QMessageBox.information(self, "成功", f"DRC 脚本已保存:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"导出失败:\n{e}")

    def _merge_gds(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择要合并的 GDS 文件", "", "GDSII Files (*.gds);;All Files (*)"
        )
        if not files or len(files) < 2:
            return
        
        out_path, _ = QFileDialog.getSaveFileName(
            self, "保存合并后的 GDS", "merged.gds", "GDSII Files (*.gds)"
        )
        if not out_path:
            return
        
        try:
            from integration.klayout_integration.viewer import KLayoutViewer
            viewer = KLayoutViewer()
            viewer.merge_gds_files(files, out_path)
            QMessageBox.information(self, "成功", f"已合并 {len(files)} 个文件到:\n{out_path}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"合并失败:\n{e}")

    def _analyze_layout(self):
        if self.design is None:
            QMessageBox.warning(self, "警告", "未加载设计")
            return
        try:
            import tempfile
            temp_gds = os.path.join(tempfile.gettempdir(), "edaq_analyze.gds")
            self.design.gds.save_gds(temp_gds)
            
            from integration.klayout_integration.adapter import KLayoutAdapter
            adapter = KLayoutAdapter()
            analysis = adapter.analyze_layout(temp_gds)
            
            text = "布局分析结果:\n" + "=" * 40 + "\n"
            text += f"Cell 数量: {analysis.get('cell_count', 'N/A')}\n"
            text += f"层数量: {analysis.get('layer_count', 'N/A')}\n"
            if "chip_size" in analysis:
                cs = analysis["chip_size"]
                text += f"芯片宽: {cs.get('width_mm', 'N/A'):.2f} mm\n"
                text += f"芯片高: {cs.get('height_mm', 'N/A'):.2f} mm\n"
            if "cells" in analysis:
                text += f"\nCells: {', '.join(analysis['cells'][:10])}\n"
            
            self.drc_result_text.setPlainText(text)
            self.tabs.setCurrentIndex(1)  # 切换到 KLayout tab
        except Exception as e:
            QMessageBox.critical(self, "错误", f"分析失败:\n{e}")

    def _setup_layers(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "保存层属性文件", "quantum_chip.lyp",
            "KLayout Layer Properties (*.lyp);;All Files (*)"
        )
        if not path:
            return
        try:
            from integration.klayout_integration.adapter import KLayoutAdapter
            adapter = KLayoutAdapter()
            adapter.setup_quantum_chip_layers(path)
            QMessageBox.information(self, "成功", f"层属性文件已保存:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"保存失败:\n{e}")

    # =================================================================
    # Tab 3: Qiskit Metal 集成
    # =================================================================
    def _create_metal_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 参数转换
        convert_group = QGroupBox("设计参数转换 (EDA-Q -> Metal)")
        convert_layout = QVBoxLayout(convert_group)
        
        btn_convert = QPushButton("转换当前设计到 Metal 格式")
        btn_convert.setMinimumHeight(40)
        btn_convert.clicked.connect(self._convert_to_metal)
        convert_layout.addWidget(btn_convert)
        
        self.metal_result_text = QTextEdit()
        self.metal_result_text.setReadOnly(True)
        self.metal_result_text.setPlaceholderText("Metal 转换结果将在这里显示...")
        self.metal_result_text.setMinimumHeight(200)
        convert_layout.addWidget(self.metal_result_text)
        
        layout.addWidget(convert_group)

        # Metal 同步
        sync_group = QGroupBox("Metal Design 同步")
        sync_layout = QVBoxLayout(sync_group)
        
        sync_btn_layout = QHBoxLayout()
        btn_sync_to = QPushButton("同步到 Metal Design")
        btn_sync_to.setMinimumHeight(36)
        btn_sync_to.clicked.connect(self._sync_to_metal)
        sync_btn_layout.addWidget(btn_sync_to)
        
        btn_metal_gui = QPushButton("打开 Metal GUI")
        btn_metal_gui.clicked.connect(self._open_metal_gui)
        sync_btn_layout.addWidget(btn_metal_gui)
        sync_layout.addLayout(sync_btn_layout)
        
        self.metal_sync_progress = QProgressBar()
        self.metal_sync_progress.setVisible(False)
        sync_layout.addWidget(self.metal_sync_progress)
        
        layout.addWidget(sync_group)

        # 仿真
        sim_group = QGroupBox("Metal 仿真导出")
        sim_layout = QHBoxLayout(sim_group)
        
        btn_metal_gds = QPushButton("通过 Metal 导出 GDS")
        btn_metal_gds.clicked.connect(self._export_metal_gds)
        sim_layout.addWidget(btn_metal_gds)
        
        btn_lom = QPushButton("LOM 分析")
        btn_lom.clicked.connect(self._run_lom)
        sim_layout.addWidget(btn_lom)
        
        btn_epr = QPushButton("EPR 分析")
        btn_epr.clicked.connect(self._run_epr)
        sim_layout.addWidget(btn_epr)
        
        layout.addWidget(sim_group)
        layout.addStretch()
        return widget

    def _convert_to_metal(self):
        if self.design is None:
            QMessageBox.warning(self, "警告", "未加载设计")
            return
        try:
            from integration.qiskit_metal.component_converter import ComponentConverter
            converter = ComponentConverter()
            ops = self.design.extract_options()
            result = converter.convert_edaq_design_to_metal(ops)
            
            text = "Metal 参数转换结果:\n" + "=" * 40 + "\n"
            text += f"芯片信息: {len(result.get('chip_info', {}))} 个\n"
            text += f"Qubits: {len(result.get('qubits', []))} 个\n"
            text += f"耦合线: {len(result.get('coupling_lines', []))} 个\n"
            text += f"读出线: {len(result.get('readout_lines', []))} 个\n\n"
            
            # 显示 qubit 详情
            for q in result.get("qubits", [])[:5]:
                text += f"--- {q.get('name', 'Unknown')} ---\n"
                text += f"  Metal 类型: {q.get('type', 'N/A')}\n"
                for k, v in q.get("options", {}).items():
                    text += f"  {k}: {v}\n"
                text += "\n"
            
            self.metal_result_text.setPlainText(text)
        except Exception as e:
            QMessageBox.critical(self, "错误", f"转换失败:\n{e}")

    def _sync_to_metal(self):
        if self.design is None:
            QMessageBox.warning(self, "警告", "未加载设计")
            return
        
        self.metal_sync_progress.setVisible(True)
        self.metal_sync_progress.setRange(0, 0)
        
        self._metal_worker = MetalSyncWorker(self.design)
        self._metal_worker.finished.connect(self._on_metal_sync_finished)
        self._metal_worker.error.connect(self._on_metal_sync_error)
        self._metal_worker.start()

    def _on_metal_sync_finished(self, summary):
        self.metal_sync_progress.setVisible(False)
        text = "Metal 同步完成:\n" + "=" * 40 + "\n"
        text += f"Qubits: {summary.get('qubits', 0)} 个\n"
        text += f"耦合线: {summary.get('coupling_lines', 0)} 个\n"
        text += f"读出线: {summary.get('readout_lines', 0)} 个\n"
        self.metal_result_text.setPlainText(text)

    def _on_metal_sync_error(self, error_msg):
        self.metal_sync_progress.setVisible(False)
        self.metal_result_text.setPlainText(f"Metal 同步出错:\n{error_msg}")

    def _open_metal_gui(self):
        try:
            from integration.qiskit_metal.metal_renderer import MetalRendererBridge
            bridge = MetalRendererBridge()
            if not bridge.is_available:
                QMessageBox.warning(self, "警告", 
                    "Qiskit Metal 未安装。\n请运行: pip install qiskit-metal")
                return
            bridge.create_metal_design("EDA-Q Design")
            gui = bridge.get_metal_gui()
            QMessageBox.information(self, "信息", "Metal GUI 已启动")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"无法启动 Metal GUI:\n{e}")

    def _export_metal_gds(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "通过 Metal 导出 GDS", "metal_output.gds",
            "GDSII Files (*.gds);;All Files (*)"
        )
        if not path:
            return
        QMessageBox.information(self, "提示", 
            "Metal GDS 导出需要先同步设计到 Metal。\n请先点击'同步到 Metal Design'。")

    def _run_lom(self):
        QMessageBox.information(self, "LOM 分析", 
            "LOM (Lumped Oscillator Model) 分析需要:\n"
            "1. 安装 Qiskit Metal\n"
            "2. 安装 Ansys Electronics Desktop\n"
            "3. 先同步设计到 Metal\n\n"
            "请通过'同步到 Metal Design'开始。")

    def _run_epr(self):
        QMessageBox.information(self, "EPR 分析",
            "EPR (Energy Participation Ratio) 分析需要:\n"
            "1. 安装 Qiskit Metal\n"
            "2. 安装 Ansys HFSS\n"
            "3. 先同步设计到 Metal\n\n"
            "请通过'同步到 Metal Design'开始。")

    # =================================================================
    # Tab 5: Simulation Service
    # =================================================================
    def _create_simulation_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # Config
        config_group = QGroupBox("仿真配置")
        cfg_layout = QGridLayout(config_group)

        cfg_layout.addWidget(QLabel("仿真类型:"), 0, 0)
        self.sim_type_combo = QComboBox()
        self.sim_type_combo.addItem("Eigenmode", "eigenmode")
        self.sim_type_combo.addItem("Driven Modal (S-param)", "driven_modal")
        self.sim_type_combo.addItem("Capacitance (Q3D)", "capacitance")
        self.sim_type_combo.addItem("EPR Analysis", "epr")
        self.sim_type_combo.addItem("LOM Analysis", "lom")
        cfg_layout.addWidget(self.sim_type_combo, 0, 1)

        cfg_layout.addWidget(QLabel("模式数:"), 1, 0)
        self.sim_nmodes = QSpinBox()
        self.sim_nmodes.setRange(1, 50)
        self.sim_nmodes.setValue(6)
        cfg_layout.addWidget(self.sim_nmodes, 1, 1)

        cfg_layout.addWidget(QLabel("频率范围 (GHz):"), 2, 0)
        freq_row = QHBoxLayout()
        self.sim_fmin = QDoubleSpinBox()
        self.sim_fmin.setRange(0.1, 50)
        self.sim_fmin.setValue(1.0)
        freq_row.addWidget(self.sim_fmin)
        freq_row.addWidget(QLabel("–"))
        self.sim_fmax = QDoubleSpinBox()
        self.sim_fmax.setRange(0.1, 50)
        self.sim_fmax.setValue(12.0)
        freq_row.addWidget(self.sim_fmax)
        cfg_layout.addLayout(freq_row, 2, 1)

        layout.addWidget(config_group)

        # Actions
        btn_row = QHBoxLayout()
        btn_submit = QPushButton("提交仿真")
        btn_submit.setMinimumHeight(36)
        btn_submit.setStyleSheet("background-color:#27ae60; color:white; font-weight:bold;")
        btn_submit.clicked.connect(self._submit_simulation)
        btn_row.addWidget(btn_submit)

        btn_ai_cfg = QPushButton("AI 推荐配置")
        btn_ai_cfg.clicked.connect(self._ai_recommend_sim)
        btn_row.addWidget(btn_ai_cfg)
        layout.addLayout(btn_row)

        # Job list
        jobs_group = QGroupBox("仿真任务")
        jobs_layout = QVBoxLayout(jobs_group)
        self.sim_job_table = QTableWidget(0, 4)
        self.sim_job_table.setHorizontalHeaderLabels(["Job ID", "类型", "状态", "时间"])
        self.sim_job_table.horizontalHeader().setStretchLastSection(True)
        jobs_layout.addWidget(self.sim_job_table)
        layout.addWidget(jobs_group)

        # Results
        result_group = QGroupBox("仿真结果")
        result_layout = QVBoxLayout(result_group)
        self.sim_result_text = QTextEdit()
        self.sim_result_text.setReadOnly(True)
        self.sim_result_text.setPlaceholderText("仿真结果将在这里显示...")
        self.sim_result_text.setMinimumHeight(120)
        result_layout.addWidget(self.sim_result_text)
        layout.addWidget(result_group)

        layout.addStretch()
        return widget

    def _get_sim_service(self):
        if not hasattr(self, '_sim_service') or self._sim_service is None:
            try:
                from integration.simulation.job_manager import SimulationService
                self._sim_service = SimulationService()
                self._sim_service.set_on_complete(self._on_sim_complete)
            except Exception as exc:
                logger.warning("SimulationService init failed: %s", exc)
                self._sim_service = None
        return self._sim_service

    def _submit_simulation(self):
        svc = self._get_sim_service()
        if svc is None:
            QMessageBox.warning(self, "警告", "仿真服务不可用")
            return
        try:
            from integration.simulation.config import SimulationConfig, SimulationType
            st_map = {
                "eigenmode": SimulationType.EIGENMODE,
                "driven_modal": SimulationType.DRIVEN_MODAL,
                "capacitance": SimulationType.CAPACITANCE,
                "epr": SimulationType.EPR,
                "lom": SimulationType.LOM,
            }
            st = st_map.get(self.sim_type_combo.currentData(), SimulationType.EIGENMODE)
            cfg = SimulationConfig(
                sim_type=st,
                n_modes=self.sim_nmodes.value(),
                freq_min=self.sim_fmin.value(),
                freq_max=self.sim_fmax.value(),
            )
            job_id = svc.submit_simulation(cfg)
            self._refresh_sim_jobs()
            self.sim_result_text.setPlainText(f"已提交仿真任务: {job_id}")
        except Exception as exc:
            QMessageBox.critical(self, "错误", f"提交失败:\n{exc}")

    def _on_sim_complete(self, job):
        """Callback from SimulationService when a job finishes."""
        self._refresh_sim_jobs()
        import json
        self.sim_result_text.setPlainText(
            f"Job {job.job_id} — {job.status.value}\n"
            f"结果:\n{json.dumps(job.result, indent=2, ensure_ascii=False)}"
        )

    def _refresh_sim_jobs(self):
        svc = self._get_sim_service()
        if svc is None:
            return
        jobs = svc.list_jobs()
        self.sim_job_table.setRowCount(len(jobs))
        for i, job in enumerate(jobs):
            self.sim_job_table.setItem(i, 0, QTableWidgetItem(job.job_id))
            self.sim_job_table.setItem(i, 1, QTableWidgetItem(job.config.sim_type.value))
            self.sim_job_table.setItem(i, 2, QTableWidgetItem(job.status.value))
            import time as _time
            elapsed = (job.finished_at or _time.time()) - job.created_at
            self.sim_job_table.setItem(i, 3, QTableWidgetItem(f"{elapsed:.1f}s"))

    def _ai_recommend_sim(self):
        try:
            from integration.simulation.config import SimulationConfigService
            design_info = {}
            if self.design:
                try:
                    ops = self.design.extract_options()
                    design_info["num_qubits"] = len(ops.get("gds", {}).get("qubits", {}))
                except Exception:
                    pass
            cfg = SimulationConfigService.get_ai_recommendation(design_info)
            self.sim_nmodes.setValue(cfg.n_modes)
            self.sim_result_text.setPlainText(
                f"AI 推荐配置:\n"
                f"  类型: {cfg.sim_type.value}\n"
                f"  模式数: {cfg.n_modes}\n"
                f"  网格细化: {cfg.mesh_refinement_cycles} 轮\n"
                f"  自适应频率: {cfg.adaptive_frequency} GHz"
            )
        except Exception as exc:
            self.sim_result_text.setPlainText(f"AI 推荐失败: {exc}")

    # =================================================================
    # Tab 6: Collaborative Design
    # =================================================================
    def _create_collaboration_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # Connection
        conn_group = QGroupBox("连接设置")
        conn_layout = QGridLayout(conn_group)

        conn_layout.addWidget(QLabel("服务器地址:"), 0, 0)
        self.collab_url_edit = QLineEdit("ws://localhost:8765")
        conn_layout.addWidget(self.collab_url_edit, 0, 1)

        conn_layout.addWidget(QLabel("用户名:"), 1, 0)
        self.collab_user_edit = QLineEdit("Designer")
        conn_layout.addWidget(self.collab_user_edit, 1, 1)

        btn_row = QHBoxLayout()
        self.collab_connect_btn = QPushButton("连接")
        self.collab_connect_btn.setMinimumHeight(34)
        self.collab_connect_btn.setStyleSheet(
            "background-color:#27ae60; color:white; font-weight:bold;"
        )
        self.collab_connect_btn.clicked.connect(self._collab_connect)
        btn_row.addWidget(self.collab_connect_btn)

        self.collab_disconnect_btn = QPushButton("断开")
        self.collab_disconnect_btn.setEnabled(False)
        self.collab_disconnect_btn.clicked.connect(self._collab_disconnect)
        btn_row.addWidget(self.collab_disconnect_btn)
        conn_layout.addLayout(btn_row, 2, 0, 1, 2)

        self.collab_status_label = QLabel("未连接")
        self.collab_status_label.setStyleSheet("color: #e74c3c; font-weight: bold;")
        conn_layout.addWidget(self.collab_status_label, 3, 0, 1, 2)
        layout.addWidget(conn_group)

        # Online users
        users_group = QGroupBox("在线用户")
        users_layout = QVBoxLayout(users_group)
        self.collab_user_list = QListWidget()
        self.collab_user_list.setMaximumHeight(120)
        users_layout.addWidget(self.collab_user_list)
        layout.addWidget(users_group)

        # Activity log
        log_group = QGroupBox("协同活动日志")
        log_layout = QVBoxLayout(log_group)
        self.collab_log = QTextEdit()
        self.collab_log.setReadOnly(True)
        self.collab_log.setPlaceholderText("协同操作日志...")
        self.collab_log.setMinimumHeight(150)
        log_layout.addWidget(self.collab_log)
        layout.addWidget(log_group)

        layout.addStretch()
        return widget

    def _get_collab_client(self):
        if not hasattr(self, '_collab_client') or self._collab_client is None:
            try:
                from integration.collaboration.client import CollaborationClient
                self._collab_client = CollaborationClient()
                self._collab_client.connected.connect(self._on_collab_connected)
                self._collab_client.disconnected.connect(self._on_collab_disconnected)
                self._collab_client.user_list_changed.connect(self._on_collab_users)
                self._collab_client.remote_update.connect(self._on_collab_remote)
                self._collab_client.error.connect(
                    lambda msg: self.collab_log.append(f"[错误] {msg}")
                )
            except Exception as exc:
                logger.warning("CollaborationClient init failed: %s", exc)
                self._collab_client = None
        return self._collab_client

    def _collab_connect(self):
        client = self._get_collab_client()
        if client is None:
            QMessageBox.warning(self, "警告", "协同模块不可用")
            return
        url = self.collab_url_edit.text().strip()
        user = self.collab_user_edit.text().strip() or "Designer"
        client.connect(url, project_id="default", user_name=user)
        self.collab_log.append(f"正在连接 {url} ...")

    def _collab_disconnect(self):
        client = self._get_collab_client()
        if client:
            client.disconnect()

    def _on_collab_connected(self):
        self.collab_status_label.setText("已连接")
        self.collab_status_label.setStyleSheet("color: #27ae60; font-weight: bold;")
        self.collab_connect_btn.setEnabled(False)
        self.collab_disconnect_btn.setEnabled(True)
        self.collab_log.append("[系统] 已连接到协同服务器")

    def _on_collab_disconnected(self):
        self.collab_status_label.setText("未连接")
        self.collab_status_label.setStyleSheet("color: #e74c3c; font-weight: bold;")
        self.collab_connect_btn.setEnabled(True)
        self.collab_disconnect_btn.setEnabled(False)
        self.collab_log.append("[系统] 已断开连接")

    def _on_collab_users(self, users):
        self.collab_user_list.clear()
        for u in users:
            self.collab_user_list.addItem(u)

    def _on_collab_remote(self, msg):
        self.collab_log.append(
            f"[{msg.user_name}] {msg.action.value}: {msg.payload}"
        )

    # =================================================================
    # Tab 4: KQCircuits 集成
    # =================================================================
    def _create_kqc_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # 组件库浏览
        lib_group = QGroupBox("KQCircuits 组件库")
        lib_layout = QVBoxLayout(lib_group)
        
        btn_list = QPushButton("列出可用组件")
        btn_list.clicked.connect(self._list_kqc_components)
        lib_layout.addWidget(btn_list)
        
        self.kqc_list = QListWidget()
        self.kqc_list.setMinimumHeight(120)
        lib_layout.addWidget(self.kqc_list)
        
        layout.addWidget(lib_group)

        # 组件导入
        import_group = QGroupBox("导入 KQCircuits 组件")
        import_layout = QGridLayout(import_group)
        
        import_layout.addWidget(QLabel("组件类型:"), 0, 0)
        self.kqc_type_combo = QComboBox()
        self.kqc_type_combo.addItems([
            "Swissmon", "DoublePads", "SingleIslandQubit",
            "CouplerSimple", "CouplerTwinLine", "CouplerFluxLobe",
            "Airbridge", "FlipChipConnector"
        ])
        import_layout.addWidget(self.kqc_type_combo, 0, 1)
        
        import_layout.addWidget(QLabel("组件名称:"), 1, 0)
        self.kqc_name_edit = QLineEdit()
        self.kqc_name_edit.setPlaceholderText("例如: Q_kqc_0")
        import_layout.addWidget(self.kqc_name_edit, 1, 1)
        
        btn_import = QPushButton("导入到 EDA-Q")
        btn_import.clicked.connect(self._import_kqc_component)
        import_layout.addWidget(btn_import, 2, 0, 1, 2)
        
        layout.addWidget(import_group)

        # 格式转换
        convert_group = QGroupBox("设计格式转换")
        convert_layout = QHBoxLayout(convert_group)
        
        btn_to_kqc = QPushButton("导出到 KQCircuits 格式")
        btn_to_kqc.clicked.connect(self._export_to_kqc)
        convert_layout.addWidget(btn_to_kqc)
        
        btn_mapping = QPushButton("查看类型映射表")
        btn_mapping.clicked.connect(self._show_type_mapping)
        convert_layout.addWidget(btn_mapping)
        
        layout.addWidget(convert_group)

        # 结果显示
        self.kqc_result_text = QTextEdit()
        self.kqc_result_text.setReadOnly(True)
        self.kqc_result_text.setPlaceholderText("KQCircuits 操作结果...")
        self.kqc_result_text.setMinimumHeight(120)
        layout.addWidget(self.kqc_result_text)

        layout.addStretch()
        return widget

    def _list_kqc_components(self):
        try:
            from integration.kqcircuits_integration.component_library import KQCComponentLibrary
            lib = KQCComponentLibrary()
            components = lib.list_all_components()
            
            self.kqc_list.clear()
            for category, items in components.items():
                header = QListWidgetItem(f"== {category.upper()} ==")
                header.setFont(QFont("Segoe UI", 10, QFont.Bold))
                self.kqc_list.addItem(header)
                for item in items:
                    self.kqc_list.addItem(
                        f"  {item.get('name', '?')} - {item.get('description', '')}"
                    )
        except Exception as e:
            QMessageBox.critical(self, "错误", f"获取组件列表失败:\n{e}")

    def _import_kqc_component(self):
        kqc_type = self.kqc_type_combo.currentText()
        comp_name = self.kqc_name_edit.text().strip() or f"kqc_{kqc_type}_0"
        
        try:
            from integration.kqcircuits_integration.adapter import KQCircuitsAdapter
            adapter = KQCircuitsAdapter()
            
            # 使用默认参数导入
            if kqc_type in ("Swissmon", "DoublePads", "SingleIslandQubit"):
                edaq_ops = adapter.import_qubit(kqc_type, {}, comp_name)
                category = "qubit"
            else:
                edaq_ops = adapter.import_coupler(kqc_type, {}, comp_name)
                category = "coupler"
            
            text = f"已导入 KQCircuits {category}: {kqc_type}\n"
            text += f"EDA-Q 名称: {comp_name}\n"
            text += f"EDA-Q 类型: {edaq_ops.get('type', 'N/A')}\n\n"
            text += "转换后的参数:\n"
            for k, v in edaq_ops.items():
                text += f"  {k}: {v}\n"
            
            self.kqc_result_text.setPlainText(text)
            QMessageBox.information(self, "成功", f"已导入 {kqc_type} -> {comp_name}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"导入失败:\n{e}")

    def _export_to_kqc(self):
        if self.design is None:
            QMessageBox.warning(self, "警告", "未加载设计")
            return
        try:
            from integration.kqcircuits_integration.adapter import KQCircuitsAdapter
            adapter = KQCircuitsAdapter()
            adapter.from_edaq_design(self.design)
            kqc_design = adapter.export_to_kqc()
            
            text = "KQCircuits 格式导出:\n" + "=" * 40 + "\n"
            text += f"Qubits: {len(kqc_design.get('qubits', []))} 个\n"
            text += f"Couplers: {len(kqc_design.get('couplers', []))} 个\n\n"
            
            for q in kqc_design.get("qubits", [])[:5]:
                text += f"  {q.get('name', '?')} -> KQC 类型: {q.get('type', 'N/A')}\n"
            
            self.kqc_result_text.setPlainText(text)
        except Exception as e:
            QMessageBox.critical(self, "错误", f"导出失败:\n{e}")

    def _show_type_mapping(self):
        try:
            from integration.kqcircuits_integration.component_library import KQCComponentLibrary
            from integration.qiskit_metal.component_converter import ComponentConverter
            
            lib = KQCComponentLibrary()
            conv = ComponentConverter()
            
            text = "组件类型映射表\n" + "=" * 60 + "\n\n"
            
            text += "EDA-Q -> Qiskit Metal:\n" + "-" * 40 + "\n"
            for edaq, metal in conv.EDAQ_TO_METAL_MAP.items():
                text += f"  {edaq:30s} -> {metal}\n"
            
            text += "\nEDA-Q -> KQCircuits:\n" + "-" * 40 + "\n"
            for edaq, kqc in lib.EDAQ_TO_KQC_MAP.items():
                text += f"  {edaq:30s} -> {kqc}\n"
            
            text += "\nKQCircuits -> EDA-Q:\n" + "-" * 40 + "\n"
            for kqc, edaq in lib.KQC_TO_EDAQ_MAP.items():
                text += f"  {kqc:30s} -> {edaq}\n"
            
            self.kqc_result_text.setPlainText(text)
        except Exception as e:
            QMessageBox.critical(self, "错误", f"获取映射表失败:\n{e}")

    # =================================================================
    # 工具方法
    # =================================================================
    def _check_backend(self, name):
        try:
            if name == "qiskit_metal":
                import qiskit_metal
                return True
            elif name == "klayout":
                import klayout.db
                return True
            elif name == "kqcircuits":
                from kqcircuits.elements.element import Element
                return True
        except ImportError:
            return False
        return False

    def statusBar_msg(self, msg):
        """尝试显示状态栏消息"""
        try:
            if self.parent() and hasattr(self.parent(), 'statusBar'):
                self.parent().statusBar().showMessage(msg, 5000)
        except Exception:
            pass


# =================================================================
# 跨平台导出对话框
# =================================================================

class Dialog_CrossPlatformExport(QDialog):
    """跨平台导出对话框"""
    designUpdated = pyqtSignal(object)

    def __init__(self, design=None, parent=None):
        super().__init__(parent)
        self.design = design
        self.setWindowTitle("跨平台导出")
        self.setMinimumSize(500, 400)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        title = QLabel("跨平台导出")
        title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        # 输出目录
        dir_layout = QHBoxLayout()
        dir_layout.addWidget(QLabel("输出目录:"))
        self.dir_edit = QLineEdit("./export")
        dir_layout.addWidget(self.dir_edit)
        btn_browse = QPushButton("浏览...")
        btn_browse.clicked.connect(self._browse_dir)
        dir_layout.addWidget(btn_browse)
        layout.addLayout(dir_layout)

        # 导出选项
        options_group = QGroupBox("导出内容")
        options_layout = QVBoxLayout(options_group)
        self.chk_gds = QCheckBox("EDA-Q GDS 文件")
        self.chk_gds.setChecked(True)
        self.chk_metal = QCheckBox("Qiskit Metal 参数")
        self.chk_metal.setChecked(True)
        self.chk_kqc = QCheckBox("KQCircuits 参数")
        self.chk_kqc.setChecked(True)
        self.chk_lyp = QCheckBox("KLayout 层属性文件")
        self.chk_lyp.setChecked(True)
        self.chk_drc = QCheckBox("DRC 脚本")
        self.chk_drc.setChecked(True)
        for chk in (self.chk_gds, self.chk_metal, self.chk_kqc, self.chk_lyp, self.chk_drc):
            options_layout.addWidget(chk)
        layout.addWidget(options_group)

        # 结果
        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setMaximumHeight(100)
        layout.addWidget(self.result_text)

        # 按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_export = QPushButton("开始导出")
        btn_export.setMinimumHeight(36)
        btn_export.clicked.connect(self._do_export)
        btn_layout.addWidget(btn_export)
        btn_close = QPushButton("关闭")
        btn_close.clicked.connect(self.close)
        btn_layout.addWidget(btn_close)
        layout.addLayout(btn_layout)

    def _browse_dir(self):
        dir_path = QFileDialog.getExistingDirectory(self, "选择输出目录")
        if dir_path:
            self.dir_edit.setText(dir_path)

    def _do_export(self):
        if self.design is None:
            QMessageBox.warning(self, "警告", "未加载设计")
            return
        
        output_dir = self.dir_edit.text().strip()
        if not output_dir:
            QMessageBox.warning(self, "警告", "请指定输出目录")
            return
        
        try:
            os.makedirs(output_dir, exist_ok=True)
            results = []
            
            if self.chk_gds.isChecked():
                gds_path = os.path.join(output_dir, "edaq_design.gds")
                self.design.gds.save_gds(gds_path)
                results.append(f"GDS: {gds_path}")
            
            if self.chk_metal.isChecked():
                from integration.qiskit_metal.component_converter import ComponentConverter
                converter = ComponentConverter()
                ops = self.design.extract_options()
                converter.convert_edaq_design_to_metal(ops)
                results.append("Metal 参数: 已转换")
            
            if self.chk_kqc.isChecked():
                from integration.kqcircuits_integration.adapter import KQCircuitsAdapter
                adapter = KQCircuitsAdapter()
                adapter.from_edaq_design(self.design)
                adapter.export_to_kqc()
                results.append("KQCircuits 参数: 已转换")
            
            if self.chk_lyp.isChecked():
                from integration.klayout_integration.adapter import KLayoutAdapter
                ka = KLayoutAdapter()
                lyp_path = os.path.join(output_dir, "quantum_chip.lyp")
                ka.setup_quantum_chip_layers(lyp_path)
                results.append(f"层属性: {lyp_path}")
            
            if self.chk_drc.isChecked():
                from integration.klayout_integration.drc import KLayoutDRC
                drc = KLayoutDRC()
                drc_path = os.path.join(output_dir, "quantum_chip.lydrc")
                drc.generate_drc_script(drc_path)
                results.append(f"DRC 脚本: {drc_path}")
            
            self.result_text.setPlainText("导出完成:\n" + "\n".join(results))
            QMessageBox.information(self, "成功", f"跨平台导出完成!\n输出目录: {output_dir}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"导出失败:\n{e}")
