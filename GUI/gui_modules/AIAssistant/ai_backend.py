"""
AI 后端 (AIBackend)
====================

管理与 LLM 的通信，支持多种后端:
    - OpenAI (GPT-4/GPT-3.5)
    - 阿里通义千问 (Qwen)
    - 本地模型 (Ollama/LM Studio)
    - 自定义 API 端点
"""

import json
import logging
from PyQt5.QtCore import QObject, pyqtSignal, QThread

logger = logging.getLogger(__name__)


# =================================================================
# AI 配置
# =================================================================

class AIConfig:
    """AI 后端配置"""
    
    # 预设后端
    OPENAI = "openai"
    QWEN = "qwen"
    OLLAMA = "ollama"
    CUSTOM = "custom"

    def __init__(self):
        self.backend = self.QWEN  # 默认使用通义千问
        self.api_key = ""
        self.api_url = ""
        self.model = ""
        self.temperature = 0.7
        self.max_tokens = 4096
        self.system_prompt = ""

    def to_dict(self) -> dict:
        return {
            "backend": self.backend,
            "api_key": self.api_key,
            "api_url": self.api_url,
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }

    @classmethod
    def openai(cls, api_key: str, model: str = "gpt-4"):
        cfg = cls()
        cfg.backend = cls.OPENAI
        cfg.api_key = api_key
        cfg.api_url = "https://api.openai.com/v1/chat/completions"
        cfg.model = model
        return cfg

    @classmethod
    def qwen(cls, api_key: str, model: str = "qwen-plus"):
        cfg = cls()
        cfg.backend = cls.QWEN
        cfg.api_key = api_key
        cfg.api_url = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
        cfg.model = model
        return cfg

    @classmethod
    def ollama(cls, model: str = "qwen2.5-coder:7b", url: str = "http://localhost:11434"):
        cfg = cls()
        cfg.backend = cls.OLLAMA
        cfg.api_url = f"{url}/api/chat"
        cfg.model = model
        cfg.api_key = ""
        return cfg

    @classmethod
    def custom(cls, api_url: str, api_key: str = "", model: str = ""):
        cfg = cls()
        cfg.backend = cls.CUSTOM
        cfg.api_url = api_url
        cfg.api_key = api_key
        cfg.model = model
        return cfg


# =================================================================
# GJ-QEDA 专用系统提示
# =================================================================

EDAQ_SYSTEM_PROMPT = """你是 GJ-QEDA 量子芯片设计助手，专门帮助用户设计超导量子芯片。

你精通以下 GJ-QEDA Python API:

```python
from api.design import Design
from addict import Dict

design = Design()

# 拓扑设计 (使用 topo_col 和 topo_row 参数)
design.generate_topology(topo_col=3, topo_row=3)
# 生成最近邻边
design.topology.generate_full_edges()

# 生成 Qubits (Transmon, Xmon, Circlemon, TransmonInterdigital 等)
design.generate_qubits_from_topo1(qubits_type="Transmon", chip_name="chip0", dist=2000)

# 根据 qubit 布局自动生成芯片 (推荐方式)
design.generate_chip_from_qubits(chip_name="chip0", dist=4000)

# 也可以手动添加芯片
# design.add_chip(chip_name="chip0", chip_type="RecChip", geometric_ops=Dict({"width": 10000, "height": 10000}))

# 生成耦合线
design.generate_coupling_lines_from_topo_and_qubits1(cpls_type="CouplingLineStraight", chip_name="chip0")

# 生成读出线
design.generate_readout_lines_from_qubits(rdls_type="ReadoutCavity", chip_name="chip0")

# 布线 (控制线路由到芯片边缘)
design.routing()

# 绘制 GDS
design.draw_gds()

# 保存 GDS
design.gds.lib.write_gds(outfile="./output.gds")
design.gds.save_svg(width=1200, path="./output.svg")

# 修改组件参数
ops = design.gds.qubits.options
ops["q0"]["pad_width"] = 500
design.gds.inject_options(ops)
design.gds.qubits.calc_general_ops()
```

支持的 Qubit 类型: Transmon, TransmonSingle, TransmonIBM, TransmonInterdigital, Xmon, XmonIBM, Circlemon, StarQubit
支持的耦合线类型: CouplingLineStraight, CouplingCavity, TunableCoupler
支持的读出线类型: ReadoutArrow, ReadoutCavity, ReadoutLineFinger
支持的芯片类型: RecChip

规则:
1. 生成的代码必须是可直接执行的 Python 代码
2. 使用 GJ-QEDA 的 API，不要使用不存在的方法
3. 参数单位是 μm (微米)
4. 当用户要求修改设计时，只输出需要修改的代码，不重复已有部分
5. 回答时先简要说明设计思路，再给出代码
6. 如果涉及物理参数(频率、电容等)，给出合理的推荐值
"""


