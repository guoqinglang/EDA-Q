# -*- coding: utf-8 -*-
"""
AgentOrchestrator — Routes tasks to specialised agents and coordinates results.
"""

import asyncio
import logging
from typing import Dict, List, Optional, Callable

from GUI.gui_modules.AIAssistant.agents.base_agent import (
    AgentType, AgentMessage, BaseAgent,
)

logger = logging.getLogger(__name__)


class AgentOrchestrator:
    """
    Central coordinator for all AI agents.

    Responsibilities:
        - Register agents
        - Route user requests to the best agent based on intent
        - Decompose complex tasks into sub-tasks
        - Assemble final responses
    """

    # Keyword-based intent detection (simple heuristic before LLM routing)
    _INTENT_KEYWORDS = {
        AgentType.DESIGN: [
            "design", "chip", "qubit", "transmon", "layout", "coupler",
            "resonator", "readout", "control line", "launchpad", "generate",
            "create", "add", "place", "设计", "芯片", "比特", "布局",
            "耦合", "谐振", "生成", "创建", "添加",
        ],
        AgentType.SIMULATION: [
            "simulate", "simulation", "frequency", "eigenmode", "capacitance",
            "epr", "lom", "hfss", "q3d", "仿真", "频率", "本征",
            "电容", "分析",
        ],
        AgentType.OPTIMIZATION: [
            "optimize", "optimise", "sweep", "parameter", "improve",
            "surrogate", "bayesian", "tune", "优化", "扫描", "调参",
            "改进",
        ],
    }

    def __init__(self):
        self._agents: Dict[AgentType, BaseAgent] = {}
        self._on_response: Optional[Callable] = None

    # ── registration ─────────────────────────────────────────

    def register_agent(self, agent: BaseAgent):
        self._agents[agent.agent_type] = agent
        logger.info("Registered agent: %s (%s)", agent.agent_id, agent.agent_type.value)

    def get_agent(self, agent_type: AgentType) -> Optional[BaseAgent]:
        return self._agents.get(agent_type)

    def set_response_callback(self, callback: Callable):
        """Set a callback(AgentMessage) invoked when a response is ready."""
        self._on_response = callback

    # ── task execution ───────────────────────────────────────

    async def execute_task(self, user_message: str,
                           agent_type: Optional[AgentType] = None,
                           context: Optional[Dict] = None) -> AgentMessage:
        """
        Main entry point: route *user_message* to the best agent.

        If *agent_type* is given, skip intent detection.
        """
        if agent_type is None:
            agent_type = self._detect_intent(user_message)

        agent = self._agents.get(agent_type)
        if agent is None:
            # Fallback: try design agent
            agent = self._agents.get(AgentType.DESIGN)
        if agent is None:
            return AgentMessage(
                sender="orchestrator",
                content="No suitable agent available. Please check agent configuration.",
            )

        # Update agent context
        if context:
            for k, v in context.items():
                agent.set_context(k, v)

        msg = AgentMessage(
            sender="user",
            receiver=agent.agent_id,
            agent_type=agent_type,
            content=user_message,
        )

        logger.info("Routing to %s agent: %.60s...", agent_type.value, user_message)
        response = await agent.process_task(msg)

        if self._on_response:
            self._on_response(response)

        return response

    def execute_task_sync(self, user_message: str,
                          agent_type: Optional[AgentType] = None,
                          context: Optional[Dict] = None) -> AgentMessage:
        """Synchronous wrapper around execute_task for Qt integration."""
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(
                self.execute_task(user_message, agent_type, context)
            )
        finally:
            loop.close()

    # ── task decomposition (for future multi-step) ───────────

    async def _plan_task(self, user_message: str) -> List[Dict]:
        """
        Decompose a complex user request into ordered sub-tasks.
        Returns a list of dicts: [{"agent_type": ..., "prompt": ...}, ...]
        """
        # Simple single-agent routing for now
        intent = self._detect_intent(user_message)
        return [{"agent_type": intent, "prompt": user_message}]

    # ── intent detection ─────────────────────────────────────

    def _detect_intent(self, text: str) -> AgentType:
        """Keyword-based intent detection.  Returns best-matching AgentType."""
        text_lower = text.lower()
        scores = {}
        for atype, keywords in self._INTENT_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in text_lower)
            scores[atype] = score

        best = max(scores, key=scores.get) if scores else AgentType.DESIGN
        if scores.get(best, 0) == 0:
            best = AgentType.DESIGN  # default

        return best

    # ── context helpers ──────────────────────────────────────

    def broadcast_context(self, key: str, value):
        """Push a context update to all registered agents."""
        for agent in self._agents.values():
            agent.set_context(key, value)
