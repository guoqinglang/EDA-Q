"""
代码编辑器面板 - Python 脚本编辑，与画布双向同步

支持 Q-EDA 标准化代码结构 (Section 1-5)，
通过 CodeSynchronizer 实现图形↔代码无损同步。
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QColor
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QPlainTextEdit,
)

from qeda.core.codegen.synchronizer import CodeSynchronizer, SyncSource


class CodeEditorPanel(QWidget):
    """
    代码编辑面板：Python 语法高亮、防抖、与 Design 双向同步。
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._synchronizer: Optional[CodeSynchronizer] = None
        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.timeout.connect(self._on_debounce_fired)
        self._suppress_text_update = False

        self._editor = QPlainTextEdit()
        self._editor.setPlaceholderText(
            "# Q-EDA 设计脚本\n"
            "# 图形编辑与代码自动同步\n"
            "# 创建设计后在此编辑..."
        )
        self._editor.setFont(QFont("Consolas", 10))
        self._editor.setTabStopDistance(4 * self._editor.fontMetrics().horizontalAdvance(" "))
        self._editor.textChanged.connect(self._on_text_changed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._editor)

    @property
    def synchronizer(self) -> CodeSynchronizer | None:
        return self._synchronizer

    def set_synchronizer(self, sync: CodeSynchronizer) -> None:
        """绑定 CodeSynchronizer，建立双向同步。"""
        self._synchronizer = sync
        sync.on_code_changed(self._handle_code_changed)
        sync.on_canvas_changed(self._handle_canvas_changed)
        self._refresh_from_design()

    def _refresh_from_design(self) -> None:
        """从 Design 模型刷新代码。"""
        if not self._synchronizer:
            return
        code = self._synchronizer.refresh_code_from_design()
        self._suppress_text_update = True
        self._editor.setPlainText(code)
        self._suppress_text_update = False

    def _on_text_changed(self) -> None:
        """文本变更，防抖后触发同步。"""
        if self._suppress_text_update or not self._synchronizer:
            return
        self._debounce_timer.stop()
        self._debounce_timer.start(500)

    def _on_debounce_fired(self) -> None:
        """防抖结束，应用代码变更到 Design。"""
        if not self._synchronizer:
            return
        new_code = self._editor.toPlainText()
        self._synchronizer.apply_code_change(new_code)

    def _handle_code_changed(self, code: str, source: SyncSource) -> None:
        """CodeSynchronizer 通知代码已更新（来自 canvas/agent）。"""
        if source == SyncSource.CODE:
            return
        self._suppress_text_update = True
        self._editor.setPlainText(code)
        self._suppress_text_update = False

    def _handle_canvas_changed(self, changes: dict, source: SyncSource) -> None:
        """CodeSynchronizer 通知画布应更新（来自 code/agent）。"""
        pass  # 由 MainWindow 将 changes 转发给 Canvas 刷新

    def get_code(self) -> str:
        return self._editor.toPlainText()

    def set_code(self, code: str) -> None:
        self._suppress_text_update = True
        self._editor.setPlainText(code)
        self._suppress_text_update = False
