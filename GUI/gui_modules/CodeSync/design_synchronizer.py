"""
双向同步器 (DesignSynchronizer)
================================

在 GUI 版图操作和 Python 代码之间建立双向同步:

    版图 → 代码:
        用户在 GUI 上修改组件 (拖拽、参数修改、添加/删除) 
        → OperationRecorder 录制操作
        → CodeGenerator 更新代码
        → DesignCodeEditor 显示最新代码

    代码 → 版图:
        用户在 DesignCodeEditor 中编辑代码并执行
        → 重建 Design 对象
        → 更新 GlobalState
        → 刷新 GDS/Topology 版图显示

Enhanced (v2):
    - SyncDirection enum prevents feedback loops
    - DebouncedSync (500 ms) coalesces rapid changes
    - ConflictDetector tracks per-component timestamps to warn
      when both code and canvas have modified the same component
    - AST-based rewriting (PythonASTAnalyzer + CodeRewriter)
"""

import io
import sys
import copy
import time
import logging
import contextlib
import traceback
import threading
from enum import Enum, auto

from PyQt5.QtCore import QObject, pyqtSignal, QThread, QTimer

logger = logging.getLogger(__name__)


# ── Sync direction guard ─────────────────────────────────────

class SyncDirection(Enum):
    IDLE = auto()
    CODE_TO_GRAPHICS = auto()
    GRAPHICS_TO_CODE = auto()


class _SyncLock:
    """Re-entrant direction lock to prevent feedback loops."""

    def __init__(self):
        self._lock = threading.RLock()
        self._direction = SyncDirection.IDLE

    @property
    def direction(self) -> SyncDirection:
        return self._direction

    def try_acquire(self, direction: SyncDirection) -> bool:
        if not self._lock.acquire(blocking=False):
            return False
        if self._direction not in (SyncDirection.IDLE, direction):
            self._lock.release()
            return False
        self._direction = direction
        return True

    def release(self):
        self._direction = SyncDirection.IDLE
        try:
            self._lock.release()
        except RuntimeError:
            pass


# ── Debounced sync timer ─────────────────────────────────────

class DebouncedSync(QObject):
    """Coalesce rapid-fire signals into a single call after *delay_ms*."""
    triggered = pyqtSignal()

    def __init__(self, delay_ms: int = 500, parent=None):
        super().__init__(parent)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(delay_ms)
        self._timer.timeout.connect(self.triggered.emit)

    def request(self):
        """(Re-)start the debounce timer."""
        self._timer.start()

    def cancel(self):
        self._timer.stop()


# ── Conflict detector ────────────────────────────────────────

class ConflictDetector:
    """
    Track per-component timestamps for code edits vs canvas edits.
    If both have been modified within *window_s* seconds, flag a conflict.
    """

    def __init__(self, window_s: float = 2.0):
        self._window = window_s
        self._code_ts: dict = {}    # component_name → timestamp
        self._canvas_ts: dict = {}

    def mark_code_edit(self, component_name: str):
        self._code_ts[component_name] = time.monotonic()

    def mark_canvas_edit(self, component_name: str):
        self._canvas_ts[component_name] = time.monotonic()

    def has_conflict(self, component_name: str) -> bool:
        ct = self._code_ts.get(component_name, 0)
        gt = self._canvas_ts.get(component_name, 0)
        if ct == 0 or gt == 0:
            return False
        return abs(ct - gt) < self._window

    def clear(self, component_name: str = ""):
        if component_name:
            self._code_ts.pop(component_name, None)
            self._canvas_ts.pop(component_name, None)
        else:
            self._code_ts.clear()
            self._canvas_ts.clear()


class CodeExecutionWorker(QThread):
    """代码执行后台线程"""
    
    execution_success = pyqtSignal(object)  # design 对象
    execution_error = pyqtSignal(str)        # 错误信息
    execution_output = pyqtSignal(str)       # 标准输出

    def __init__(self, code: str, existing_design=None):
        super().__init__()
        self.code = code
        self.existing_design = existing_design

    def run(self):
        try:
            # 准备执行环境
            exec_globals = {"__builtins__": __builtins__}
            exec_locals = {}

            # 如果有现有设计，传入
            if self.existing_design:
                exec_locals["design"] = self.existing_design

            output = io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                exec(self.code, exec_globals, exec_locals)

            out_text = output.getvalue()
            if out_text:
                self.execution_output.emit(out_text)

            # 获取执行后的 design 对象
            design = exec_locals.get("design") or exec_globals.get("design")
            if design:
                self.execution_success.emit(design)
            else:
                self.execution_success.emit(None)

        except Exception as e:
            tb = traceback.format_exc()
            self.execution_error.emit(f"{type(e).__name__}: {e}\n\n{tb}")


