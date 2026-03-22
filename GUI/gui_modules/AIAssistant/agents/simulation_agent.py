# -*- coding: utf-8 -*-
"""
SimulationAgent — AI agent specialised for simulation tasks.
Capabilities:
    - Recommend simulation configurations
    - Interpret simulation results
    - Suggest next-step simulations
"""

import logging
from typing import Dict

from GUI.gui_modules.AIAssistant.agents.base_agent import (
    AgentType, AgentMessage, BaseAgent,
)

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are a quantum chip simulation expert for GJ-QEDA.

Your capabilities:
1. **Recommend Configs**: Suggest ANSYS HFSS/Q3D simulation settings
   (mesh size, frequency range, boundary conditions) based on the chip design
2. **Interpret Results**: Explain eigenmode frequencies, S-parameters,
   capacitance matrices, EPR participation ratios, and loss budgets
3. **Suggest Next Steps**: After a simulation run, recommend follow-up
   analyses (e.g. convergence check, parameter sweep, different mesh)

You output structured JSON when recommending configs and natural language
when interpreting results.
"""


class SimulationAgent(BaseAgent):
    """AI agent for simulation tasks."""

    def __init__(self):
        super().__init__(AgentType.SIMULATION, "simulation_agent")

    async def process_task(self, message: AgentMessage) -> AgentMessage:
        self._record(message)

        user_text = message.content
        intent = self._classify_sub_intent(user_text)

        if intent == "interpret":
            response_text = await self._interpret_results(user_text)
        elif intent == "next_step":
            response_text = await self._suggest_next(user_text)
        else:
            response_text = await self._recommend_config(user_text)

        resp = AgentMessage(
            sender=self.agent_id,
            receiver=message.sender,
            agent_type=self.agent_type,
            content=response_text,
            data={"intent": intent},
        )
        self._record(resp)
        return resp

    @staticmethod
    def _classify_sub_intent(text: str) -> str:
        t = text.lower()
        if any(w in t for w in ["interpret", "explain", "result", "解释", "结果"]):
            return "interpret"
        if any(w in t for w in ["next", "follow", "下一步", "后续"]):
            return "next_step"
        return "recommend"

    async def _recommend_config(self, user_text: str) -> str:
        design_ctx = self.get_context("design", "(none)")
        prompt = (
            f"User request:\n{user_text}\n\n"
            f"Design context:\n{design_ctx}\n\n"
            "Recommend a complete simulation configuration for ANSYS HFSS "
            "including: simulation type, mesh refinement, frequency range, "
            "boundary conditions, and convergence criteria."
        )
        return await self._call_llm(prompt, system=_SYSTEM_PROMPT)

    async def _interpret_results(self, user_text: str) -> str:
        sim_results = self.get_context("simulation_results", "(no results)")
        prompt = (
            f"User request:\n{user_text}\n\n"
            f"Simulation results:\n{sim_results}\n\n"
            "Interpret these results and highlight key findings."
        )
        return await self._call_llm(prompt, system=_SYSTEM_PROMPT)

    async def _suggest_next(self, user_text: str) -> str:
        prompt = (
            f"User request:\n{user_text}\n\n"
            "Based on the current simulation, suggest next steps."
        )
        return await self._call_llm(prompt, system=_SYSTEM_PROMPT)
