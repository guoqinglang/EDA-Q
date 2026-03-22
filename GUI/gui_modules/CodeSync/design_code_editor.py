"""
设计代码编辑器 (DesignCodeEditor)
==================================

嵌入桌面客户端的代码面板，与设计版图双向同步：
    - 实时显示由 GUI 操作生成的 Python 代码
    - 用户编辑代码后可重新执行，更新版图
    - 支持语法高亮、行号、代码折叠
    - 支持点击代码行高亮对应的组件
"""

import sys
import os
import io
import contextlib
import logging

from PyQt5.QtCore import Qt, pyqtSignal, QRect, QSize, QThread
from PyQt5.QtGui import (QFont, QColor, QPainter, QTextFormat,
                          QSyntaxHighlighter, QTextCharFormat)
from PyQt5.QtCore import QRegularExpression
from PyQt5.QtWidgets import (QWidget, QPlainTextEdit, QTextEdit, 
                              QVBoxLayout, QHBoxLayout, QPushButton,
                              QLabel, QMessageBox, QFileDialog, QSplitter,
                              QToolBar, QAction, QProgressBar, QCompleter)
from PyQt5.QtCore import QStringListModel
from GUI.gui_modules.Global.i18n import tr  # 国际化

logger = logging.getLogger(__name__)


class PythonHighlighterFull(QSyntaxHighlighter):
    """完整的 Python 语法高亮器"""

    def __init__(self, document):
        super().__init__(document)
        self.rules = []

        # 关键字
        kw_fmt = QTextCharFormat()
        kw_fmt.setForeground(QColor("#0000FF"))
        kw_fmt.setFontWeight(QFont.Bold)
        keywords = [
            'and', 'as', 'assert', 'break', 'class', 'continue', 'def',
            'del', 'elif', 'else', 'except', 'finally', 'for', 'from',
            'global', 'if', 'import', 'in', 'is', 'lambda', 'nonlocal',
            'not', 'or', 'pass', 'raise', 'return', 'try', 'while',
            'with', 'yield', 'None', 'True', 'False',
        ]
        for w in keywords:
            self.rules.append((QRegularExpression(rf'\b{w}\b'), kw_fmt))

        # GJ-QEDA objects & namespaces
        edaq_fmt = QTextCharFormat()
        edaq_fmt.setForeground(QColor("#8B4513"))
        edaq_fmt.setFontWeight(QFont.Bold)
        edaq_words = [
            'design', 'Design', 'Dict', 'topology', 'gds',
            'qubits', 'couplers', 'resonators', 'launchpads',
            'coupling_lines', 'readout_lines', 'control_lines',
            'options', 'inject_options',
        ]
        for w in edaq_words:
            self.rules.append((QRegularExpression(rf'\b{w}\b'), edaq_fmt))

        # GJ-QEDA API methods
        api_fmt = QTextCharFormat()
        api_fmt.setForeground(QColor("#6F42C1"))
        api_methods = [
            'add_chip', 'add_cpl', 'add_qubit', 'add_resonator',
            'generate_topology', 'generate_qubits_from_topo1',
            'generate_coupling_lines_from_topo_and_qubits1',
            'routing', 'save_gds', 'show_gds',
        ]
        for w in api_methods:
            self.rules.append((QRegularExpression(rf'\b{w}\b'), api_fmt))

        # GJ-QEDA type constants
        type_fmt = QTextCharFormat()
        type_fmt.setForeground(QColor("#D63384"))
        type_names = [
            'Transmon', 'TransmonSingle', 'TransmonIBM', 'TransmonInterdigital',
            'Xmon', 'XmonIBM', 'Circlemon', 'StarQubit',
            'CouplingLineStraight', 'CouplingCavity', 'TunableCoupler',
            'ReadoutArrow', 'ReadoutCavity', 'ReadoutLineFinger',
            'RecChip',
        ]
        for w in type_names:
            self.rules.append((QRegularExpression(rf'\b{w}\b'), type_fmt))

        # 字符串
        str_fmt = QTextCharFormat()
        str_fmt.setForeground(QColor("#A31515"))
        self.rules.append((QRegularExpression(r'"[^"]*"'), str_fmt))
        self.rules.append((QRegularExpression(r"'[^']*'"), str_fmt))

        # 数字
        num_fmt = QTextCharFormat()
        num_fmt.setForeground(QColor("#098658"))
        self.rules.append((QRegularExpression(r'\b[0-9]+\.?[0-9]*\b'), num_fmt))

        # 注释
        cmt_fmt = QTextCharFormat()
        cmt_fmt.setForeground(QColor("#008000"))
        cmt_fmt.setFontItalic(True)
        self.rules.append((QRegularExpression(r'#[^\n]*'), cmt_fmt))

        # 函数名
        fn_fmt = QTextCharFormat()
        fn_fmt.setForeground(QColor("#795E26"))
        self.rules.append((QRegularExpression(r'\b\w+(?=\()'), fn_fmt))

    def highlightBlock(self, text):
        for pattern, fmt in self.rules:
            it = pattern.globalMatch(text)
            while it.hasNext():
                m = it.next()
                self.setFormat(m.capturedStart(), m.capturedLength(), fmt)