class DesignSynchronizer(QObject):
    """
    双向同步控制器。
    
    连接:
        - OperationRecorder (操作录制)
        - CodeGenerator (代码生成)
        - DesignCodeEditor (代码编辑面板)
        - GlobalState / MainWindow (版图显示)
    
    信号:
        design_rebuilt: 从代码重建设计后发出 (携带 Design 对象)
        sync_status: 同步状态变化
        error: 同步错误
        conflict_detected: 同一组件被双向同时修改时发出
        component_highlight: 请求高亮指定组件对应的代码行
    """
    design_rebuilt = pyqtSignal(object)  # Design 对象
    sync_status = pyqtSignal(str)
    error = pyqtSignal(str)
    conflict_detected = pyqtSignal(str)         # component_name
    component_highlight = pyqtSignal(str, int, int)  # component_name, start_line, end_line

    def __init__(self, recorder=None, generator=None, editor=None):
        super().__init__()
        self._recorder = recorder
        self._generator = generator
        self._editor = editor
        self._design = None
        self._exec_worker = None
        self._syncing = False

        # v2 enhancements
        self._sync_lock = _SyncLock()
        self._debounce = DebouncedSync(delay_ms=500, parent=self)
        self._debounce.triggered.connect(self._do_debounced_sync)
        self._conflict_detector = ConflictDetector()
        self._pending_code_sync: str = ""

        # AST rewriter (lazy import to avoid circular deps)
        self._rewriter = None

    def _get_rewriter(self):
        if self._rewriter is None:
            try:
                from GUI.gui_modules.CodeSync.code_rewriter import CodeRewriter
                self._rewriter = CodeRewriter()
            except ImportError:
                logger.warning("CodeRewriter not available")
        return self._rewriter

    def set_components(self, recorder, generator, editor):
        """设置各组件"""
        self._recorder = recorder
        self._generator = generator
        self._editor = editor
        
        # 连接信号
        if editor:
            editor.code_modified_by_user.connect(self.sync_code_to_design)
            editor.code_executed.connect(self._on_code_executed)

    def set_design(self, design):
        """设置当前设计对象"""
        self._design = design

    # =================================================================
    # 版图 → 代码 (GUI 操作 → Python 代码)
    # =================================================================

    def on_gui_operation(self, op_type: str, **kwargs):
        """
        当 GUI 上发生设计操作时调用。
        
        这是版图→代码方向的入口点。
        GUI 各组件在执行操作时调用此方法，自动录制为代码。
        """
        if not self._recorder or not self._recorder.is_recording:
            return

        from GUI.gui_modules.CodeSync.operation_recorder import OperationRecorder as OR

        if op_type == OR.OP_INIT_DESIGN:
            self._recorder.record_init()
        elif op_type == OR.OP_GENERATE_TOPOLOGY:
            self._recorder.record_topology(
                kwargs.get("topo_type", "grid"),
                kwargs.get("params", {}),
            )
        elif op_type == OR.OP_ADD_CHIP:
            self._recorder.record_add_chip(
                kwargs.get("chip_name", "chip0"),
                kwargs.get("chip_type", "RecChip"),
                kwargs.get("geometric_ops"),
            )
        elif op_type == OR.OP_GENERATE_QUBITS:
            self._recorder.record_generate_qubits(
                kwargs.get("qubits_type", "Transmon"),
                kwargs.get("chip_name", "chip0"),
                kwargs.get("dist", 2000),
            )
        elif op_type == OR.OP_GENERATE_COUPLINGS:
            self._recorder.record_generate_couplings(
                kwargs.get("cpls_type", "CouplingLineStraight"),
                kwargs.get("chip_name", "chip0"),
            )
        elif op_type == OR.OP_ADD_COUPLING:
            self._recorder.record_add_coupling(
                kwargs.get("q0_name"),
                kwargs.get("q1_name"),
                kwargs.get("cp_type", "CouplingLineStraight"),
            )
        elif op_type == OR.OP_ROUTING:
            self._recorder.record_routing(
                kwargs.get("routing_type", ""),
                kwargs.get("params", {}),
            )
        elif op_type == OR.OP_MODIFY_PARAM:
            self._recorder.record_modify_param(
                kwargs.get("component_name"),
                kwargs.get("param_name"),
                kwargs.get("old_value"),
                kwargs.get("new_value"),
                kwargs.get("component_category", "qubits"),
            )
        elif op_type == OR.OP_MOVE_COMPONENT:
            self._recorder.record_move_component(
                kwargs.get("component_name"),
                kwargs.get("new_x"),
                kwargs.get("new_y"),
                kwargs.get("component_category", "qubits"),
            )
        elif op_type == OR.OP_SAVE_GDS:
            self._recorder.record_save_gds(kwargs.get("path", ""))
        elif op_type == OR.OP_CUSTOM:
            self._recorder.record_custom(
                kwargs.get("code", ""),
                kwargs.get("description", ""),
            )
        else:
            logger.warning(f"未知操作类型: {op_type}")

    def on_component_modified(self, component_name: str, new_params: dict,
                               component_category: str = "qubits"):
        """
        当组件参数在版图上被修改时调用。
        
        这实现了"版图修改 → 代码同步更新"的核心逻辑。
        """
        if self._recorder and self._recorder.is_recording:
            self._recorder.update_component_ops(
                component_name, new_params, component_category
            )
            self.sync_status.emit(f"已同步 {component_name} 的修改到代码")

    def on_component_removed(self, component_name: str):
        """当组件被删除时调用"""
        if self._recorder:
            self._recorder.remove_component_ops(component_name)
            self.sync_status.emit(f"已从代码中移除 {component_name}")

    # =================================================================
    # AST-based graphics → code rewrite  (v2)
    # =================================================================

    def on_component_position_changed(self, component_name: str,
                                      new_x: float, new_y: float):
        """
        Called when a component is dragged on the canvas.
        Uses CodeRewriter to patch pos_x / pos_y in the source.
        """
        if not self._sync_lock.try_acquire(SyncDirection.GRAPHICS_TO_CODE):
            return
        try:
            self._conflict_detector.mark_canvas_edit(component_name)
            if self._conflict_detector.has_conflict(component_name):
                self.conflict_detected.emit(component_name)

            rw = self._get_rewriter()
            if rw and self._editor:
                code = self._editor.get_code()
                if rw.load(code):
                    if rw.update_component_position(component_name, new_x, new_y):
                        new_code = rw.commit()
                        self._editor.set_code(new_code)
                        self.sync_status.emit(f"已更新 {component_name} 位置 → ({new_x}, {new_y})")
        finally:
            self._sync_lock.release()

    def on_component_param_changed(self, component_name: str,
                                   param_name: str, new_value):
        """AST-based single-parameter rewrite."""
        if not self._sync_lock.try_acquire(SyncDirection.GRAPHICS_TO_CODE):
            return
        try:
            self._conflict_detector.mark_canvas_edit(component_name)
            rw = self._get_rewriter()
            if rw and self._editor:
                code = self._editor.get_code()
                if rw.load(code):
                    if rw.update_component_parameter(component_name, param_name, repr(new_value)):
                        new_code = rw.commit()
                        self._editor.set_code(new_code)
        finally:
            self._sync_lock.release()

    def highlight_component_code(self, component_name: str):
        """Request the code editor to highlight the lines for *component_name*."""
        rw = self._get_rewriter()
        if rw and self._editor:
            code = self._editor.get_code()
            if rw.load(code):
                from GUI.gui_modules.CodeSync.ast_analyzer import PythonASTAnalyzer
                analyzer = PythonASTAnalyzer()
                analyzer.parse(code)
                line_range = analyzer.get_line_range(component_name)
                if line_range:
                    self.component_highlight.emit(component_name, line_range[0], line_range[1])

    def _do_debounced_sync(self):
        """Called after debounce timer fires."""
        if self._pending_code_sync:
            self.sync_code_to_design(self._pending_code_sync)
            self._pending_code_sync = ""

    def request_debounced_code_sync(self, code: str):
        """Queue a code→design sync with debounce."""
        self._pending_code_sync = code
        self._debounce.request()

    # =================================================================
    # 代码 → 版图 (Python 代码 → GUI 版图)
    # =================================================================

    def sync_code_to_design(self, code: str):
        """
        执行用户编辑的代码，重建设计并更新版图。
        
        这是代码→版图方向的入口点。
        """
        if self._syncing:
            return
        if not self._sync_lock.try_acquire(SyncDirection.CODE_TO_GRAPHICS):
            logger.debug("sync_code_to_design skipped — graphics→code in progress")
            return
        self._syncing = True
        self.sync_status.emit("正在执行代码...")

        # 暂停录制，避免循环
        if self._recorder:
            self._recorder.pause_recording()

        # 在后台线程执行
        self._exec_worker = CodeExecutionWorker(code)
        self._exec_worker.execution_success.connect(self._on_rebuild_success)
        self._exec_worker.execution_error.connect(self._on_rebuild_error)
        self._exec_worker.execution_output.connect(
            lambda txt: self.sync_status.emit(f"输出: {txt[:100]}")
        )
        self._exec_worker.start()

    def _on_rebuild_success(self, design):
        """代码执行成功，重建设计"""
        self._syncing = False
        self._sync_lock.release()
        if self._recorder:
            self._recorder.start_recording()

        if design:
            self._design = design
            self.design_rebuilt.emit(design)
            self.sync_status.emit("代码 → 版图同步完成")
        else:
            self.sync_status.emit("代码执行完成 (未找到 design 对象)")

    def _on_rebuild_error(self, error_msg: str):
        """代码执行失败"""
        self._syncing = False
        self._sync_lock.release()
        if self._recorder:
            self._recorder.start_recording()
        self.error.emit(f"代码执行错误:\n{error_msg}")
        self.sync_status.emit("代码执行失败")

    def _on_code_executed(self, status: str):
        """DesignCodeEditor 执行了代码"""
        logger.info(f"代码执行状态: {status}")

    # =================================================================
    # AI 代码应用
    # =================================================================

    def apply_ai_code(self, code: str):
        """
        应用 AI 生成的代码到当前设计。
        
        AI 代码可能是:
        1. 完整设计脚本 (从头开始)
        2. 增量修改代码 (修改已有设计)
        """
        if not code.strip():
            return

        # 判断是完整脚本还是增量修改
        is_full_script = "Design()" in code or "from api.design import" in code

        if is_full_script:
            # 完整脚本: 直接执行
            self.sync_code_to_design(code)
        else:
            # 增量修改: 在当前设计上执行
            if self._recorder:
                self._recorder.record_custom(code, "AI 生成的修改")
            self._execute_incremental(code)

        # 更新代码编辑器
        if self._editor:
            if is_full_script:
                self._editor.set_code(code)
            else:
                current = self._editor.get_code()
                # 在脚本尾部(保存前)插入 AI 代码
                insertion_point = current.rfind("# ====")
                if insertion_point > 0:
                    new_code = (current[:insertion_point] 
                                + f"\n# AI 生成的修改\n{code}\n\n" 
                                + current[insertion_point:])
                else:
                    new_code = current + f"\n\n# AI 生成的修改\n{code}\n"
                self._editor.set_code(new_code)

    def _execute_incremental(self, code: str):
        """执行增量修改代码"""
        if self._design is None:
            self.error.emit("没有活跃的设计对象，无法执行增量修改")
            return

        try:
            exec_locals = {"design": self._design}
            exec(code, {"__builtins__": __builtins__}, exec_locals)
            self.design_rebuilt.emit(self._design)
            self.sync_status.emit("AI 代码已应用")
        except Exception as e:
            self.error.emit(f"AI 代码执行错误: {e}")

    # =================================================================
    # 工具方法
    # =================================================================

    def get_current_code(self) -> str:
        """获取当前完整代码"""
        if self._generator:
            return self._generator.generate()
        return ""

    def snapshot_design_to_code(self, design) -> str:
        """
        从现有 Design 对象逆向生成 Python 代码 (快照)。
        
        当用户已经通过 GUI 操作了设计但未录制时使用。
        """
        lines = [
            "from api.design import Design",
            "from addict import Dict",
            "",
            "design = Design()",
        ]

        try:
            gds = design.gds
            
            # 芯片
            if hasattr(gds, 'chips') and gds.chips and gds.chips.options:
                lines.append("\n# 芯片")
                for name, params in gds.chips.options.items():
                    w = params.get("width", 10000)
                    h = params.get("height", 10000)
                    chip_type = params.get("type", "RecChip")
                    lines.append(
                        f'design.add_chip(chip_name="{name}", chip_type="{chip_type}", '
                        f'geometric_ops=Dict({{"width": {w}, "height": {h}}}))'
                    )

            # Qubits
            if hasattr(gds, 'qubits') and gds.qubits and gds.qubits.options:
                lines.append("\n# Qubits")
                for name, params in gds.qubits.options.items():
                    q_type = params.get("type", "Transmon")
                    pos_x = params.get("pos_x", 0)
                    pos_y = params.get("pos_y", 0)
                    lines.append(f'# {name}: {q_type} at ({pos_x}, {pos_y})')
                lines.append("# (Qubits 通过 GUI 或 generate_qubits_from_topo1 生成)")

            # 耦合线
            if hasattr(gds, 'coupling_lines') and gds.coupling_lines and gds.coupling_lines.options:
                lines.append("\n# 耦合线")
                for name, params in gds.coupling_lines.options.items():
                    lines.append(f'# {name}')

        except Exception as e:
            lines.append(f"\n# 无法完整提取设计: {e}")

        lines.append("\n# 绘制 GDS")
        lines.append("design.gds.draw_gds()")
        
        return "\n".join(lines)
