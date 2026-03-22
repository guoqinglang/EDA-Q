# -*- coding: utf-8 -*-
"""
BaseAgent — Abstract base for all specialised AI agents.
"""

import asyncio
import logging
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class AgentType(Enum):
    DESIGN = "design"
    SIMULATION = "simulation"
    OPTIMIZATION = "optimization"
    RESEARCH = "research"
    ORCHESTRATOR = "orchestrator"


@dataclass
class AgentMessage:
    """Message exchanged between agents or between agent and user."""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    sender: str = ""           # agent id or "user"
    receiver: str = ""         # agent id or "user"
    agent_type: Optional[AgentType] = None
    content: str = ""
    data: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


class BaseAgent(ABC):
    """
    Abstract base for all GJ-QEDA AI agents.

    Subclasses must implement:
        process_task(message) → AgentMessage
    """

    def __init__(self, agent_type: AgentType, agent_id: str = ""):
        self.agent_type = agent_type
        self.agent_id = agent_id or f"{agent_type.value}_{uuid.uuid4().hex[:6]}"
        self._inbox: asyncio.Queue = asyncio.Queue()
        self._history: List[AgentMessage] = []
        self._context: Dict[str, Any] = {}

    # ── abstract ─────────────────────────────────────────────

    @abstractmethod
    async def process_task(self, message: AgentMessage) -> AgentMessage:
        """Process a task message and return a response message."""
        ...

    # ── messaging ────────────────────────────────────────────

    async def send_message(self, message: AgentMessage):
        """Enqueue a message for this agent."""
        await self._inbox.put(message)

    async def receive_message(self) -> AgentMessage:
        """Wait for and return the next message."""
        return await self._inbox.get()

    # ── context ──────────────────────────────────────────────

    def set_context(self, key: str, value: Any):
        self._context[key] = value

    def get_context(self, key: str, default: Any = None) -> Any:
        return self._context.get(key, default)

    def update_design_context(self, design_info: Dict[str, Any]):
        """Update the shared design context (qubit count, parameters, etc.)."""
        self._context["design"] = design_info

    # ── history ──────────────────────────────────────────────

    @property
    def history(self) -> List[AgentMessage]:
        return list(self._history)

    def _record(self, msg: AgentMessage):
        self._history.append(msg)
        # Keep last 50 messages
        if len(self._history) > 50:
            self._history = self._history[-50:]

    # ── LLM helper ───────────────────────────────────────────

    async def _call_llm(self, prompt: str, system: str = "",
                        model: str = "") -> str:
        """
        Call the configured LLM backend.
        Subclasses can override for custom model routing.
        Default implementation tries the AIPanel's backend.
        """
        try:
            from GUI.gui_modules.AIAssistant.ai_backend import call_ai_backend
            response = await call_ai_backend(prompt, system_prompt=system, model=model)
            return response
        except Exception as exc:
            logger.error("LLM call failed: %s", exc)
            return f"[LLM Error] {exc}"
