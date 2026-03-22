import sys
import os
import logging

# Retrieve the directory where the current script is located
current_path = os.path.dirname(os.path.abspath(__file__))
GUI_PATH = os.path.dirname(current_path)
PROJ_PATH = os.path.dirname(GUI_PATH)

# Add path
sys.path.append(GUI_PATH)
sys.path.append(PROJ_PATH)

from GUI.icons.path_manager import get_icon_path
# Import module
from PyQt5.QtGui import QFont, QIcon
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QVBoxLayout,
    QWidget, QSplitter, QMessageBox
)
from PyQt5.QtCore import Qt
from api.design import Design
from GUI.gui_modules import DesignManager, MenuBarManager, ComponentLibrary, ToolBarManager
from GUI.gui_modules.Display.display_area import DisplayArea
from GUI.gui_modules.Command.Python_Interpreter import PythonInterpreter
from GUI.gui_modules.Global.styles import set_stylesheet
from GUI.gui_modules.Global.global_state import global_state
from GUI.gui_modules.Global.i18n import tr  # 国际化

# 代码同步模块
from GUI.gui_modules.CodeSync.operation_recorder import OperationRecorder
from GUI.gui_modules.CodeSync.code_generator import CodeGenerator
from GUI.gui_modules.CodeSync.design_code_editor import DesignCodeEditor
from GUI.gui_modules.CodeSync.design_synchronizer import DesignSynchronizer

# AI 助手模块
from GUI.gui_modules.AIAssistant.ai_panel import AIAssistantPanel

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


