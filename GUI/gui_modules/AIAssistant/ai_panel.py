"""
AI 助手面板 (AIAssistantPanel)
================================

桌面客户端中的 AI 聊天界面，类似 Cursor/VS Code 的 AI 面板。
支持：
    - 自然语言设计芯片
    - AI 生成的代码可一键应用到设计
    - 流式显示 AI 响应
    - 上下文感知 (自动获取当前设计状态)
    - 多后端切换 (OpenAI/Qwen/Ollama)
"""

import os
import re
import logging
from PyQt5.QtCore import Qt, pyqtSignal, QSize, QThread
from PyQt5.QtGui import QFont, QColor, QTextCursor, QIcon
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QPlainTextEdit,
    QPushButton, QLabel, QComboBox, QLineEdit, QTabWidget,
    QSplitter, QScrollArea, QFrame, QMessageBox, QApplication,
    QDialog, QFormLayout, QDialogButtonBox, QGroupBox, QTextBrowser,
    QFileDialog, QToolButton,
)

from GUI.gui_modules.AIAssistant.ai_backend import AIBackend, AIConfig
from GUI.gui_modules.AIAssistant.context_provider import DesignContextProvider
from GUI.gui_modules.Global.i18n import tr  # 国际化

logger = logging.getLogger(__name__)


class ChatMessage(QFrame):
    """单条聊天消息 Widget"""

    def __init__(self, role: str, content: str = "", parent=None):
        super().__init__(parent)
        self.role = role
        self._code_blocks = []
        self._setup_ui(content)

    def _setup_ui(self, content: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)

        # 角色标签（小字）
        role_label = QLabel(tr("ai.role_assistant") if self.role == "assistant" else tr("ai.role_user"))
        role_label.setFont(QFont("Microsoft YaHei", 7))
        if self.role == "assistant":
            role_label.setStyleSheet("color: #2ecc71; padding: 0px; margin: 0px;")
        else:
            role_label.setStyleSheet("color: #3498db; padding: 0px; margin: 0px;")
        layout.addWidget(role_label)

        # 消息内容（大字，更清晰）
        self.content_display = QTextBrowser()
        self.content_display.setOpenExternalLinks(False)
        self.content_display.setFont(QFont("Microsoft YaHei", 11))
        self.content_display.setFrameStyle(QFrame.NoFrame)
        self.content_display.setStyleSheet(
            "QTextBrowser { background-color: transparent; border: none; "
            "line-height: 1.5; }"
        )
        if content:
            self.set_content(content)
        layout.addWidget(self.content_display)

        # 如果是 AI 消息，添加操作按钮
        if self.role == "assistant":
            btn_layout = QHBoxLayout()
            btn_layout.setContentsMargins(0, 0, 0, 0)
            
            self.btn_apply = QPushButton(tr("ai.apply_code"))
            self.btn_apply.setStyleSheet(
                "QPushButton { background-color: #27ae60; color: white; "
                "padding: 4px 12px; border-radius: 3px; }"
                "QPushButton:hover { background-color: #219a52; }"
            )
            self.btn_apply.setVisible(False)
            btn_layout.addWidget(self.btn_apply)

            self.btn_copy = QPushButton(tr("ai.copy_code"))
            self.btn_copy.setStyleSheet(
                "QPushButton { background-color: #3498db; color: white; "
                "padding: 4px 12px; border-radius: 3px; }"
                "QPushButton:hover { background-color: #2980b9; }"
            )
            self.btn_copy.setVisible(False)
            self.btn_copy.clicked.connect(self._copy_code)
            btn_layout.addWidget(self.btn_copy)

            btn_layout.addStretch()
            layout.addLayout(btn_layout)

        # 样式
        if self.role == "user":
            self.setStyleSheet(
                "ChatMessage { background-color: #E8F4FD; border-radius: 6px; "
                "margin: 2px 30px 2px 2px; }"
            )
        else:
            self.setStyleSheet(
                "ChatMessage { background-color: #F0FFF0; border-radius: 6px; "
                "margin: 2px 2px 2px 30px; }"
            )

    def set_content(self, content: str):
        """设置消息内容，解析 markdown 代码块"""
        self._extract_code_blocks(content)
        html = self._markdown_to_html(content)
        self.content_display.setHtml(html)
        
        # 自动调整高度
        doc = self.content_display.document()
        doc.setTextWidth(self.content_display.viewport().width())
        height = int(doc.size().height()) + 10
        self.content_display.setMinimumHeight(min(height, 600))
        self.content_display.setMaximumHeight(min(height, 600))

        # 如果有代码块，显示操作按钮
        if self._code_blocks and self.role == "assistant":
            self.btn_apply.setVisible(True)
            self.btn_copy.setVisible(True)

    def append_content(self, chunk: str):
        """追加内容 (流式响应)"""
        cursor = self.content_display.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.insertText(chunk)
        self.content_display.setTextCursor(cursor)
        self.content_display.ensureCursorVisible()

    def finalize_content(self, full_content: str):
        """最终化内容 (流式响应结束)"""
        self.set_content(full_content)

    def _extract_code_blocks(self, text: str):
        """提取代码块"""
        self._code_blocks = []
        pattern = r'```(?:python)?\s*\n(.*?)```'
        for match in re.finditer(pattern, text, re.DOTALL):
            self._code_blocks.append(match.group(1).strip())

    def get_code_blocks(self) -> list:
        """获取所有代码块"""
        return self._code_blocks

    def _copy_code(self):
        """复制代码到剪贴板"""
        if self._code_blocks:
            code = "\n\n".join(self._code_blocks)
            QApplication.clipboard().setText(code)

    def _markdown_to_html(self, text: str) -> str:
        """简单 markdown 转 HTML"""
        # 代码块
        text = re.sub(
            r'```(?:python)?\s*\n(.*?)```',
            r'<pre style="background-color:#1E1E1E; color:#D4D4D4; padding:10px; '
            r'border-radius:6px; font-family:Consolas,monospace; font-size:13px; '
            r'line-height:1.5;">\1</pre>',
            text, flags=re.DOTALL,
        )
        # 行内代码
        text = re.sub(
            r'`([^`]+)`',
            r'<code style="background-color:#E8E8E8; padding:2px 5px; border-radius:3px; font-family:Consolas,monospace; font-size:12px;">\1</code>',
            text,
        )
        # 标题
        text = re.sub(r'^### (.+)$', r'<h4>\1</h4>', text, flags=re.MULTILINE)
        text = re.sub(r'^## (.+)$', r'<h3>\1</h3>', text, flags=re.MULTILINE)
        # 粗体
        text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
        # 换行
        text = text.replace("\n", "<br>")
        return text