# =================================================================
# AI 请求线程
# =================================================================

class AIRequestWorker(QThread):
    """AI 请求后台线程 (避免阻塞 GUI)"""
    
    response_chunk = pyqtSignal(str)    # 流式响应的片段
    response_complete = pyqtSignal(str) # 完整响应
    error = pyqtSignal(str)             # 错误

    def __init__(self, config: AIConfig, messages: list):
        super().__init__()
        self.config = config
        self.messages = messages
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            import requests
        except ImportError:
            self.error.emit("请安装 requests 库: pip install requests")
            return

        try:
            if self.config.backend == AIConfig.OLLAMA:
                self._run_ollama()
            else:
                self._run_openai_compatible()
        except Exception as e:
            if not self._cancelled:
                self.error.emit(f"AI 请求失败: {str(e)}")

    def _run_openai_compatible(self):
        """OpenAI 兼容 API (OpenAI/Qwen/自定义)"""
        import requests

        headers = {
            "Content-Type": "application/json",
        }
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"

        payload = {
            "model": self.config.model,
            "messages": self.messages,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
            "stream": True,
        }

        response = requests.post(
            self.config.api_url,
            headers=headers,
            json=payload,
            stream=True,
            timeout=60,
        )
        response.raise_for_status()

        full_response = ""
        for line in response.iter_lines():
            if self._cancelled:
                break
            if not line:
                continue
            line = line.decode("utf-8")
            if line.startswith("data: "):
                data = line[6:]
                if data.strip() == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                    delta = chunk["choices"][0].get("delta", {})
                    content = delta.get("content", "")
                    if content:
                        full_response += content
                        self.response_chunk.emit(content)
                except (json.JSONDecodeError, KeyError, IndexError):
                    continue

        if not self._cancelled:
            self.response_complete.emit(full_response)

    def _run_ollama(self):
        """Ollama 本地模型"""
        import requests

        payload = {
            "model": self.config.model,
            "messages": self.messages,
            "stream": True,
        }

        response = requests.post(
            self.config.api_url,
            json=payload,
            stream=True,
            timeout=120,
        )
        response.raise_for_status()

        full_response = ""
        for line in response.iter_lines():
            if self._cancelled:
                break
            if not line:
                continue
            try:
                chunk = json.loads(line)
                content = chunk.get("message", {}).get("content", "")
                if content:
                    full_response += content
                    self.response_chunk.emit(content)
                if chunk.get("done"):
                    break
            except json.JSONDecodeError:
                continue

        if not self._cancelled:
            self.response_complete.emit(full_response)


# =================================================================
# AI 后端
# =================================================================

