"""
AetherQ Chat Panel for AI-assisted quantum chip design.

Provides:
  - Streaming chat display (markdown-capable)
  - Tool call progress visualization
  - Connection status indicator
  - Quick action buttons for common AI commands
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QColor, QTextCursor
from PySide6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QWidget, QTextEdit, QLineEdit,
    QPushButton, QLabel, QFrame, QScrollArea, QToolButton,
    QSizePolicy,
)


class AetherQPanel(QWidget):
    """Interactive chat panel for AetherQ communication."""

    message_sent = Signal(str)
    connection_requested = Signal()
    disconnection_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._connected = False
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        # Connection status bar
        status_bar = QHBoxLayout()
        self._status_dot = QLabel("●")
        self._status_dot.setStyleSheet("color: #D32F2F; font-size: 14pt;")
        status_bar.addWidget(self._status_dot)

        self._status_text = QLabel("未连接")
        self._status_text.setStyleSheet("font-size: 9pt; color: #5F6368;")
        status_bar.addWidget(self._status_text)
        status_bar.addStretch()

        self._connect_btn = QPushButton("连接")
        self._connect_btn.setFixedWidth(60)
        self._connect_btn.clicked.connect(self._on_connect_clicked)
        status_bar.addWidget(self._connect_btn)
        layout.addLayout(status_bar)

        # Separator
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: #E0E0E0;")
        layout.addWidget(sep)

        # Quick actions
        actions_layout = QHBoxLayout()
        actions_layout.setSpacing(4)
        quick_actions = [
            ("设计芯片", "设计一个 5 比特的线性链超导量子芯片"),
            ("频率分配", "为当前设计的所有量子比特分配频率，避免频率碰撞"),
            ("运行仿真", "对当前设计运行 LOM 快速仿真分析"),
            ("DRC 检查", "对当前设计执行设计规则检查并报告违例"),
        ]
        for label, prompt in quick_actions:
            btn = QToolButton()
            btn.setText(label)
            btn.setToolTip(prompt)
            btn.setStyleSheet(
                "QToolButton { border: 1px solid #D0D5DD; border-radius: 10px; "
                "padding: 3px 8px; font-size: 8pt; }"
                "QToolButton:hover { background: #E8F0FE; border-color: #1967D2; }"
            )
            btn.clicked.connect(lambda checked=False, p=prompt: self._send_quick(p))
            actions_layout.addWidget(btn)
        actions_layout.addStretch()
        layout.addLayout(actions_layout)

        # Chat display
        self._chat_display = QTextEdit()
        self._chat_display.setReadOnly(True)
        self._chat_display.setFont(QFont("Segoe UI", 10))
        self._chat_display.setStyleSheet(
            "QTextEdit { border: 1px solid #E0E0E0; border-radius: 6px; padding: 8px; }"
        )
        self._chat_display.setPlaceholderText(
            "与 AetherQ 量智大脑对话...\n\n"
            "支持自然语言设计指令，例如:\n"
            '  • "设计一个 20 比特的 surface code 芯片"\n'
            '  • "优化 Q3 和 Q7 之间的耦合强度"\n'
            '  • "运行 EPR 量子化分析"\n'
        )
        layout.addWidget(self._chat_display, stretch=1)

        # Tool call progress area
        self._progress_frame = QFrame()
        self._progress_frame.setStyleSheet(
            "QFrame { background: #FFF8E1; border: 1px solid #FFE082; "
            "border-radius: 4px; padding: 4px; }"
        )
        progress_layout = QHBoxLayout(self._progress_frame)
        progress_layout.setContentsMargins(8, 4, 8, 4)
        self._progress_icon = QLabel("⚙")
        self._progress_icon.setStyleSheet("font-size: 14pt;")
        progress_layout.addWidget(self._progress_icon)
        self._progress_text = QLabel("等待中...")
        self._progress_text.setStyleSheet("font-size: 9pt;")
        progress_layout.addWidget(self._progress_text, stretch=1)
        self._progress_frame.hide()
        layout.addWidget(self._progress_frame)

        # Input area
        input_layout = QHBoxLayout()
        input_layout.setSpacing(4)

        self._input = QLineEdit()
        self._input.setPlaceholderText("输入消息或设计指令...")
        self._input.setFont(QFont("Segoe UI", 10))
        self._input.setMinimumHeight(36)
        self._input.returnPressed.connect(self._on_send)
        input_layout.addWidget(self._input, stretch=1)

        self._send_btn = QPushButton("发送")
        self._send_btn.setProperty("primary", True)
        self._send_btn.setMinimumHeight(36)
        self._send_btn.setFixedWidth(70)
        self._send_btn.clicked.connect(self._on_send)
        input_layout.addWidget(self._send_btn)

        layout.addLayout(input_layout)

    # --- Public API ---

    def set_connected(self, connected: bool, session_id: str = "") -> None:
        self._connected = connected
        if connected:
            self._status_dot.setStyleSheet("color: #0D9A51; font-size: 14pt;")
            self._status_text.setText(f"已连接 ({session_id[:8]})" if session_id else "已连接")
            self._connect_btn.setText("断开")
        else:
            self._status_dot.setStyleSheet("color: #D32F2F; font-size: 14pt;")
            self._status_text.setText("未连接")
            self._connect_btn.setText("连接")

    def append_user_message(self, text: str) -> None:
        timestamp = datetime.now().strftime("%H:%M")
        self._chat_display.append(
            f'<div style="text-align: right; margin: 8px 0;">'
            f'<span style="background: #E8F0FE; padding: 6px 12px; border-radius: 12px; '
            f'display: inline-block;">{text}</span>'
            f'<br/><span style="color: #9AA0AE; font-size: 8pt;">你 · {timestamp}</span></div>'
        )

    def append_ai_message(self, text: str, agent: str = "AetherQ") -> None:
        timestamp = datetime.now().strftime("%H:%M")
        self._chat_display.append(
            f'<div style="margin: 8px 0;">'
            f'<span style="background: #F5F6FA; padding: 6px 12px; border-radius: 12px; '
            f'display: inline-block;">{text}</span>'
            f'<br/><span style="color: #9AA0AE; font-size: 8pt;">{agent} · {timestamp}</span></div>'
        )

    def append_ai_chunk(self, chunk: str) -> None:
        cursor = self._chat_display.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText(chunk)
        self._chat_display.setTextCursor(cursor)
        self._chat_display.ensureCursorVisible()

    def show_tool_progress(self, tool_name: str, status: str = "执行中...") -> None:
        self._progress_text.setText(f"工具调用: {tool_name} — {status}")
        self._progress_frame.show()

    def hide_tool_progress(self) -> None:
        self._progress_frame.hide()

    # --- Slots ---

    def _on_send(self) -> None:
        text = self._input.text().strip()
        if not text:
            return
        self.append_user_message(text)
        self._input.clear()
        self.message_sent.emit(text)

    def _send_quick(self, prompt: str) -> None:
        self.append_user_message(prompt)
        self.message_sent.emit(prompt)

    def _on_connect_clicked(self) -> None:
        if self._connected:
            self.disconnection_requested.emit()
        else:
            self.connection_requested.emit()
