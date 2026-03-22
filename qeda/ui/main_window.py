"""
Q-EDA Main Window (PySide6/Qt6).

Industrial-grade MDI desktop application with:
  - Menu bar, tool bars, status bar
  - Dock widgets: Project Explorer, Component Library, Properties, Console, AetherQ Chat
  - Central MDI area with tabbed design canvases
  - MVVM data binding via ViewModels
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QSize, QSettings, QTimer
from PySide6.QtGui import QAction, QIcon, QKeySequence, QFont, QDesktopServices, QGuiApplication
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (
    QMainWindow,
    QApplication,
    QDialog,
    QDockWidget,
    QLabel,
    QMenuBar,
    QMdiArea,
    QMdiSubWindow,
    QStatusBar,
    QTabWidget,
    QTextEdit,
    QToolBar,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
    QSplitter,
    QMessageBox,
    QFileDialog,
)

from qeda.config import get_config
from qeda.models.component import ComponentInstance, XMON_TRANSMON
from qeda.models.design import Design
from qeda.models.topology import Topology, TopologyType
from qeda.ui.viewmodels.design_vm import DesignViewModel
from qeda.ui.views.canvas import DesignCanvas
from qeda.ui.views.canvas.design_canvas import scene_to_design_x, scene_to_design_y
from qeda.ui.views.dialogs.new_design_dialog import NewDesignDialog
from qeda.core.codegen.synchronizer import CodeSynchronizer, SyncSource
from qeda.core.events import ComponentModifiedEvent, get_event_bus
from qeda.ui.views.panels.component_library_panel import ComponentLibraryPanel
from qeda.ui.views.panels.code_editor_panel import CodeEditorPanel
from qeda.ui.views.panels.sample_library_panel import SampleLibraryPanel
from qeda.ui.views.panels.gds_viewer_panel import GDSViewerPanel
from qeda.ui.views.panels.gds_compare_panel import GDSComparePanel
from qeda.version import APP_DISPLAY_NAME, __version__

_STYLE_DIR = Path(__file__).parent / "styles"


class QEDAMainWindow(QMainWindow):
    """
    Main application window for Q-EDA.

    Layout:
    ┌──────────────────────────────────────────────────┐
    │ Menu Bar                                         │
    ├──────────────────────────────────────────────────┤
    │ Tool Bar                                         │
    ├───────────┬──────────────────────┬───────────────┤
    │ Project   │                      │ Properties    │
    │ Explorer  │   Central Canvas     │ Panel         │
    │           │   (MDI / Tabs)       │               │
    ├───────────┤                      ├───────────────┤
    │ Component │                      │ AetherQ       │
    │ Library   │                      │ Chat Panel    │
    ├───────────┴──────────────────────┴───────────────┤
    │ Console / Log Panel                              │
    ├──────────────────────────────────────────────────┤
    │ Status Bar                                       │
    └──────────────────────────────────────────────────┘
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._design_vm = DesignViewModel(self)
        self._settings = QSettings("QuantumPlatform", "Q-EDA")

        self._setup_window()
        self._load_stylesheet()
        self._create_actions()
        self._create_menus()
        self._create_toolbars()
        self._create_central_widget()
        self._create_dock_widgets()
        self._create_status_bar()
        self._restore_state()

    @property
    def design_vm(self) -> DesignViewModel:
        return self._design_vm

    # --- Window Setup ---

    def _setup_window(self) -> None:
        cfg = get_config().ui
        self.setWindowTitle(f"{APP_DISPLAY_NAME} v{__version__}")
        self.setMinimumSize(QSize(*cfg.min_resolution))
        self.resize(max(1280, cfg.min_resolution[0]), max(720, cfg.min_resolution[1]))
        self.setDockNestingEnabled(True)

    def _load_stylesheet(self) -> None:
        theme = get_config().ui.theme
        qss_path = _STYLE_DIR / f"{theme}.qss"
        if qss_path.exists():
            with open(qss_path, encoding="utf-8") as f:
                self.setStyleSheet(f.read())

    # --- Actions ---

    def _create_actions(self) -> None:
        self.action_new = QAction("新建设计(&N)", self)
        self.action_new.setShortcut(QKeySequence.StandardKey.New)
        self.action_new.setStatusTip("创建新的量子芯片设计")
        self.action_new.triggered.connect(self._on_new_design)

        self.action_open = QAction("打开设计(&O)", self)
        self.action_open.setShortcut(QKeySequence.StandardKey.Open)
        self.action_open.triggered.connect(self._on_open_design)

        self.action_save = QAction("保存(&S)", self)
        self.action_save.setShortcut(QKeySequence.StandardKey.Save)
        self.action_save.triggered.connect(self._on_save_design)

        self.action_export_gds = QAction("导出 GDS...", self)
        self.action_export_gds.triggered.connect(self._on_export_gds)

        self.action_undo = QAction("撤销(&Z)", self)
        self.action_undo.setShortcut(QKeySequence.StandardKey.Undo)

        self.action_redo = QAction("重做(&Y)", self)
        self.action_redo.setShortcut(QKeySequence.StandardKey.Redo)

        self.action_run_sim = QAction("一键仿真(&R)", self)
        self.action_run_sim.setShortcut(QKeySequence("Ctrl+Shift+R"))
        self.action_run_sim.setStatusTip("自动执行 LOM→代理模型→HFSS 仿真流水线")

        self.action_run_drc = QAction("DRC 检查", self)
        self.action_run_drc.setStatusTip("执行设计规则检查")

        self.action_aetherq_chat = QAction("AetherQ 对话", self)
        self.action_aetherq_chat.setStatusTip("与 AetherQ 量智大脑对话")

        self.action_fit_view = QAction("适应窗口(&F)", self)
        self.action_fit_view.setShortcut(QKeySequence("Ctrl+0"))
        self.action_fit_view.setStatusTip("将画布适应窗口大小")
        self.action_fit_view.triggered.connect(self._on_fit_view)

        self.action_zoom_in = QAction("放大(&+)", self)
        self.action_zoom_in.setShortcut(QKeySequence.StandardKey.ZoomIn)
        self.action_zoom_in.triggered.connect(self._on_zoom_in)

        self.action_zoom_out = QAction("缩小(&-)", self)
        self.action_zoom_out.setShortcut(QKeySequence.StandardKey.ZoomOut)
        self.action_zoom_out.triggered.connect(self._on_zoom_out)

        self.action_about = QAction(f"关于 {APP_DISPLAY_NAME}", self)
        self.action_about.triggered.connect(self._on_about)

        self.action_exit = QAction("退出(&Q)", self)
        self.action_exit.setShortcut(QKeySequence("Ctrl+Q"))
        self.action_exit.triggered.connect(self.close)

    # --- Menus ---

    def _create_menus(self) -> None:
        menu_bar = self.menuBar()

        file_menu = menu_bar.addMenu("文件(&F)")
        file_menu.addAction(self.action_new)
        file_menu.addAction(self.action_open)
        file_menu.addAction(self.action_save)
        file_menu.addSeparator()
        file_menu.addAction(self.action_export_gds)
        file_menu.addSeparator()
        file_menu.addAction(self.action_exit)

        edit_menu = menu_bar.addMenu("编辑(&E)")
        edit_menu.addAction(self.action_undo)
        edit_menu.addAction(self.action_redo)

        design_menu = menu_bar.addMenu("设计(&D)")
        design_menu.addAction(self.action_run_drc)

        sim_menu = menu_bar.addMenu("仿真(&S)")
        sim_menu.addAction(self.action_run_sim)

        ai_menu = menu_bar.addMenu("AI 智能体(&A)")
        ai_menu.addAction(self.action_aetherq_chat)

        view_menu = menu_bar.addMenu("视图(&V)")
        view_menu.addAction(self.action_fit_view)
        view_menu.addAction(self.action_zoom_in)
        view_menu.addAction(self.action_zoom_out)
        view_menu.addSeparator()
        self._view_menu = view_menu

        help_menu = menu_bar.addMenu("帮助(&H)")
        help_menu.addAction(self.action_about)

    # --- Toolbars ---

    def _create_toolbars(self) -> None:
        main_tb = self.addToolBar("主工具栏")
        main_tb.setObjectName("main_toolbar")
        main_tb.setMovable(False)
        main_tb.setIconSize(QSize(24, 24))
        main_tb.addAction(self.action_new)
        main_tb.addAction(self.action_open)
        main_tb.addAction(self.action_save)
        main_tb.addSeparator()
        main_tb.addAction(self.action_undo)
        main_tb.addAction(self.action_redo)
        main_tb.addSeparator()
        main_tb.addAction(self.action_run_sim)
        main_tb.addAction(self.action_run_drc)
        main_tb.addSeparator()
        main_tb.addAction(self.action_fit_view)
        main_tb.addAction(self.action_zoom_in)
        main_tb.addAction(self.action_zoom_out)
        main_tb.addSeparator()
        main_tb.addAction(self.action_aetherq_chat)

    # --- Central Widget ---

    def _create_central_widget(self) -> None:
        self._central_tabs = QTabWidget()
        self._central_tabs.setTabsClosable(True)
        self._central_tabs.setMovable(True)
        self._central_tabs.setDocumentMode(True)
        self._central_tabs.tabCloseRequested.connect(self._on_tab_close)
        self._central_tabs.currentChanged.connect(self._on_tab_changed)

        welcome = QWidget()
        layout = QVBoxLayout(welcome)
        welcome_label = QLabel(
            f"<h1>{APP_DISPLAY_NAME}</h1>"
            "<h3>量子芯片设计自动化平台 v7.0</h3>"
            "<p>创建新设计或打开已有项目开始工作</p>"
            "<p style='color: #5F6368;'>支持 AAAS (Agent as a Service) 模式<br/>"
            "与 AetherQ 量智大脑协同设计</p>"
        )
        welcome_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(welcome_label)

        self._central_tabs.addTab(welcome, "欢迎")
        self.setCentralWidget(self._central_tabs)

        self._current_canvas: Optional[DesignCanvas] = None
        self._canvas_sync_map: dict = {}  # canvas -> (CodeSynchronizer, CodeEditorPanel)
        self._component_modified_unsub = None

    # --- Dock Widgets ---

    def _create_dock_widgets(self) -> None:
        # Project Explorer
        self._project_dock = QDockWidget("项目浏览器", self)
        self._project_dock.setObjectName("project_explorer")
        self._project_tree = QTreeWidget()
        self._project_tree.setHeaderLabels(["名称", "类型"])
        self._project_tree.setAlternatingRowColors(True)
        self._project_dock.setWidget(self._project_tree)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self._project_dock)

        # Component Library
        self._component_dock = QDockWidget("元件库", self)
        self._component_dock.setObjectName("component_library")
        self._component_panel = ComponentLibraryPanel()
        sidecar_url = f"http://{get_config().sidecar.host}:{get_config().sidecar.port}"
        self._component_panel.load_from_url(sidecar_url)
        self._component_dock.setWidget(self._component_panel)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self._component_dock)

        self.tabifyDockWidget(self._project_dock, self._component_dock)
        self._project_dock.raise_()

        # Sample Design Library
        self._sample_dock = QDockWidget("设计样例库", self)
        self._sample_dock.setObjectName("sample_library")
        sample_root = get_config().project.sample_library_root
        self._sample_panel = SampleLibraryPanel(sample_root)
        self._sample_panel.file_activated.connect(self._on_sample_file_activated)
        self._sample_panel.action_requested.connect(self._on_sample_action_requested)
        self._sample_dock.setWidget(self._sample_panel)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self._sample_dock)
        self.tabifyDockWidget(self._component_dock, self._sample_dock)

        # Properties Panel
        self._properties_dock = QDockWidget("属性面板", self)
        self._properties_dock.setObjectName("properties_panel")
        self._properties_widget = QTreeWidget()
        self._properties_widget.setHeaderLabels(["属性", "值"])
        self._properties_widget.setAlternatingRowColors(True)
        self._properties_dock.setWidget(self._properties_widget)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self._properties_dock)

        # AetherQ Chat Panel
        self._chat_dock = QDockWidget("AetherQ 量智大脑", self)
        self._chat_dock.setObjectName("aetherq_chat")
        self._chat_widget = self._create_chat_widget()
        self._chat_dock.setWidget(self._chat_widget)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self._chat_dock)

        self.tabifyDockWidget(self._properties_dock, self._chat_dock)
        self._properties_dock.raise_()

        # Console / Log Panel
        self._console_dock = QDockWidget("控制台", self)
        self._console_dock.setObjectName("console")
        self._console = QTextEdit()
        self._console.setReadOnly(True)
        self._console.setFont(QFont("Consolas", 9))
        self._console.setPlaceholderText("Q-EDA 运行日志...")
        self._console_dock.setWidget(self._console)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self._console_dock)

        # Register dock toggles in View menu
        for dock in [
            self._project_dock,
            self._component_dock,
            self._sample_dock,
            self._properties_dock,
            self._chat_dock,
            self._console_dock,
        ]:
            self._view_menu.addAction(dock.toggleViewAction())

    def _create_chat_widget(self) -> QWidget:
        """Create the AetherQ chat panel widget."""
        from PySide6.QtWidgets import QLineEdit, QPushButton, QHBoxLayout

        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(4, 4, 4, 4)

        self._chat_display = QTextEdit()
        self._chat_display.setReadOnly(True)
        self._chat_display.setPlaceholderText(
            "与 AetherQ 量智大脑对话...\n"
            "例如: \"设计一个 20 比特的 surface code 芯片\""
        )
        layout.addWidget(self._chat_display, stretch=4)

        input_layout = QHBoxLayout()
        self._chat_input = QLineEdit()
        self._chat_input.setPlaceholderText("输入消息...")
        self._chat_input.returnPressed.connect(self._on_send_chat)
        send_btn = QPushButton("发送")
        send_btn.setProperty("primary", True)
        send_btn.clicked.connect(self._on_send_chat)
        input_layout.addWidget(self._chat_input, stretch=1)
        input_layout.addWidget(send_btn)
        layout.addLayout(input_layout)

        return widget

    def _on_send_chat(self) -> None:
        """发送 AetherQ 聊天消息。"""
        msg = self._chat_input.text().strip()
        if not msg:
            return
        self._chat_input.clear()
        self._chat_display.append(f"<b>You:</b> {msg}")

        def on_done(response: str, success: bool) -> None:
            self._chat_display.append(f"<b>AetherQ:</b> {response}")
            self._chat_display.append("")

        from qeda.ui.workers.aetherq_chat_worker import send_chat_async
        from qeda.config import get_config

        url = f"http://{get_config().sidecar.host}:{get_config().sidecar.port}"
        send_chat_async(msg, on_done, url)

    # --- Status Bar ---

    def _create_status_bar(self) -> None:
        sb = self.statusBar()

        self._status_design = QLabel("无活动设计")
        sb.addWidget(self._status_design)

        self._status_coords = QLabel("X: 0.000  Y: 0.000 mm")
        self._status_coords.setProperty("coord_display", True)
        sb.addPermanentWidget(self._status_coords)

        self._status_zoom = QLabel("100%")
        sb.addPermanentWidget(self._status_zoom)

        self._status_aetherq = QLabel("AetherQ: 未连接")
        sb.addPermanentWidget(self._status_aetherq)

    # --- State Persistence ---

    def _restore_state(self) -> None:
        geometry = self._settings.value("geometry")
        if geometry:
            try:
                self.restoreGeometry(geometry)
            except Exception:
                pass
        state = self._settings.value("windowState")
        if state:
            try:
                self.restoreState(state)
            except Exception:
                pass
        self._ensure_visible_on_screen()

    def _ensure_visible_on_screen(self) -> None:
        frame = self.frameGeometry()
        screens = QGuiApplication.screens()
        if not screens:
            return
        for screen in screens:
            if screen.availableGeometry().intersects(frame):
                if self.isMinimized():
                    self.showNormal()
                return

        available = screens[0].availableGeometry()
        width = min(max(self.width(), 1280), available.width())
        height = min(max(self.height(), 720), available.height())
        x = available.x() + max(0, (available.width() - width) // 2)
        y = available.y() + max(0, (available.height() - height) // 2)
        self.resize(width, height)
        self.move(x, y)
        if self.isMinimized():
            self.showNormal()

    def closeEvent(self, event) -> None:
        self._settings.setValue("geometry", self.saveGeometry())
        self._settings.setValue("windowState", self.saveState())
        super().closeEvent(event)

    # --- Slots ---

    def _on_new_design(self) -> None:
        dlg = NewDesignDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        name = dlg.design_name
        topo_type = dlg.topology_type
        num_qubits = dlg.num_qubits
        grid_rows = dlg.grid_rows
        grid_cols = dlg.grid_cols

        topology: Topology
        if topo_type == TopologyType.GRID or topo_type == TopologyType.SURFACE_CODE:
            topology = Topology.create_grid(grid_rows, grid_cols, name=f"{name}_topo")
        elif topo_type == TopologyType.LINEAR:
            topology = Topology.create_linear(num_qubits, name=f"{name}_topo")
        else:
            topology = Topology(name=f"{name}_topo", topology_type=topo_type)

        design = Design(name=name, topology=topology)
        if topology.num_qubits > 0:
            comp = ComponentInstance(
                definition_id=XMON_TRANSMON.component_id,
                name="Q0",
                position_x=0.0,
                position_y=0.0,
                parameters=XMON_TRANSMON.default_values(),
            )
            design.add_component(comp)
        self._design_vm.load_design(design)

        sync = CodeSynchronizer(design)
        code_editor = CodeEditorPanel()
        code_editor.set_synchronizer(sync)

        canvas = DesignCanvas()
        canvas.load_design(design)
        canvas.selection_changed.connect(self._design_vm.set_selection)
        canvas.coordinates_changed.connect(self.update_coordinates)
        canvas.view_changed.connect(self._on_canvas_view_changed)
        canvas.component_dropped.connect(
            lambda def_id, sx, sy: self._on_component_dropped(canvas, def_id, sx, sy)
        )

        self._canvas_sync_map[canvas] = (sync, code_editor)
        self._subscribe_component_modified()

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(canvas)
        splitter.addWidget(code_editor)
        splitter.setSizes([700, 300])

        self._current_canvas = canvas
        idx = self._central_tabs.addTab(splitter, name)
        self._central_tabs.setCurrentIndex(idx)

        self._status_design.setText(design.name)
        self._project_tree.clear()
        root = QTreeWidgetItem(self._project_tree, [name, "设计"])
        QTreeWidgetItem(root, ["拓扑", f"{topology.num_qubits} 量子比特"])
        self._project_tree.expandAll()

        self.log(f"已创建设计: {name} ({topology.num_qubits} 比特)")

    def _on_open_design(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "打开设计", "", "Q-EDA 设计 (*.qeda.json);;所有文件 (*)"
        )
        if not path:
            return
        self._open_design_from_path(path)

    def _open_design_from_path(self, path: str) -> None:
        path_obj = Path(path)
        suffix = path_obj.suffix.lower()

        if suffix in {".gds", ".oas"}:
            self._open_gds_viewer(path_obj)
            return
        if suffix in {".py", ".ipynb"}:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path_obj)))
            self.log(f"已打开资源文件: {path}")
            return

        try:
            with open(path, encoding="utf-8") as f:
                content = f.read()
            design_data = json.loads(content)
            try:
                design = Design.model_validate(design_data)
            except Exception:
                from qeda.application.services.external_design_importer import (
                    import_external_design_file,
                    is_external_design_payload,
                )

                if not is_external_design_payload(design_data):
                    raise
                design, report = import_external_design_file(path)
                self.log(
                    f"已按外部格式导入: 组件 {report['component_count']} / 走线 {report['route_count']}"
                )
                if report.get("layout_spec_count"):
                    self.log(
                        f"已加载 layout 语义: {report['layout_spec_count']} 项 "
                        f"({report.get('layout_path', '')})"
                    )
                if report["skipped_routes"] > 0:
                    self.log(
                        f"外部导入警告: 跳过走线 {report['skipped_routes']} 条（端点未解析）",
                        "WARN",
                    )
        except Exception as e:
            self.log(f"打开失败: {e}", "ERROR")
            QMessageBox.critical(self, "打开失败", str(e))
            return

        self._design_vm.load_design(design)
        sync = CodeSynchronizer(design)
        code_editor = CodeEditorPanel()
        code_editor.set_synchronizer(sync)

        canvas = DesignCanvas()
        canvas.load_design(design)
        canvas.selection_changed.connect(self._design_vm.set_selection)
        canvas.coordinates_changed.connect(self.update_coordinates)
        canvas.view_changed.connect(self._on_canvas_view_changed)
        canvas.component_dropped.connect(
            lambda def_id, sx, sy: self._on_component_dropped(canvas, def_id, sx, sy)
        )
        self._canvas_sync_map[canvas] = (sync, code_editor)
        self._subscribe_component_modified()

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(canvas)
        splitter.addWidget(code_editor)
        splitter.setSizes([700, 300])

        self._current_canvas = canvas
        idx = self._central_tabs.addTab(splitter, design.name)
        self._central_tabs.setCurrentIndex(idx)

        self._status_design.setText(design.name)
        self._project_tree.clear()
        root = QTreeWidgetItem(self._project_tree, [design.name, "设计"])
        QTreeWidgetItem(root, ["拓扑", f"{design.topology.num_qubits} 量子比特"])
        self._project_tree.expandAll()
        self.log(f"已打开设计: {design.name}")

    def _show_gds_summary(self, path: Path) -> None:
        try:
            import gdstk
            import collections

            lib = gdstk.read_oas(str(path)) if path.suffix.lower() == ".oas" else gdstk.read_gds(str(path))
            top = max(lib.cells, key=lambda c: len(c.polygons) + len(c.references)) if lib.cells else None
            layers = collections.Counter()
            if top:
                for poly in top.polygons:
                    layers[(poly.layer, poly.datatype)] += 1
            bb = top.bounding_box() if top else None
            summary = [
                f"文件: {path}",
                f"Cells: {len(lib.cells)}",
                f"Top Cell: {top.name if top else 'N/A'}",
                f"Polygons: {len(top.polygons) if top else 0}",
                f"References: {len(top.references) if top else 0}",
            ]
            if bb is not None:
                summary.append(
                    f"BBox(um): ({bb[0][0]:.2f}, {bb[0][1]:.2f}) - ({bb[1][0]:.2f}, {bb[1][1]:.2f})"
                )
            if layers:
                layer_text = ", ".join(
                    f"L{layer}/{datatype}:{count}" for (layer, datatype), count in layers.most_common(8)
                )
                summary.append(f"主要层: {layer_text}")
            text = "\n".join(summary)
            self.log(f"GDS 摘要: {path.name}")
            QMessageBox.information(self, "GDS 摘要", text)
        except Exception as e:
            self.log(f"GDS 分析失败: {e}", "ERROR")
            QMessageBox.critical(self, "GDS 分析失败", str(e))

    def _on_sample_file_activated(self, path: str) -> None:
        self._open_design_from_path(path)

    def _open_gds_viewer(self, path: Path) -> None:
        try:
            viewer = GDSViewerPanel(path, self)
            idx = self._central_tabs.addTab(viewer, f"{path.stem} [GDS]")
            self._central_tabs.setCurrentIndex(idx)
            self.log(f"已打开只读版图浏览: {path}")
        except Exception as e:
            self.log(f"GDS 浏览失败: {e}", "ERROR")
            QMessageBox.critical(self, "GDS 浏览失败", str(e))

    def _open_containing_folder(self, path: Path) -> None:
        folder = path.parent if path.is_file() else path
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
        self.log(f"已打开目录: {folder}")

    def _on_sample_action_requested(self, path: str, action: str) -> None:
        path_obj = Path(path)
        if action == "open":
            self._open_design_from_path(path)
        elif action == "summary":
            self._show_gds_summary(path_obj)
        elif action == "browse":
            self._open_gds_viewer(path_obj)
        elif action == "compare":
            self._compare_gds_with_current_design(path_obj)
        elif action == "open_dir":
            self._open_containing_folder(path_obj)

    def _compare_gds_with_current_design(self, reference_path: Path) -> None:
        design = self._current_canvas.design if self._current_canvas else self._design_vm.design
        if not design:
            QMessageBox.warning(self, "版图对比", "请先打开或创建设计后再进行对比")
            return
        try:
            from qeda.core.geometry.export_gds import design_to_gds

            temp_dir = Path(tempfile.gettempdir()) / "qeda_compare"
            temp_dir.mkdir(parents=True, exist_ok=True)
            compare_path = temp_dir / f"{design.name}_compare.gds"
            profile = "ft105" if "quantumchipdesin" in str(reference_path).lower() else "default"
            design_to_gds(design, compare_path, layer_profile=profile, hierarchical=True)
            panel = GDSComparePanel(reference_path, compare_path, self)
            idx = self._central_tabs.addTab(panel, f"{reference_path.stem} vs {design.name}")
            self._central_tabs.setCurrentIndex(idx)
            self.log(f"已打开版图并排对比: {reference_path.name} vs {design.name}")
        except Exception as e:
            self.log(f"版图对比失败: {e}", "ERROR")
            QMessageBox.critical(self, "版图对比失败", str(e))

    def _on_save_design(self) -> None:
        design = self._current_canvas.design if self._current_canvas else self._design_vm.design
        if not design:
            self.log("无活动设计可保存", "WARN")
            QMessageBox.warning(self, "保存", "无活动设计可保存")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "保存设计", f"{design.name}.qeda.json",
            "Q-EDA 设计 (*.qeda.json);;所有文件 (*)"
        )
        if not path:
            return
        try:
            from pathlib import Path
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(design.model_dump_json(indent=2))
            self.log(f"已保存: {path}")
        except Exception as e:
            self.log(f"保存失败: {e}", "ERROR")
            QMessageBox.critical(self, "保存失败", str(e))

    def _on_export_gds(self) -> None:
        if not self._current_canvas or not self._current_canvas.design:
            QMessageBox.warning(self, "导出 GDS", "请先打开或创建设计")
            return
        path, flt = QFileDialog.getSaveFileName(
            self, "导出 GDS", "", "GDSII (*.gds);;OASIS (*.oas)"
        )
        if not path:
            return
        design = self._current_canvas.design
        try:
            from qeda.core.geometry.export_gds import design_to_gds, design_to_oasis
            if flt and "oas" in flt.lower():
                design_to_oasis(design, path)
            else:
                ext = Path(path).suffix.lower()
                if ext == ".oas":
                    design_to_oasis(design, path)
                else:
                    design_to_gds(design, path)
            self.log(f"已导出: {path}")
        except ImportError as e:
            self.log(f"导出失败: 缺少 gdstk，请运行 pip install gdstk", "ERROR")
            QMessageBox.critical(self, "导出失败", "缺少 gdstk 模块，请运行: pip install gdstk")
        except Exception as e:
            self.log(f"导出失败: {e}", "ERROR")
            QMessageBox.critical(self, "导出失败", str(e))

    def _on_tab_changed(self, index: int) -> None:
        widget = self._central_tabs.widget(index) if index >= 0 else None
        if isinstance(widget, QSplitter) and widget.count() >= 1:
            canvas = widget.widget(0)
            self._current_canvas = canvas if isinstance(canvas, DesignCanvas) else None
            if self._current_canvas and self._current_canvas.design:
                self._design_vm.load_design(self._current_canvas.design)
        else:
            self._current_canvas = None

    def _on_tab_close(self, index: int) -> None:
        if index > 0:
            widget = self._central_tabs.widget(index)
            canvas = widget.widget(0) if isinstance(widget, QSplitter) else widget
            if isinstance(canvas, DesignCanvas):
                self._canvas_sync_map.pop(canvas, None)
                if canvas == self._current_canvas:
                    self._current_canvas = None
            self._central_tabs.removeTab(index)

    def _subscribe_component_modified(self) -> None:
        """订阅 ComponentModifiedEvent，将画布变更同步到代码编辑器。"""
        if self._component_modified_unsub:
            return
        bus = get_event_bus()

        def handler(ev: ComponentModifiedEvent) -> None:
            # 按 component_id 查找所属 design，避免多 Tab 时误更新错误的 sync
            for canvas, (sync, _) in list(self._canvas_sync_map.items()):
                if not canvas.design:
                    continue
                comp = canvas.design.get_component(ev.component_id)
                if comp is None:
                    continue
                params = dict(ev.changes)
                if "position_x" in params:
                    params["pos_x"] = params.pop("position_x")
                if "position_y" in params:
                    params["pos_y"] = params.pop("position_y")
                sync.apply_canvas_action({
                    "action": "update_position",
                    "target": comp.name,
                    "params": {"pos_x": comp.position_x, "pos_y": comp.position_y},
                })
                return

        self._component_modified_unsub = bus.subscribe(ComponentModifiedEvent, handler)

    def _on_fit_view(self) -> None:
        if self._current_canvas:
            self._current_canvas.fit_in_view()

    def _on_zoom_in(self) -> None:
        if self._current_canvas:
            self._current_canvas.zoom_in()

    def _on_zoom_out(self) -> None:
        if self._current_canvas:
            self._current_canvas.zoom_out()

    def _on_canvas_view_changed(self, zoom: float, pan_x: float, pan_y: float) -> None:
        self.update_zoom(zoom)

    def _on_component_dropped(
        self, canvas: DesignCanvas, definition_id: str, scene_x: float, scene_y: float
    ) -> None:
        """处理从元件库拖拽到画布的放置。"""
        definition = self._component_panel.get_definition(definition_id)
        if not definition:
            self.log(f"未找到元件定义: {definition_id}", "WARN")
            return
        design = canvas.design
        if not design:
            return

        next_idx = len(design.components)
        name = f"Q{next_idx}" if definition.category.value == "qubit" else f"C{next_idx}"

        comp = ComponentInstance(
            definition_id=definition_id,
            name=name,
            position_x=scene_to_design_x(scene_x),
            position_y=scene_to_design_y(scene_y),
            parameters=definition.default_values(),
        )
        design.add_component(comp)
        canvas.add_component_item(comp)
        self.log(f"已添加元件: {name} ({definition.name})")

    def _on_about(self) -> None:
        QMessageBox.about(
            self,
            f"关于 {APP_DISPLAY_NAME}",
            f"<h2>{APP_DISPLAY_NAME} v{__version__}</h2>"
            "<p>量子芯片设计自动化平台</p>"
            "<p>五层架构 · AAAS 模式 · AetherQ 量智大脑协同</p>"
            "<p>Copyright 2026 QuantumPlatform</p>",
        )

    # --- Public API for other components ---

    def log(self, message: str, level: str = "INFO") -> None:
        self._console.append(f"[{level}] {message}")

    def update_coordinates(self, x: float, y: float) -> None:
        self._status_coords.setText(f"X: {x:.3f}  Y: {y:.3f} mm")

    def update_zoom(self, zoom: float) -> None:
        self._status_zoom.setText(f"{zoom * 100:.0f}%")

    def set_aetherq_status(self, connected: bool, session_id: str = "") -> None:
        if connected:
            self._status_aetherq.setText(f"AetherQ: 已连接 ({session_id[:8]})")
            self._status_aetherq.setStyleSheet("color: #0D9A51;")
        else:
            self._status_aetherq.setText("AetherQ: 未连接")
            self._status_aetherq.setStyleSheet("color: #D32F2F;")
