# QuantumBrain — LLM 推理适配层（模型无关）

import json
import os
from abc import ABC, abstractmethod
from typing import AsyncIterator, List, Optional

from aetherq.shared.api import ChatMessage, MessageRole


class BaseBrain(ABC):
    @abstractmethod
    async def chat(
        self,
        messages: List[ChatMessage],
        stream: bool = True,
    ) -> AsyncIterator[str]:
        ...


class OllamaBrain(BaseBrain):
    """Ollama 本地推理（零 API 成本，内网可用）"""
    def __init__(self, base_url: str = "http://localhost:11434", model: str = "qwen2.5:7b"):
        self.base_url = base_url.rstrip("/")
        self.model = model

    async def chat(
        self,
        messages: List[ChatMessage],
        stream: bool = True,
    ) -> AsyncIterator[str]:
        import aiohttp
        body = {
            "model": self.model,
            "messages": [{"role": m.role.value, "content": m.content} for m in messages],
            "stream": stream,
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(f"{self.base_url}/api/chat", json=body) as resp:
                if resp.status != 200:
                    yield f"[Brain error: {resp.status}]"
                    return
                if stream:
                    async for line in resp.content:
                        if line:
                            try:
                                obj = json.loads(line)
                                if "message" in obj and "content" in obj["message"]:
                                    yield obj["message"]["content"]
                                if obj.get("done"):
                                    break
                            except json.JSONDecodeError:
                                continue
                else:
                    data = await resp.json()
                    if "message" in data and "content" in data["message"]:
                        yield data["message"]["content"]


def get_brain():
    from aetherq import config
    provider = config.LLM_PROVIDER.lower()
    if provider == "ollama":
        return OllamaBrain(base_url=config.LLM_API_BASE, model=config.LLM_MODEL)
    # 可扩展：openai, qwen, deepseek
    return OllamaBrain(base_url=config.LLM_API_BASE, model=config.LLM_MODEL)
