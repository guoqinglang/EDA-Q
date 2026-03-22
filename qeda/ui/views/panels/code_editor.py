"""
Python code editor with syntax highlighting.

Provides bidirectional sync with the design model via CodeSynchronizer:
  - Canvas/agent changes regenerate code here
  - User edits parse back to update the Design model
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal, QTimer, QRegularExpression
from PySide6.QtGui import (
    QColor, QFont, QSyntaxHighlighter, QTextCharFormat,
    QTextDocument, QPainter,
)
from PySide6.QtWidgets import (
    QVBoxLayout, QWidget, QPlainTextEdit, QTextEdit,
    QLabel, QHBoxLayout, QPushButton,
)


class PythonHighlighter(QSyntaxHighlighter):
    """Syntax highlighter for Python code in the Q-EDA code editor."""

    def __init__(self, document: QTextDocument) -> None:
        super().__init__(document)
        self._rules: list[tuple[QRegularExpression, QTextCharFormat]] = []
        self._setup_rules()

    def _setup_rules(self) -> None:
        # Keywords
        kw_format = QTextCharFormat()
        kw_format.setForeground(QColor("#0033B3"))
        kw_format.setFontWeight(QFont.Weight.Bold)
        keywords = [
            "False", "None", "True", "and", "as", "assert", "async", "await",
            "break", "class", "continue", "def", "del", "elif", "else",
            "except", "finally", "for", "from", "global", "if", "import",
            "in", "is", "lambda", "nonlocal", "not", "or", "pass", "raise",
            "return", "try", "while", "with", "yield",
        ]
        for kw in keywords:
            pattern = QRegularExpression(rf"\b{kw}\b")
            self._rules.append((pattern, kw_format))

        # Built-in functions
        builtin_format = QTextCharFormat()
        builtin_format.setForeground(QColor("#8000FF"))
        builtins = [
            "print", "range", "len", "int", "float", "str", "list", "dict",
            "set", "tuple", "type", "isinstance", "hasattr", "getattr",
        ]
        for b in builtins:
            self._rules.append((QRegularExpression(rf"\b{b}\b"), builtin_format))

        # Strings
        str_format = QTextCharFormat()
        str_format.setForeground(QColor("#067D17"))
        self._rules.append((QRegularExpression(r'"[^"\\]*(\\.[^"\\]*)*"'), str_format))
        self._rules.append((QRegularExpression(r"'[^'\\]*(\\.[^'\\]*)*'"), str_format))

        # Numbers
        num_format = QTextCharFormat()
        num_format.setForeground(QColor("#1750EB"))
        self._rules.append((QRegularExpression(r"\b\d+\.?\d*([eE][+-]?\d+)?\b"), num_format))

        # Comments
        comment_format = QTextCharFormat()
        comment_format.setForeground(QColor("#8C8C8C"))
        comment_format.setFontItalic(True)
        self._rules.append((QRegularExpression(r"#[^\n]*"), comment_format))

        # Decorators
        deco_format = QTextCharFormat()
        deco_format.setForeground(QColor("#9E880D"))
        self._rules.append((QRegularExpression(r"@\w+"), deco_format))

        # Self / cls
        self_format = QTextCharFormat()
        self_format.setForeground(QColor("#94558D"))
        self_format.setFontItalic(True)
        self._rules.append((QRegularExpression(r"\bself\b"), self_format))
        self._rules.append((QRegularExpression(r"\bcls\b"), self_format))

        # Section comments (Q-EDA code structure)
        section_format = QTextCharFormat()
        section_format.setForeground(QColor("#1967D2"))
        section_format.setFontWeight(QFont.Weight.Bold)
        self._rules.append((QRegularExpression(r"# === .+ ==="), section_format))

    def highlightBlock(self, text: str) -> None:
        for pattern, fmt in self._rules:
            it = pattern.globalMatch(text)
            while it.hasNext():
                match = it.next()
                self.setFormat(match.capturedStart(), match.capturedLength(), fmt)


class CodeEditorPanel(QWidget):
    """
    Code editor panel with Python syntax highlighting.

    Integrates with CodeSynchronizer for bidirectional design↔code sync.
    """

    code_changed = Signal(str)

    DEBOUNCE_MS = 500

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._suppressing = False
        self._setup_ui()

        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.timeout.connect(self._emit_code_changed)

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Header bar
        header = QHBoxLayout()
        header.setContentsMargins(8, 4, 8, 4)
        title = QLabel("设计代码")
        title.setStyleSheet("font-weight: bold; font-size: 9pt;")
        header.addWidget(title)

        self._sync_label = QLabel("已同步")
        self._sync_label.setStyleSheet("color: #0D9A51; font-size: 8pt;")
        header.addWidget(self._sync_label)
        header.addStretch()

        self._run_btn = QPushButton("执行")
        self._run_btn.setFixedWidth(60)
        self._run_btn.setProperty("primary", True)
        header.addWidget(self._run_btn)

        layout.addLayout(header)

        # Editor
        self._editor = QPlainTextEdit()
        self._editor.setFont(QFont("Consolas", 10))
        self._editor.setTabStopDistance(
            self._editor.fontMetrics().horizontalAdvance(" ") * 4
        )
        self._editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self._editor.setPlaceholderText(
            "# Q-EDA 设计代码\n"
            "# 创建设计后将自动生成代码...\n"
        )

        self._highlighter = PythonHighlighter(self._editor.document())
        self._editor.textChanged.connect(self._on_text_changed)
        layout.addWidget(self._editor)

    def set_code(self, code: str) -> None:
        """Set code content without triggering the change signal."""
        self._suppressing = True
        self._editor.setPlainText(code)
        self._sync_label.setText("已同步")
        self._sync_label.setStyleSheet("color: #0D9A51; font-size: 8pt;")
        self._suppressing = False

    def get_code(self) -> str:
        return self._editor.toPlainText()

    def append_code(self, code: str) -> None:
        self._suppressing = True
        self._editor.appendPlainText(code)
        self._suppressing = False

    def _on_text_changed(self) -> None:
        if self._suppressing:
            return
        self._sync_label.setText("未同步")
        self._sync_label.setStyleSheet("color: #F57C00; font-size: 8pt;")
        self._debounce_timer.start(self.DEBOUNCE_MS)

    def _emit_code_changed(self) -> None:
        self.code_changed.emit(self._editor.toPlainText())
        self._sync_label.setText("已同步")
        self._sync_label.setStyleSheet("color: #0D9A51; font-size: 8pt;")