class AIConfigDialog(QDialog):
    """AI 配置对话框"""

    def __init__(self, config: AIConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self.setWindowTitle(tr("ai.config.title"))
        self.setMinimumWidth(500)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # 后端选择
        backend_group = QGroupBox(tr("ai.config.backend_group"))
        backend_layout = QFormLayout()
        
        self.combo_backend = QComboBox()
        self.combo_backend.addItems([tr("ai.config.qwen"), tr("ai.config.openai"), tr("ai.config.ollama"), tr("ai.config.custom")])
        backend_map = {AIConfig.QWEN: 0, AIConfig.OPENAI: 1, AIConfig.OLLAMA: 2, AIConfig.CUSTOM: 3}
        self.combo_backend.setCurrentIndex(backend_map.get(self.config.backend, 0))
        self.combo_backend.currentIndexChanged.connect(self._on_backend_changed)
        backend_layout.addRow(tr("ai.config.backend_label"), self.combo_backend)
        
        backend_group.setLayout(backend_layout)
        layout.addWidget(backend_group)

        # API 设置
        api_group = QGroupBox(tr("ai.config.api_group"))
        api_layout = QFormLayout()

        self.edit_url = QLineEdit(self.config.api_url)
        self.edit_url.setPlaceholderText("API URL")
        api_layout.addRow(tr("ai.config.url_label"), self.edit_url)

        self.edit_key = QLineEdit(self.config.api_key)
        self.edit_key.setEchoMode(QLineEdit.Password)
        self.edit_key.setPlaceholderText("API Key")
        api_layout.addRow(tr("ai.config.key_label"), self.edit_key)

        self.edit_model = QLineEdit(self.config.model)
        self.edit_model.setPlaceholderText(tr("ai.config.model_label"))
        api_layout.addRow(tr("ai.config.model_label"), self.edit_model)

        api_group.setLayout(api_layout)
        layout.addWidget(api_group)

        # 提示
        self.hint_label = QLabel()
        self.hint_label.setWordWrap(True)
        self.hint_label.setStyleSheet("color: #666; font-size: 11px;")
        layout.addWidget(self.hint_label)
        self._on_backend_changed(self.combo_backend.currentIndex())

        # 按钮
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_backend_changed(self, index):
        """后端切换时更新 UI"""
        hints = {
            0: "通义千问: 在 https://dashscope.console.aliyun.com/ 获取 API Key\n"
               "推荐模型: qwen-plus, qwen-turbo, qwen-max",
            1: "OpenAI: 在 https://platform.openai.com/ 获取 API Key\n"
               "推荐模型: gpt-4, gpt-4o, gpt-3.5-turbo",
            2: "Ollama: 本地运行，无需 API Key\n"
               "安装: https://ollama.ai/ → ollama pull qwen2.5-coder:7b",
            3: "自定义 API: 需兼容 OpenAI 格式",
        }
        defaults = {
            0: ("https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions", "qwen-plus"),
            1: ("https://api.openai.com/v1/chat/completions", "gpt-4"),
            2: ("http://localhost:11434/api/chat", "qwen2.5-coder:7b"),
            3: ("", ""),
        }
        self.hint_label.setText(hints.get(index, ""))
        url, model = defaults.get(index, ("", ""))
        if not self.edit_url.text() or self.edit_url.text() in [d[0] for d in defaults.values()]:
            self.edit_url.setText(url)
        if not self.edit_model.text() or self.edit_model.text() in [d[1] for d in defaults.values()]:
            self.edit_model.setText(model)

    def get_config(self) -> AIConfig:
        """获取配置"""
        backend_map = {0: AIConfig.QWEN, 1: AIConfig.OPENAI, 2: AIConfig.OLLAMA, 3: AIConfig.CUSTOM}
        cfg = AIConfig()
        cfg.backend = backend_map.get(self.combo_backend.currentIndex(), AIConfig.QWEN)
        cfg.api_url = self.edit_url.text().strip()
        cfg.api_key = self.edit_key.text().strip()
        cfg.model = self.edit_model.text().strip()
        return cfg


class _AgentWorker(QThread):
    """Runs an orchestrator task in a background thread."""
    finished = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, orchestrator, message, agent_type, context):
        super().__init__()
        self._orch = orchestrator
        self._msg = message
        self._atype = agent_type
        self._ctx = context

    def run(self):
        try:
            resp = self._orch.execute_task_sync(
                self._msg, agent_type=self._atype, context=self._ctx,
            )
            self.finished.emit(resp.content)
        except Exception as exc:
            self.error.emit(str(exc))