class MyMainWindow(QMainWindow):
    """Main window class, responsible for the application's main interface and logic."""

    def __init__(self):
        super(MyMainWindow, self).__init__()
        self.node_dialog = None
        self.design_manager_visible = True  # Design manager is visible by default
        self.component_lib_visible = True  # Component library is visible by default
        self.python_interpreter_visible = True  # Python interpreter is visible by default
        self.code_editor_visible = True  # Code editor is visible by default
        self.ai_panel_visible = True  # AI panel is visible by default

        # Initialize global design
        initial_design = Design()
        global_state.create_design("Initial Design", path=None)
        global_state.update_design("Initial Design", initial_design)
        self.current_name = global_state.get_current_design_name()
        self.design_instance = global_state.get_design(self.current_name)
        # Initialize UI components
        self._init_components()
        self._init_code_sync()
        self._init_ai_assistant()
        self._setup_ui()
        self._connect_signals()

    def _init_components(self):
        """Initialize all UI components"""
        # Core components
        self.design_manager = DesignManager(parent=self)
        self.component_library = ComponentLibrary(self)
        self.display_area = DisplayArea(parent=self)

        # Manager class components
        self.toolbar_manager = ToolBarManager(self)
        self.menu_manager = MenuBarManager(parent=self)

        # Python Interperter    
        self.python_interperter = PythonInterpreter(self)
        self.python_interperter.addLocalsVar({"viewer":  self.display_area.gds_editor})

        # 代码编辑器面板
        self.design_code_editor = DesignCodeEditor(self)

        # AI 助手面板
        self.ai_panel = AIAssistantPanel(self)

        # Set window icon
        icon_path = get_icon_path("logo", "logo.png")
        self.setWindowIcon(QIcon(str(icon_path)))

    def _setup_ui(self):
        """Construct the user interface"""
        self.setWindowTitle(tr("app.title"))
        self._setup_window_geometry()
        self._setup_main_layout()
        self._setup_splitter()
        self.setMenuBar(self.menu_manager.menu_bar)
        self.addToolBar(self.toolbar_manager)
        set_stylesheet(self)

    def _setup_window_geometry(self):
        """Set the initial size and position of the window"""
        screen = QApplication.primaryScreen()
        screen_geometry = screen.availableGeometry()
        self.resize(int(screen_geometry.width() * 0.8), int(screen_geometry.height() * 0.8))
        self.move(
            int((screen_geometry.width() - self.width()) / 2),
            int((screen_geometry.height() - self.height()) / 2)
        )

    def _setup_main_layout(self):
        """Construct the main layout container"""
        central_widget = QWidget()
        self.main_layout = QVBoxLayout(central_widget)
        self.main_layout.setContentsMargins(2, 2, 2, 2)  # Reduce margin space
        self.setCentralWidget(central_widget)

    def _init_code_sync(self):
        """初始化代码同步系统"""
        # 操作录制器
        self.operation_recorder = OperationRecorder()
        # 代码生成器
        self.code_generator = CodeGenerator(self.operation_recorder)
        # 连接代码编辑器到代码生成器
        self.design_code_editor.set_code_generator(self.code_generator)
        # 双向同步器
        self.synchronizer = DesignSynchronizer(
            recorder=self.operation_recorder,
            generator=self.code_generator,
            editor=self.design_code_editor,
        )
        self.synchronizer.set_design(self.design_instance)
        self.synchronizer.set_components(
            self.operation_recorder, self.code_generator, self.design_code_editor
        )
        # 录制初始化操作
        self.operation_recorder.record_init()

        # 连接 2D 交互式编辑器 → 代码同步
        self.display_area.interactive_editor.design_changed.connect(
            self._on_interactive_editor_changed
        )

        # 当代码同步器重建设计时，更新主窗口
        self.synchronizer.design_rebuilt.connect(self._on_design_rebuilt_from_code)
        self.synchronizer.error.connect(
            lambda msg: QMessageBox.warning(self, tr("dialog.error"), msg)
        )

        # Bidirectional sync: highlight component code in editor
        if hasattr(self.synchronizer, 'component_highlight'):
            self.synchronizer.component_highlight.connect(
                self._on_component_highlight
            )
        if hasattr(self.synchronizer, 'conflict_detected'):
            self.synchronizer.conflict_detected.connect(
                lambda msg: self.statusBar().showMessage(f"Sync conflict: {msg}", 5000)
            )

    def _init_ai_assistant(self):
        """初始化 AI 助手"""
        self.ai_panel.set_design(self.design_instance)
        # AI 生成的代码发送到同步器执行
        self.ai_panel.code_to_apply.connect(self._apply_ai_code)

    def _apply_ai_code(self, code: str):
        """应用 AI 生成的代码"""
        self.synchronizer.apply_ai_code(code)

    def _on_component_highlight(self, comp_name: str, start_line: int, end_line: int):
        """Highlight a component's code region in the code editor."""
        if hasattr(self.design_code_editor, 'highlight_component'):
            self.design_code_editor.highlight_component(comp_name, start_line, end_line)

    def _on_design_rebuilt_from_code(self, design):
        """代码执行后重建设计，更新版图"""
        if design:
            design_name = global_state.get_current_design_name()
            global_state.update_design(design_name, design)
            self.design_instance = design
            self.synchronizer.set_design(design)
            self.ai_panel.set_design(design)
            self.statusBar().showMessage(tr("status.code_synced"), 5000)

    def _on_interactive_editor_changed(self, action: str, details: dict):
        """
        2D 交互式编辑器中发生拖拽/布线/添加/删除操作时，
        自动将操作同步到代码编辑器。
        """
        from GUI.gui_modules.CodeSync.operation_recorder import OperationRecorder as OR

        if action == 'add_component':
            comp_type = details.get('type', 'qubit')
            comp_name = details.get('name', '')
            px = details.get('pos_x', 0)
            py = details.get('pos_y', 0)
            # Map interactive editor component types to Design API calls
            type_map = {
                'qubit':     ('Transmon', 'add_qubit'),
                'coupler':   ('CouplingLineStraight', 'add_coupling'),
                'launchpad': ('LaunchpadWirebond', 'add_launchpad'),
                'resonator': ('ReadoutResonator', 'add_resonator'),
            }
            api_type, api_method = type_map.get(comp_type, ('Unknown', 'add_component'))
            code = (
                f'# Add {comp_type}: {comp_name}\n'
                f'design.gds.{comp_type}s.add("{comp_name}", '
                f'type="{api_type}", pos_x={px}, pos_y={py})'
            )
            self.operation_recorder.record(
                OR.OP_CUSTOM, code,
                f"Add {comp_type} '{comp_name}' at ({px}, {py})",
                component_name=comp_name,
            )

        elif action == 'move_component':
            comp_name = details.get('name', '')
            px = details.get('pos_x', 0)
            py = details.get('pos_y', 0)
            self.operation_recorder.record_move_component(
                comp_name, px, py, component_category="qubits"
            )
            # Bidirectional sync: update code via AST rewriter
            try:
                self.synchronizer.on_component_position_changed(comp_name, px, py)
            except Exception:
                pass

        elif action == 'remove_component':
            comp_name = details.get('name', '')
            code = f'# Delete component: {comp_name}\ndesign.gds.delete_component("{comp_name}")'
            self.operation_recorder.record(
                OR.OP_DELETE_COMPONENT, code,
                f"Delete '{comp_name}'",
                component_name=comp_name,
            )
            self.operation_recorder.remove_component_ops(comp_name)

        elif action == 'add_route':
            route_name = details.get('name', '')
            start_comp = details.get('start_comp', '')
            start_port = details.get('start_port', '')
            end_comp = details.get('end_comp', '')
            end_port = details.get('end_port', '')
            code = (
                f'# Route: {route_name}\n'
                f'design.gds.add_route("{route_name}", '
                f'start=("{start_comp}", "{start_port}"), '
                f'end=("{end_comp}", "{end_port}"))'
            )
            self.operation_recorder.record(
                OR.OP_ROUTING, code,
                f"Route {start_comp}.{start_port} -> {end_comp}.{end_port}",
            )

        elif action == 'remove_route':
            route_name = details.get('name', '')
            code = f'# Remove route: {route_name}\ndesign.gds.remove_route("{route_name}")'
            self.operation_recorder.record(
                OR.OP_CUSTOM, code,
                f"Remove route '{route_name}'",
            )

        self.statusBar().showMessage(f"Editor: {action} -> code synced", 3000)

    def _setup_splitter(self):
        """Construct the dynamic splitter layout with proportional sizing."""
        # Get available screen dimensions for proportional sizing
        screen = QApplication.primaryScreen()
        sg = screen.availableGeometry()
        sw, sh = sg.width(), sg.height()

        # Main horizontal splitter
        main_splitter = QSplitter(Qt.Horizontal)
        main_splitter.setChildrenCollapsible(False)

        # Left vertical splitter (design manager + component library)
        left_splitter = QSplitter(Qt.Vertical)
        left_splitter.addWidget(self.design_manager)
        left_splitter.addWidget(self.component_library)
        left_splitter.setChildrenCollapsible(False)
        left_min_w = max(250, int(sw * 0.15))
        left_max_w = max(400, int(sw * 0.25))
        left_splitter.setMinimumWidth(left_min_w)
        left_splitter.setMaximumWidth(left_max_w)
        left_splitter.setSizes([int(sh*0.25), int(sh*0.45)])

        # Center vertical splitter (display + code editor + interpreter)
        center_splitter = QSplitter(Qt.Vertical)
        center_splitter.setChildrenCollapsible(False)
        center_splitter.addWidget(self.display_area)
        center_splitter.addWidget(self.design_code_editor)
        center_splitter.addWidget(self.python_interperter)
        # Display area gets majority of vertical space
        center_splitter.setSizes([int(sh*0.50), int(sh*0.18), int(sh*0.10)])
        center_splitter.setStretchFactor(0, 5)  # display area stretches most
        center_splitter.setStretchFactor(1, 2)
        center_splitter.setStretchFactor(2, 1)

        # Right: AI assistant panel
        ai_min_w = max(250, int(sw * 0.15))
        ai_max_w = max(400, int(sw * 0.25))
        self.ai_panel.setMinimumWidth(ai_min_w)
        self.ai_panel.setMaximumWidth(ai_max_w)

        # Add to main splitter
        main_splitter.addWidget(left_splitter)
        main_splitter.addWidget(center_splitter)
        main_splitter.addWidget(self.ai_panel)

        # Proportional initial sizes (left ~20%, center ~55%, right ~25%)
        left_w = int(sw * 0.16)
        right_w = int(sw * 0.20)
        center_w = int(sw * 0.80) - left_w - right_w
        main_splitter.setSizes([left_w, center_w, right_w])
        main_splitter.setStretchFactor(0, 0)  # left: fixed-ish
        main_splitter.setStretchFactor(1, 1)  # center: expands
        main_splitter.setStretchFactor(2, 0)  # right: fixed-ish
        main_splitter.setHandleWidth(4)

        # Minimum sizes for child components (proportional)
        self.design_manager.setMinimumSize(200, int(sh*0.10))
        self.component_library.setMinimumSize(200, int(sh*0.12))
        self.display_area.setMinimumSize(300, int(sh*0.25))

        self.main_layout.addWidget(main_splitter)

    def _connect_signals(self):
        """Connect all signals and slots"""
        # Global state signals
        global_state.current_design_changed.connect(self._handle_design_change)
        global_state.design_updated.connect(self._update_main_design)

        # Menu bar view toggle signals
        self.menu_manager.toggle_design_manager.connect(self.toggle_design_manager)
        self.menu_manager.toggle_component_lib.connect(self.toggle_component_library)
        self.menu_manager.toggle_python_interpreter.connect(self.toggle_python_interpreter)
        
        # 新增: 代码编辑器和 AI 面板的视图切换
        if hasattr(self.menu_manager, 'toggle_code_editor'):
            self.menu_manager.toggle_code_editor.connect(self.toggle_code_editor)
        if hasattr(self.menu_manager, 'toggle_ai_panel'):
            self.menu_manager.toggle_ai_panel.connect(self.toggle_ai_panel)

    # region View Control Functions
    def toggle_design_manager(self, visible: bool):
        """Toggle the visibility of the design manager"""
        self.design_manager_visible = visible
        self.design_manager.setVisible(visible)
        self._adjust_layout()

    def toggle_component_library(self, visible: bool):
        """Toggle the visibility of the component library"""
        self.component_lib_visible = visible
        self.component_library.setVisible(visible)
        self._adjust_layout()

    def toggle_python_interpreter(self, visible: bool):
        """Toggle the visibility of the python interpreter"""
        self.python_interpreter_visible = visible
        self.python_interperter.setVisible(visible)
        self._adjust_layout()

    def toggle_code_editor(self, visible: bool):
        """Toggle the visibility of the design code editor"""
        self.code_editor_visible = visible
        self.design_code_editor.setVisible(visible)
        self._adjust_layout()

    def toggle_ai_panel(self, visible: bool):
        """Toggle the visibility of the AI assistant panel"""
        self.ai_panel_visible = visible
        self.ai_panel.setVisible(visible)
        self._adjust_layout()

    def _adjust_layout(self):
        """Force refresh the layout"""
        # Update splitter states
        for splitter in self.findChildren(QSplitter):
            splitter.refresh()

        # Trigger layout recalculation
        self.main_layout.update()
        self.updateGeometry()

    # endregion

    # region Design Management Functions
    def _handle_design_change(self, design_name: str):
        """Handle design change event"""
        if design_name:
            self._update_main_design()

    def _update_main_design(self):
        """Update the main design view"""
        self.current_name = global_state.get_current_design_name()
        self.design_instance = global_state.get_design(self.current_name)

        if self.design_instance:
            try:
                self._update_component_library(self.design_instance)
                self._update_display_area(self.design_instance)
                # 同步更新代码同步器和 AI 面板的设计引用
                self.synchronizer.set_design(self.design_instance)
                self.ai_panel.set_design(self.design_instance)
                # 更新尺寸标注
                self.display_area.update_dimensions(self.design_instance)
            except Exception as e:
                logging.error(f"Design update failed: {str(e)}")
        else:
            logging.warning(f"Current design '{self.current_name}' does not exist")

    def _update_component_library(self, design: Design):
        """Update the component library (example method)"""
        # Actual implementation should call the component library's update method
        # self.component_library.load_components(design)
        pass

    def _update_display_area(self, design: Design):
        """Update the content of the display area"""
        try:
            # Ensure the picture directory exists
            os.makedirs('./picture', exist_ok=True)

            # Update status flags
            topo_updated = False
            gds_updated = False

            # Generate and display the topology image
            topology_path = './picture/topology.png'
            try:
                design.topology.save_image(path=topology_path)
                self.display_area.show_topo_image(topology_path)  # Update the display area to show the topology image
                topo_updated = True  # Mark topology image update as successful
            except Exception as topo_error:
                logging.error(f"Failed to update topology image: {str(topo_error)}")

            # Generate and display the GDS image
            gds_path = './picture/gds.svg'
            try:
                design.gds.save_svg(path=gds_path)  # Attempt to save the GDS file as an SVG
                self.display_area.show_gds_image(gds_path)  # Attempt to update the GDS tab to display the image
                gds_updated = True  # Mark GDS update as successful
            except Exception as gds_error:
                logging.error(f"Failed to update GDS image: {str(gds_error)}")
                print(f"Error occurred, error message has been logged: {str(gds_error)}")

            # Display messages based on update status
            if topo_updated and gds_updated:
                self.statusBar().showMessage(tr("status.both_updated"), 5000)
            elif topo_updated:
                self.statusBar().showMessage(tr("status.topo_updated"), 5000)
            elif gds_updated:
                self.statusBar().showMessage(tr("status.gds_updated"), 5000)
            else:
                self.statusBar().showMessage(tr("dialog.error"), 5000)

        except Exception as e:
            logging.error(f"Image display failed: {str(e)}")
            self.statusBar().showMessage(f"Error: {str(e)}", 5000)


# Add a global exception handling function
def handle_exception(exc_type, exc_value, exc_traceback):
    """
    Global exception handling function to capture all unhandled exceptions.
    """
    # Log the exception information
    logging.error("Uncaught exception", exc_info=(exc_type, exc_value, exc_traceback))

    # Check if the QApplication instance exists
    app = QApplication.instance()
    if app is not None:
        # Show an error dialog
        error_box = QMessageBox()
        error_box.setIcon(QMessageBox.Critical)
        error_box.setText("An unexpected error has occurred")
        error_box.setInformativeText(f"{exc_type.__name__}: {exc_value}")
        error_box.setWindowTitle("Error")
        error_box.exec_()
    else:
        # If QApplication is not initialized, output to standard error
        sys.stderr.write(f"Critical error: {exc_type.__name__}: {exc_value}\n")

    # Exit the program
    sys.exit(1)


# Set the global exception hook
sys.excepthook = handle_exception
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))

    window = MyMainWindow()
    window.show()

    sys.exit(app.exec_())