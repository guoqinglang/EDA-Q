# 协调者：路由到最合适的 Agent，并调用 Brain + Hands

from typing import AsyncIterator, List, Optional

from aetherq.shared.api import ChatMessage, MessageRole
from aetherq.server import brain, hands, memory, skills_loader
from aetherq.agents.base import BaseAgent
from aetherq.agents.designer import DesignerAgent


class Orchestrator(BaseAgent):
    name = "orchestrator"
    role = "协调者"

    def __init__(self):
        self._brain = brain.get_brain()
        self._agents: List[BaseAgent] = [DesignerAgent()]

    def _route_agent(self, last_message: str) -> BaseAgent:
        """简单路由：含设计/芯片/transmon 等关键词 -> Designer，否则用 Brain 直接回复"""
        t = last_message.lower()
        if any(k in t for k in ("设计", "芯片", "transmon", "量子比特", "版图", "qeda")):
            return self._agents[0]
        return None  # 无专门 Agent 时由 Brain 直接回复

    async def respond(
        self,
        messages: List[ChatMessage],
        context: Optional[dict] = None,
    ) -> AsyncIterator[str]:
        project_id = (context or {}).get("project_id")
        last_user = next((m.content for m in reversed(messages) if m.role == MessageRole.USER), "")
        agent = self._route_agent(last_user)

        if agent:
            async for chunk in agent.respond(messages, context):
                yield chunk
            return

        # 系统提示 + 项目记忆
        sys_parts = [
            "You are AetherQ, an AI assistant for quantum science and chip design. "
            "Answer concisely in the user's language (Chinese or English)."
        ]
        mem = memory.read_memory(project_id)
        if mem:
            sys_parts.append(f"Current project memory:\n{mem[:2000]}")
        system_msg = ChatMessage(role=MessageRole.SYSTEM, content="\n".join(sys_parts))
        full = [system_msg] + messages

        async for chunk in self._brain.chat(full, stream=True):
            yield chunk