class AIBackend(QObject):
    """
    AI 后端管理器。
    
    信号:
        response_chunk: 流式响应片段
        response_complete: 完整响应
        error: 错误信息
    """
    response_chunk = pyqtSignal(str)
    response_complete = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, config: AIConfig = None):
        super().__init__()
        self.config = config or AIConfig()
        self._conversation_history = []
        self._current_worker = None
        self._init_system_prompt()

    def _init_system_prompt(self):
        """初始化系统提示"""
        self._conversation_history = [{
            "role": "system",
            "content": self.config.system_prompt or EDAQ_SYSTEM_PROMPT,
        }]

    def set_config(self, config: AIConfig):
        """更新配置"""
        self.config = config
        self._init_system_prompt()

    def send_message(self, user_message: str, design_context: str = ""):
        """
        发送消息给 AI。
        
        Input:
            user_message: 用户消息
            design_context: 当前设计上下文 (可选)
        """
        # 如果有设计上下文，附加到用户消息
        if design_context:
            full_message = f"[当前设计状态]\n{design_context}\n\n[用户请求]\n{user_message}"
        else:
            full_message = user_message

        self._conversation_history.append({
            "role": "user",
            "content": full_message,
        })

        # 取消之前的请求
        if self._current_worker and self._current_worker.isRunning():
            self._current_worker.cancel()
            self._current_worker.wait(2000)

        # 启动新请求
        self._current_worker = AIRequestWorker(self.config, self._conversation_history.copy())
        self._current_worker.response_chunk.connect(self.response_chunk.emit)
        self._current_worker.response_complete.connect(self._on_response_complete)
        self._current_worker.error.connect(self.error.emit)
        self._current_worker.start()

    def _on_response_complete(self, response: str):
        """响应完成"""
        self._conversation_history.append({
            "role": "assistant",
            "content": response,
        })
        self.response_complete.emit(response)

    def cancel_request(self):
        """取消当前请求"""
        if self._current_worker and self._current_worker.isRunning():
            self._current_worker.cancel()

    def clear_history(self):
        """清空对话历史"""
        self._init_system_prompt()

    def get_history(self) -> list:
        """获取对话历史"""
        return self._conversation_history[1:]  # 排除系统提示

    @property
    def is_configured(self) -> bool:
        """检查是否已配置"""
        if self.config.backend == AIConfig.OLLAMA:
            return bool(self.config.api_url and self.config.model)
        return bool(self.config.api_key and self.config.api_url)


# =================================================================
# Standalone async helper (used by the multi-agent framework)
# =================================================================

_STANDALONE_BACKEND: "AIBackend | None" = None


async def call_ai_backend(prompt: str, system_prompt: str = "",
                           model: str = "") -> str:
    """
    Convenience async wrapper around AIBackend for use by agents.

    Runs the synchronous HTTP call in a thread executor so the
    caller can ``await`` it from an asyncio context.
    """
    import asyncio
    import concurrent.futures

    global _STANDALONE_BACKEND
    if _STANDALONE_BACKEND is None:
        _STANDALONE_BACKEND = AIBackend()

    backend = _STANDALONE_BACKEND

    if not backend.is_configured:
        return "[AI backend not configured — please set up API key in Settings]"

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    else:
        messages.append({"role": "system", "content": EDAQ_SYSTEM_PROMPT})
    messages.append({"role": "user", "content": prompt})

    def _sync_call():
        try:
            import requests
        except ImportError:
            return "[requests library not installed]"

        cfg = backend.config
        if cfg.backend == AIConfig.OLLAMA:
            payload = {"model": model or cfg.model, "messages": messages, "stream": False}
            resp = requests.post(cfg.api_url, json=payload, timeout=120)
            resp.raise_for_status()
            data = resp.json()
            return data.get("message", {}).get("content", "")
        else:
            headers = {"Content-Type": "application/json"}
            if cfg.api_key:
                headers["Authorization"] = f"Bearer {cfg.api_key}"
            payload = {
                "model": model or cfg.model,
                "messages": messages,
                "temperature": cfg.temperature,
                "max_tokens": cfg.max_tokens,
                "stream": False,
            }
            resp = requests.post(cfg.api_url, headers=headers, json=payload, timeout=60)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

    loop = asyncio.get_event_loop()
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        result = await loop.run_in_executor(pool, _sync_call)
    return result