class LineNumberArea(QWidget):
    """行号区域"""

    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self):
        return QSize(self.editor.line_number_area_width(), 0)

    def paintEvent(self, event):
        self.editor.line_number_area_paint_event(event)


class CodeEditorWidget(QPlainTextEdit):
    """带行号的代码编辑器 (with component-line highlighting & AST error markers)"""

    code_executed = pyqtSignal(str)  # 执行代码后的输出

    def __init__(self, parent=None):
        super().__init__(parent)
        self.line_number_area = LineNumberArea(self)
        self.setFont(QFont("Consolas", 11))
        self.setTabStopDistance(
            self.fontMetrics().horizontalAdvance(' ') * 4
        )
        self.setLineWrapMode(QPlainTextEdit.NoWrap)

        self.blockCountChanged.connect(self.update_line_number_area_width)
        self.updateRequest.connect(self.update_line_number_area)
        self.update_line_number_area_width(0)

        self.highlighter = PythonHighlighterFull(self.document())

        # Auto-completer for GJ-QEDA API
        self._completer = QCompleter(self)
        self._completer.setWidget(self)
        self._completer.setCompletionMode(QCompleter.PopupCompletion)
        self._completer.setCaseSensitivity(Qt.CaseInsensitive)
        self._completer.setMaxVisibleItems(12)
        self._completer.activated.connect(self._insert_completion)
        self._build_completion_model()

        # Component highlighting state
        self._highlighted_lines: set = set()   # set of 0-based block numbers
        self._error_lines: set = set()         # set of 0-based block numbers with AST errors

    def line_number_area_width(self):
        digits = max(1, len(str(self.blockCount())))
        return 3 + self.fontMetrics().horizontalAdvance('9') * (digits + 1)

    def update_line_number_area_width(self, _):
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def update_line_number_area(self, rect, dy):
        if dy:
            self.line_number_area.scroll(0, dy)
        else:
            self.line_number_area.update(0, rect.y(),
                                          self.line_number_area.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self.update_line_number_area_width(0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cr = self.contentsRect()
        self.line_number_area.setGeometry(
            QRect(cr.left(), cr.top(), self.line_number_area_width(), cr.height())
        )

    def line_number_area_paint_event(self, event):
        painter = QPainter(self.line_number_area)
        painter.fillRect(event.rect(), QColor("#F0F0F0"))

        block = self.firstVisibleBlock()
        block_number = block.blockNumber()
        top = int(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + int(self.blockBoundingRect(block).height())

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                number = str(block_number + 1)
                painter.setPen(QColor("#888888"))
                painter.drawText(0, top, self.line_number_area.width() - 2,
                                 self.fontMetrics().height(),
                                 Qt.AlignRight, number)
            block = block.next()
            top = bottom
            bottom = top + int(self.blockBoundingRect(block).height())
            block_number += 1

    def keyPressEvent(self, event):
        if self._completer.popup().isVisible():
            if event.key() in (Qt.Key_Enter, Qt.Key_Return, Qt.Key_Escape, Qt.Key_Tab):
                event.ignore()
                return
        if event.key() == Qt.Key_Tab:
            self.insertPlainText("    ")
            return
        super().keyPressEvent(event)
        self._try_complete()

    # ── Auto-completion ──────────────────────────────────────

    _EDAQ_API = [
        "design", "Design()", "from api.design import Design",
        "from addict import Dict",
        "design.generate_topology(", "design.add_chip(",
        "design.generate_qubits_from_topo1(",
        "design.generate_coupling_lines_from_topo_and_qubits1(",
        "design.add_cpl(", "design.routing(",
        "design.gds.save_gds(", "design.gds.show_gds()",
        "design.gds.qubits", "design.gds.couplers",
        "design.gds.resonators", "design.gds.control_lines",
        "design.gds.readout_lines", "design.gds.launchpads",
        "design.gds.options", "design.gds.qubits.add(",
        "design.gds.couplers.add(", "design.gds.options",
        "design.gds.qubits.inject_options(",
        "design.topology.options",
        'chip_name="chip0"', 'chip_type="RecChip"',
        'qubits_type="Transmon"', 'qubits_type="Xmon"',
        'qubits_type="TransmonInterdigital"', 'qubits_type="Circlemon"',
        'cpls_type="CouplingLineStraight"', 'cpls_type="CouplingCavity"',
        'topo_col=', 'topo_row=',
        "geometric_ops=Dict({", "dist=", "pos_x=", "pos_y=",
        "pad_width", "pad_height", "pad_gap",
    ]

    def _build_completion_model(self):
        words = sorted(set(self._EDAQ_API))
        model = QStringListModel(words, self._completer)
        self._completer.setModel(model)

    def _try_complete(self):
        cursor = self.textCursor()
        block_text = cursor.block().text()
        col = cursor.positionInBlock()
        prefix = ""
        for i in range(col - 1, -1, -1):
            ch = block_text[i]
            if ch.isalnum() or ch in ('_', '.', '"'):
                prefix = ch + prefix
            else:
                break
        if len(prefix) < 2:
            self._completer.popup().hide()
            return
        self._completer.setCompletionPrefix(prefix)
        if self._completer.completionCount() == 0:
            self._completer.popup().hide()
            return
        popup = self._completer.popup()
        cr = self.cursorRect()
        cr.setWidth(popup.sizeHintForColumn(0) +
                    popup.verticalScrollBar().sizeHint().width() + 30)
        self._completer.complete(cr)

    def _insert_completion(self, completion: str):
        cursor = self.textCursor()
        prefix = self._completer.completionPrefix()
        extra = len(completion) - len(prefix)
        cursor.insertText(completion[len(prefix):])
        self.setTextCursor(cursor)

    # ── Component line highlighting ───────────────────────────

    def highlight_lines(self, start_line: int, end_line: int):
        """Highlight lines *start_line* .. *end_line* (1-based) as 'active component'."""
        self._highlighted_lines = set(range(start_line - 1, end_line))
        self._apply_extra_selections()
        # Scroll to the first highlighted line
        block = self.document().findBlockByNumber(start_line - 1)
        if block.isValid():
            cursor = self.textCursor()
            cursor.setPosition(block.position())
            self.setTextCursor(cursor)
            self.centerCursor()

    def clear_highlights(self):
        self._highlighted_lines.clear()
        self._apply_extra_selections()

    def set_error_lines(self, lines: set):
        """Set a collection of 1-based line numbers as AST error markers."""
        self._error_lines = {l - 1 for l in lines}
        self._apply_extra_selections()

    def clear_error_lines(self):
        self._error_lines.clear()
        self._apply_extra_selections()

    def _apply_extra_selections(self):
        """Combine component highlights + error markers into extra selections."""
        selections = []
        # Component highlights (light blue)
        for bnum in self._highlighted_lines:
            block = self.document().findBlockByNumber(bnum)
            if not block.isValid():
                continue
            sel = QTextEdit.ExtraSelection()
            sel.format.setBackground(QColor("#D6EAFF"))
            sel.format.setProperty(QTextFormat.FullWidthSelection, True)
            sel.cursor = self.textCursor()
            sel.cursor.setPosition(block.position())
            sel.cursor.clearSelection()
            selections.append(sel)
        # Error markers (light red)
        for bnum in self._error_lines:
            block = self.document().findBlockByNumber(bnum)
            if not block.isValid():
                continue
            sel = QTextEdit.ExtraSelection()
            sel.format.setBackground(QColor("#FFD6D6"))
            sel.format.setProperty(QTextFormat.FullWidthSelection, True)
            sel.cursor = self.textCursor()
            sel.cursor.setPosition(block.position())
            sel.cursor.clearSelection()
            selections.append(sel)
        self.setExtraSelections(selections)

    def run_ast_validation(self):
        """Parse current text and mark lines with syntax errors."""
        import ast as _ast
        code = self.toPlainText()
        try:
            _ast.parse(code)
            self.clear_error_lines()
        except SyntaxError as exc:
            if exc.lineno:
                self.set_error_lines({exc.lineno})


class AsyncScriptExecutor(QThread):
    """
    Execute a Python design script in a background thread with
    progress reporting (emitted as percentage 0-100).
    """
    progress = pyqtSignal(int)       # 0..100
    output = pyqtSignal(str)
    finished_ok = pyqtSignal(object)  # design or None
    finished_err = pyqtSignal(str)

    def __init__(self, code: str, parent=None):
        super().__init__(parent)
        self.code = code

    def run(self):
        import traceback
        self.progress.emit(10)
        try:
            exec_globals = {"__builtins__": __builtins__}
            exec_locals = {}
            self.progress.emit(30)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                exec(self.code, exec_globals, exec_locals)
            self.progress.emit(80)
            out = buf.getvalue()
            if out:
                self.output.emit(out)
            design = exec_locals.get("design") or exec_globals.get("design")
            self.progress.emit(100)
            self.finished_ok.emit(design)
        except Exception as e:
            tb = traceback.format_exc()
            self.finished_err.emit(f"{type(e).__name__}: {e}\n\n{tb}")


class DesignCodeEditor(QWidget):
    """
    设计代码编辑器面板。
    
    嵌入主窗口，实时显示设计代码，支持编辑和执行。
    
    信号:
        code_executed: 代码执行完成时发出
        code_modified_by_user: 用户手动编辑代码时发出
    """
    code_executed = pyqtSignal(str)
    code_modified_by_user = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._code_generator = None
        self._user_editing = False
        self._last_generated_code = ""
        self._async_executor = None
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # 工具栏
        toolbar = QToolBar()
        toolbar.setIconSize(QSize(16, 16))
        
        self.btn_run = QPushButton(tr("code_editor.run"))
        self.btn_run.setStyleSheet("QPushButton { background-color: #27ae60; color: white; padding: 4px 12px; }")
        self.btn_run.clicked.connect(self._execute_code)
        toolbar.addWidget(self.btn_run)

        self.btn_import = QPushButton(tr("code_editor.import") if tr("code_editor.import") != "code_editor.import" else "📂 Import")
        self.btn_import.setToolTip("Import a Python chip design script")
        self.btn_import.setStyleSheet("QPushButton { background-color: #3498db; color: white; padding: 4px 12px; }")
        self.btn_import.clicked.connect(self._import_script)
        toolbar.addWidget(self.btn_import)

        self.btn_save = QPushButton(tr("code_editor.save"))
        self.btn_save.clicked.connect(self._save_script)
        toolbar.addWidget(self.btn_save)

        self.btn_sync = QPushButton(tr("code_editor.sync"))
        self.btn_sync.setToolTip(tr("code_editor.sync_tooltip"))
        self.btn_sync.clicked.connect(self._sync_to_layout)
        toolbar.addWidget(self.btn_sync)

        toolbar.addSeparator()
        
        self.status_label = QLabel(tr("code_editor.ready"))
        self.status_label.setStyleSheet("color: #666; padding: 0 8px;")
        toolbar.addWidget(self.status_label)

        layout.addWidget(toolbar)

        # 代码编辑器 + 输出面板
        splitter = QSplitter(Qt.Vertical)

        self.code_editor = CodeEditorWidget()
        self.code_editor.setPlaceholderText(tr("code_editor.placeholder"))
        self.code_editor.textChanged.connect(self._on_user_edit)
        splitter.addWidget(self.code_editor)

        # Output panel + progress bar
        output_widget = QWidget()
        output_layout = QVBoxLayout(output_widget)
        output_layout.setContentsMargins(0, 0, 0, 0)
        output_layout.setSpacing(0)

        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._progress_bar.setMaximumHeight(6)
        self._progress_bar.setTextVisible(False)
        self._progress_bar.setVisible(False)
        self._progress_bar.setStyleSheet(
            "QProgressBar { border: none; background: #333; }"
            "QProgressBar::chunk { background: #27ae60; }"
        )
        output_layout.addWidget(self._progress_bar)

        self.output_panel = QPlainTextEdit()
        self.output_panel.setReadOnly(True)
        self.output_panel.setMaximumHeight(120)
        self.output_panel.setFont(QFont("Consolas", 10))
        self.output_panel.setPlaceholderText(tr("code_editor.output_placeholder"))
        self.output_panel.setStyleSheet("background-color: #1E1E1E; color: #D4D4D4;")
        output_layout.addWidget(self.output_panel)

        splitter.addWidget(output_widget)

        splitter.setSizes([500, 100])
        layout.addWidget(splitter)

    def set_code_generator(self, generator):
        """连接代码生成器"""
        self._code_generator = generator
        generator.code_updated.connect(self._on_code_generated)

    def _on_code_generated(self, code: str):
        """代码生成器产生新代码时更新编辑器"""
        if self._user_editing:
            return  # 用户正在手动编辑，不覆盖
        
        self._last_generated_code = code
        # 保存光标位置
        cursor = self.code_editor.textCursor()
        pos = cursor.position()
        
        self.code_editor.blockSignals(True)
        self.code_editor.setPlainText(code)
        self.code_editor.blockSignals(False)
        
        # 恢复光标
        cursor.setPosition(min(pos, len(code)))
        self.code_editor.setTextCursor(cursor)
        
        count = self._code_generator._recorder.get_operations_count()
        self.status_label.setText(tr("code_editor.updated").replace("{count}", str(count)))

    def _on_user_edit(self):
        """检测用户手动编辑"""
        current = self.code_editor.toPlainText()
        if current != self._last_generated_code:
            self._user_editing = True
            self.status_label.setText(tr("code_editor.modified"))
            self.status_label.setStyleSheet("color: #e67e22; padding: 0 8px;")

    def _execute_code(self):
        """执行当前代码"""
        code = self.code_editor.toPlainText()
        if not code.strip():
            return

        self.output_panel.clear()
        self.status_label.setText(tr("code_editor.executing"))

        output = io.StringIO()
        error_output = io.StringIO()
        
        try:
            exec_globals = {"__builtins__": __builtins__}
            exec_locals = {}
            
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error_output):
                exec(code, exec_globals, exec_locals)

            out_text = output.getvalue()
            err_text = error_output.getvalue()
            
            if out_text:
                self.output_panel.setPlainText(out_text)
            if err_text:
                self.output_panel.appendPlainText(f"\n[stderr]\n{err_text}")
            
            if not out_text and not err_text:
                self.output_panel.setPlainText(tr("code_editor.no_output"))

            self.status_label.setText(tr("code_editor.success"))
            self.status_label.setStyleSheet("color: #27ae60; padding: 0 8px;")
            
            # 发出执行完成信号，携带 design 对象 (如果存在)
            if "design" in exec_locals:
                self.code_executed.emit("success")

        except Exception as e:
            self.output_panel.setPlainText(f"{tr('code_editor.exec_error')}:\n{type(e).__name__}: {e}")
            self.status_label.setText(tr("code_editor.failed"))
            self.status_label.setStyleSheet("color: #e74c3c; padding: 0 8px;")

    def _sync_to_layout(self):
        """执行代码并同步到版图"""
        self._execute_code()
        self._user_editing = False
        self.status_label.setStyleSheet("color: #666; padding: 0 8px;")
        self.code_modified_by_user.emit(self.code_editor.toPlainText())

    def _import_script(self):
        """Import a Python chip design script from file."""
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Chip Design Script" if tr("code_editor.import_title") == "code_editor.import_title"
            else tr("code_editor.import_title"),
            "",
            "Python Files (*.py);;All Files (*)"
        )
        if path:
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    code = f.read()
                self.set_code(code)
                fname = os.path.basename(path)
                self.status_label.setText(f"Imported: {fname}")
                self.status_label.setStyleSheet("color: #3498db; padding: 0 8px;")
                self.output_panel.setPlainText(
                    f"✓ Imported {fname} ({len(code)} chars, {code.count(chr(10))+1} lines)\n"
                    f"Path: {path}\n\n"
                    f"Click 'Run' to execute, or 'Sync' to apply to layout."
                )
            except Exception as e:
                self.status_label.setText("Import failed")
                self.status_label.setStyleSheet("color: #e74c3c; padding: 0 8px;")
                self.output_panel.setPlainText(f"Import error:\n{type(e).__name__}: {e}")

    def _save_script(self):
        """保存脚本到文件"""
        path, _ = QFileDialog.getSaveFileName(
            self, tr("dialog.save_design_script"), "design_script.py",
            "Python Files (*.py);;All Files (*)"
        )
        if path:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(self.code_editor.toPlainText())
            self.status_label.setText(tr("code_editor.saved").replace("{filename}", os.path.basename(path)))

    def set_code(self, code: str):
        """外部设置代码内容"""
        self._last_generated_code = code
        self.code_editor.blockSignals(True)
        self.code_editor.setPlainText(code)
        self.code_editor.blockSignals(False)
        self._user_editing = False

    def get_code(self) -> str:
        """获取当前代码"""
        return self.code_editor.toPlainText()

    # ── Async execution ──

    def execute_async(self):
        """Execute the current code asynchronously with progress bar."""
        code = self.code_editor.toPlainText()
        if not code.strip():
            return
        self.output_panel.clear()
        self._progress_bar.setVisible(True)
        self._progress_bar.setValue(0)
        self.status_label.setText(tr("code_editor.executing"))
        self.btn_run.setEnabled(False)

        self._async_executor = AsyncScriptExecutor(code)
        self._async_executor.progress.connect(self._on_async_progress)
        self._async_executor.output.connect(lambda t: self.output_panel.setPlainText(t))
        self._async_executor.finished_ok.connect(self._on_async_ok)
        self._async_executor.finished_err.connect(self._on_async_err)
        self._async_executor.start()

    def _on_async_progress(self, pct: int):
        self._progress_bar.setValue(pct)

    def _on_async_ok(self, design):
        self._progress_bar.setVisible(False)
        self.btn_run.setEnabled(True)
        self.status_label.setText(tr("code_editor.success"))
        self.status_label.setStyleSheet("color: #27ae60; padding: 0 8px;")
        if design:
            self.code_executed.emit("success")

    def _on_async_err(self, msg: str):
        self._progress_bar.setVisible(False)
        self.btn_run.setEnabled(True)
        self.output_panel.setPlainText(f"{tr('code_editor.exec_error')}:\n{msg}")
        self.status_label.setText(tr("code_editor.failed"))
        self.status_label.setStyleSheet("color: #e74c3c; padding: 0 8px;")

    # ── component highlight helpers (delegated to CodeEditorWidget) ──

    def highlight_component(self, component_name: str, start_line: int, end_line: int):
        """Highlight the lines for a specific component."""
        self.code_editor.highlight_lines(start_line, end_line)

    def clear_highlights(self):
        self.code_editor.clear_highlights()

    def validate_syntax(self):
        """Run AST validation and mark error lines."""
        self.code_editor.run_ast_validation()
