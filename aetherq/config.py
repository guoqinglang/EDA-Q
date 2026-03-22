# AetherQ 配置
# 设计文档：Gateway port 18789，YAML 配置

import os
from pathlib import Path
from typing import Optional

# 默认数据目录（OpenClaw 风格：本地优先）
DEFAULT_ROOT = Path(os.environ.get("AETHERQ_ROOT", Path.home() / ".aetherq"))
MEMORY_DIR = DEFAULT_ROOT / "memory"
PROJECTS_DIR = MEMORY_DIR / "projects"
SKILLS_DIR = DEFAULT_ROOT / "skills"

# Gateway
GATEWAY_HOST = os.environ.get("AETHERQ_GATEWAY_HOST", "0.0.0.0")
GATEWAY_PORT = int(os.environ.get("AETHERQ_GATEWAY_PORT", "18789"))
GATEWAY_WS_PATH = "/ws"

# LLM（模型无关，可切换）
LLM_PROVIDER = os.environ.get("AETHERQ_LLM_PROVIDER", "ollama")  # ollama | openai | qwen | deepseek
LLM_MODEL = os.environ.get("AETHERQ_LLM_MODEL", "qwen2.5:7b")
LLM_API_BASE = os.environ.get("AETHERQ_LLM_API_BASE", "http://localhost:11434")  # Ollama default
LLM_API_KEY = os.environ.get("AETHERQ_LLM_API_KEY", "")

# Heartbeat
HEARTBEAT_INTERVAL_MINUTES = int(os.environ.get("AETHERQ_HEARTBEAT_INTERVAL", "30"))


def ensure_dirs() -> None:
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    SKILLS_DIR.mkdir(parents=True, exist_ok=True)