class AIAssistantPanel(QWidget):
    """
    AI 助手面板 (主界面)。
    
    嵌入桌面客户端的 AI 聊天界面，支持:
    - 自然语言描述 → AI 生成设计代码
    - AI 代码可一键应用到当前设计
    - 流式显示响应
    - 设计上下文自动注入
    - Multi-agent dispatch (Design / Simulation / Optimization)
    - Design context panel
    
    信号:
        code_to_apply: 用户点击"应用代码"时发出，携带代码字符串
        design_update_requested: AI 建议更新设计时发出
    """
    code_to_apply = pyqtSignal(str)
    design_update_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ai_backend = AIBackend()
        self.context_provider = DesignContextProvider()
        self._current_ai_message = None

        # Multi-agent orchestrator (lazy init)
        self._orchestrator = None
        self._selected_agent_type = None  # None = auto-detect

        self._setup_ui()
        self._connect_signals()
        self._init_agents()

    def _init_agents(self):
        """Initialise the multi-agent orchestrator and register agents."""
        try:
            from GUI.gui_modules.AIAssistant.agents.orchestrator import AgentOrchestrator
            from GUI.gui_modules.AIAssistant.agents.design_agent import DesignAgent
            from GUI.gui_modules.AIAssistant.agents.simulation_agent import SimulationAgent
            from GUI.gui_modules.AIAssistant.agents.optimization_agent import OptimizationAgent

            self._orchestrator = AgentOrchestrator()
            self._orchestrator.register_agent(DesignAgent())
            self._orchestrator.register_agent(SimulationAgent())
            self._orchestrator.register_agent(OptimizationAgent())
            logger.info("Multi-agent orchestrator initialised with 3 agents")
        except Exception as exc:
            logger.warning("Failed to initialise agents: %s", exc)
            self._orchestrator = None

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # 顶部工具栏
        top_bar = QHBoxLayout()
        
        title = QLabel(tr("ai.title"))
        title.setFont(QFont("Microsoft YaHei", 11, QFont.Bold))
        title.setStyleSheet("color: #2c3e50; padding: 4px;")
        top_bar.addWidget(title)

        # ── Agent type selector ──
        self._agent_combo = QComboBox()
        self._agent_combo.addItem(tr("agents.orchestrator"), "auto")
        self._agent_combo.addItem(tr("agents.design"), "design")
        self._agent_combo.addItem(tr("agents.simulation"), "simulation")
        self._agent_combo.addItem(tr("agents.optimization"), "optimization")
        self._agent_combo.setToolTip("Select AI agent (or auto for orchestrator routing)")
        self._agent_combo.setMaximumWidth(150)
        self._agent_combo.currentIndexChanged.connect(self._on_agent_changed)
        top_bar.addWidget(self._agent_combo)
        
        top_bar.addStretch()

        self.btn_import_code = QPushButton("📂 " + (tr("ai.import_code") if tr("ai.import_code") != "ai.import_code" else "Import Code"))
        self.btn_import_code.setToolTip("Import a Python chip design file to chat or apply")
        self.btn_import_code.setStyleSheet(
            "QPushButton { background-color: #3498db; color: white; padding: 4px 8px; border-radius: 3px; }"
            "QPushButton:hover { background-color: #2980b9; }"
        )
        self.btn_import_code.clicked.connect(self._import_design_code)
        top_bar.addWidget(self.btn_import_code)

        self.btn_config = QPushButton(tr("ai.settings"))
        self.btn_config.setStyleSheet(
            "QPushButton { padding: 4px 8px; }"
        )
        self.btn_config.clicked.connect(self._open_config)
        top_bar.addWidget(self.btn_config)

        self.btn_clear = QPushButton(tr("ai.clear_chat"))
        self.btn_clear.clicked.connect(self._clear_chat)
        top_bar.addWidget(self.btn_clear)

        layout.addLayout(top_bar)

        # 聊天区域
        self.chat_scroll = QScrollArea()
        self.chat_scroll.setWidgetResizable(True)
        self.chat_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        
        self.chat_container = QWidget()
        self.chat_layout = QVBoxLayout(self.chat_container)
        self.chat_layout.setAlignment(Qt.AlignTop)
        self.chat_layout.setSpacing(4)
        
        # 欢迎消息
        welcome = ChatMessage("assistant", tr("ai.welcome"))
        self.chat_layout.addWidget(welcome)
        
        self.chat_scroll.setWidget(self.chat_container)
        layout.addWidget(self.chat_scroll, 1)

        # ── Collapsible design context panel ──
        self._ctx_frame = QFrame()
        self._ctx_frame.setStyleSheet(
            "QFrame { background: #f0f4f8; border: 1px solid #d0d7de; border-radius: 4px; }"
        )
        ctx_layout = QVBoxLayout(self._ctx_frame)
        ctx_layout.setContentsMargins(6, 4, 6, 4)
        ctx_header = QPushButton(tr("agents.context_panel"))
        ctx_header.setFlat(True)
        ctx_header.setStyleSheet("font-weight:bold; text-align:left; font-size:11px;")
        ctx_header.setCheckable(True)
        ctx_header.toggled.connect(self._toggle_context_panel)
        ctx_layout.addWidget(ctx_header)
        self._ctx_label = QLabel("(no design loaded)")
        self._ctx_label.setWordWrap(True)
        self._ctx_label.setStyleSheet("font-size:10px; color:#555;")
        self._ctx_label.setVisible(False)
        ctx_layout.addWidget(self._ctx_label)
        layout.addWidget(self._ctx_frame)

        # 快捷操作区
        quick_actions = QHBoxLayout()
        quick_btns = [
            (tr("ai.quick.design_chip"), tr("ai.quick.design_chip_prompt")),
            (tr("ai.quick.optimize"), tr("ai.quick.optimize_prompt")),
            (tr("ai.quick.add_readout"), tr("ai.quick.add_readout_prompt")),
        ]
        for label, prompt in quick_btns:
            btn = QPushButton(label)
            btn.setStyleSheet(
                "QPushButton { background-color: #ECF0F1; border: 1px solid #BDC3C7; "
                "border-radius: 12px; padding: 4px 10px; font-size: 11px; }"
                "QPushButton:hover { background-color: #D5DBDB; }"
            )
            btn.clicked.connect(lambda checked, p=prompt: self._send_quick_message(p))
            quick_actions.addWidget(btn)
        quick_actions.addStretch()
        layout.addLayout(quick_actions)

        # 输入区域
        input_frame = QFrame()
        input_frame.setStyleSheet(
            "QFrame { background-color: #FAFAFA; border-top: 1px solid #E0E0E0; }"
        )
        input_layout = QHBoxLayout(input_frame)

        self.input_edit = QPlainTextEdit()
        self.input_edit.setPlaceholderText(tr("ai.input_placeholder"))
        self.input_edit.setMaximumHeight(80)
        self.input_edit.setFont(QFont("Microsoft YaHei", 10))
        input_layout.addWidget(self.input_edit)

        btn_box = QVBoxLayout()
        self.btn_send = QPushButton(tr("ai.send"))
        self.btn_send.setStyleSheet(
            "QPushButton { background-color: #3498DB; color: white; "
            "padding: 8px 20px; border-radius: 4px; font-weight: bold; }"
            "QPushButton:hover { background-color: #2980B9; }"
        )
        self.btn_send.clicked.connect(self._send_message)
        btn_box.addWidget(self.btn_send)
        
        self.btn_stop = QPushButton(tr("ai.stop"))
        self.btn_stop.setStyleSheet(
            "QPushButton { background-color: #E74C3C; color: white; "
            "padding: 4px 12px; border-radius: 4px; }"
        )
        self.btn_stop.setVisible(False)
        self.btn_stop.clicked.connect(self._stop_generation)
        btn_box.addWidget(self.btn_stop)
        
        input_layout.addLayout(btn_box)
        layout.addWidget(input_frame)

        # 状态栏
        self.status_bar = QLabel(tr("ai.not_configured"))
        self.status_bar.setStyleSheet(
            "QLabel { color: #999; font-size: 10px; padding: 2px 8px; }"
        )
        layout.addWidget(self.status_bar)

    def _connect_signals(self):
        """连接 AI 后端信号"""
        self.ai_backend.response_chunk.connect(self._on_response_chunk)
        self.ai_backend.response_complete.connect(self._on_response_complete)
        self.ai_backend.error.connect(self._on_error)

    def _send_message(self):
        """发送用户消息"""
        text = self.input_edit.toPlainText().strip()
        if not text:
            return

        if not self.ai_backend.is_configured:
            QMessageBox.warning(self, tr("ai.unconfigured_warning.title"), tr("ai.unconfigured_warning.text"))
            return

        # 添加用户消息
        user_msg = ChatMessage("user", text)
        self.chat_layout.addWidget(user_msg)

        # 创建 AI 回复占位
        self._current_ai_message = ChatMessage("assistant", tr("ai.thinking"))
        self.chat_layout.addWidget(self._current_ai_message)
        
        # 滚动到底部
        self._scroll_to_bottom()

        # UI 状态
        self.input_edit.clear()
        self.btn_send.setEnabled(False)
        self.btn_stop.setVisible(True)

        # 获取设计上下文
        context = self.context_provider.get_brief_context()

        # Route through multi-agent orchestrator when an agent is selected
        if self._orchestrator and self._selected_agent_type is not None:
            ctx_dict = {"design_context": context} if context else None
            self._agent_worker = _AgentWorker(
                self._orchestrator, text, self._selected_agent_type, ctx_dict,
            )
            self._agent_worker.finished.connect(self._on_response_complete)
            self._agent_worker.error.connect(self._on_error)
            self._agent_worker.start()
        else:
            self.ai_backend.send_message(text, design_context=context)

        self.status_bar.setText(tr("ai.thinking_status"))

    def _send_quick_message(self, prompt: str):
        """发送快捷消息"""
        self.input_edit.setPlainText(prompt)
        self._send_message()

    def _on_response_chunk(self, chunk: str):
        """收到流式响应片段"""
        if self._current_ai_message:
            # 第一个 chunk 时清除 thinking placeholder
            if self._current_ai_message.content_display.toPlainText() == tr("ai.thinking"):
                self._current_ai_message.content_display.clear()
            self._current_ai_message.append_content(chunk)
            self._scroll_to_bottom()

    def _on_response_complete(self, full_response: str):
        """完整响应接收完成"""
        if self._current_ai_message:
            self._current_ai_message.finalize_content(full_response)
            
            # 如果有代码块，连接"应用代码"按钮
            code_blocks = self._current_ai_message.get_code_blocks()
            if code_blocks:
                self._current_ai_message.btn_apply.clicked.connect(
                    lambda: self._apply_code(code_blocks)
                )

        self._current_ai_message = None
        self.btn_send.setEnabled(True)
        self.btn_stop.setVisible(False)
        self.status_bar.setText(tr("ai.ready"))
        self._scroll_to_bottom()

    def _on_error(self, error_msg: str):
        """AI 请求出错"""
        if self._current_ai_message:
            self._current_ai_message.set_content(f"❌ {tr('ai.error').replace('{msg}', error_msg)}")
        self._current_ai_message = None
        self.btn_send.setEnabled(True)
        self.btn_stop.setVisible(False)
        self.status_bar.setText(tr("ai.error").replace("{msg}", error_msg[:50]))

    def _stop_generation(self):
        """停止 AI 生成"""
        self.ai_backend.cancel_request()
        self.btn_send.setEnabled(True)
        self.btn_stop.setVisible(False)
        self.status_bar.setText(tr("ai.stopped"))

    def _apply_code(self, code_blocks: list):
        """应用 AI 生成的代码到设计"""
        code = "\n\n".join(code_blocks)
        reply = QMessageBox.question(
            self, tr("ai.apply_confirm.title"),
            tr("ai.apply_confirm.text").replace("{code}", code[:200] + "..."),
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.code_to_apply.emit(code)
            self.status_bar.setText(tr("ai.code_sent"))

    def _on_agent_changed(self, index):
        """Agent type selector changed."""
        agent_key = self._agent_combo.currentData()
        _AGENT_DESCRIPTIONS = {
            "auto": "Auto-routing: orchestrator selects the best agent",
            "design": "Design Agent: chip layout, components, parameters",
            "simulation": "Simulation Agent: HFSS/Q3D, eigenmode, EPR/LOM",
            "optimization": "Optimization Agent: parameter sweeps, surrogate models",
        }
        if agent_key == "auto":
            self._selected_agent_type = None
        else:
            try:
                from GUI.gui_modules.AIAssistant.agents.base_agent import AgentType
                self._selected_agent_type = AgentType(agent_key)
            except Exception:
                self._selected_agent_type = None
        self.status_bar.setText(_AGENT_DESCRIPTIONS.get(agent_key, ""))

    def _toggle_context_panel(self, expanded):
        self._ctx_label.setVisible(expanded)
        if expanded:
            self._refresh_context_label()

    def _refresh_context_label(self):
        ctx = self.context_provider.get_brief_context()
        if ctx:
            self._ctx_label.setText(ctx[:500])
        else:
            self._ctx_label.setText("(no design loaded)")

    def set_design(self, design):
        """设置当前设计对象 and refresh context."""
        self.context_provider.set_design(design)
        if self._ctx_label.isVisible():
            self._refresh_context_label()
        if self._orchestrator:
            ctx_text = self.context_provider.get_brief_context()
            if ctx_text:
                self._orchestrator.broadcast_context("design_context", ctx_text)

    def _import_design_code(self):
        """Import a Python chip design script file.
        User can choose to: (1) send as a chat message for AI analysis,
        (2) directly apply to design, or (3) insert into input box."""
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Chip Design Code",
            "",
            "Python Files (*.py);;JSON Files (*.json);;All Files (*)"
        )
        if not path:
            return

        try:
            with open(path, 'r', encoding='utf-8') as f:
                code = f.read()
        except Exception as e:
            QMessageBox.warning(self, "Import Error", f"Failed to read file:\n{e}")
            return

        fname = os.path.basename(path)
        line_count = code.count('\n') + 1

        # Ask user what to do with the imported code
        msg = QMessageBox(self)
        msg.setWindowTitle("Import Design Code")
        msg.setText(
            f"Imported: {fname}\n"
            f"({len(code)} chars, {line_count} lines)\n\n"
            f"What would you like to do?"
        )
        btn_ask_ai = msg.addButton("Ask AI to Analyze", QMessageBox.ActionRole)
        btn_apply = msg.addButton("Apply to Design", QMessageBox.ActionRole)
        btn_input = msg.addButton("Insert into Input", QMessageBox.ActionRole)
        msg.addButton(QMessageBox.Cancel)
        msg.exec_()

        clicked = msg.clickedButton()
        if clicked == btn_ask_ai:
            # Send as a chat message asking AI to analyze
            prompt = (
                f"Please analyze the following chip design code from `{fname}` "
                f"and explain what it does. If there are improvements or issues, "
                f"please suggest fixes:\n\n```python\n{code}\n```"
            )
            self.input_edit.setPlainText(prompt)
            self._send_message()

        elif clicked == btn_apply:
            # Directly apply as design code
            self.code_to_apply.emit(code)
            # Add a chat note
            note = ChatMessage("user", f"📂 Imported and applied: `{fname}` ({line_count} lines)")
            self.chat_layout.addWidget(note)
            self.status_bar.setText(f"Applied: {fname}")
            self._scroll_to_bottom()

        elif clicked == btn_input:
            # Insert code into input box for user to add instructions
            self.input_edit.setPlainText(
                f"# Imported from: {fname}\n"
                f"```python\n{code}\n```\n\n"
                f"Please help me "
            )
            self.input_edit.moveCursor(QTextCursor.End)

    def _open_config(self):
        """打开配置对话框"""
        dialog = AIConfigDialog(self.ai_backend.config, self)
        if dialog.exec_() == QDialog.Accepted:
            new_config = dialog.get_config()
            self.ai_backend.set_config(new_config)
            if self.ai_backend.is_configured:
                self.status_bar.setText(
                    tr("ai.configured").replace("{backend}", new_config.backend).replace("{model}", new_config.model)
                )
            else:
                self.status_bar.setText(tr("ai.config_incomplete"))

    def _clear_chat(self):
        """清空聊天记录"""
        while self.chat_layout.count():
            item = self.chat_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        self.ai_backend.clear_history()
        self.status_bar.setText(tr("ai.chat_cleared"))

    def _scroll_to_bottom(self):
        """滚动到底部"""
        QApplication.processEvents()
        scrollbar = self.chat_scroll.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def keyPressEvent(self, event):
        """Ctrl+Enter 发送"""
        if event.key() == Qt.Key_Return and event.modifiers() == Qt.ControlModifier:
            self._send_message()
            return
        super().keyPressEvent(event)
