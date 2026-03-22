# -*- coding: utf-8 -*-
"""
DesignAgent — AI agent specialised for quantum chip design tasks.
Capabilities:
    - Understand design requirements from natural language
    - Recommend components and parameters
    - Generate design code
    - Review designs for common issues
"""

import logging
from typing import Dict, List, Optional

from GUI.gui_modules.AIAssistant.agents.base_agent import (
    AgentType, AgentMessage, BaseAgent,
)

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are a quantum chip design expert AI assistant for the GJ-QEDA platform.

Your capabilities:
1. **Understand Requirements**: Parse natural-language chip design descriptions
   (e.g. "3x3 Transmon grid with 50 Ohm CPW readout")
2. **Recommend Components**: Suggest suitable qubit types, coupler styles,
   readout topologies, and control-line geometries
3. **Predict Parameters**: Estimate sensible initial values for qubit
   frequencies, coupling strengths, line impedances, and pad sizes
4. **Generate Code**: Produce executable GJ-QEDA Python scripts that call
   `design.gds.qubits.add(...)`, `design.gds.couplers.add(...)`, etc.
5. **Review Designs**: Identify potential issues (crosstalk, frequency
   collisions, routing congestion) in an existing design

Always output valid Python code blocks when producing design scripts.
Use the EDA-Q API (from api.design import Design).
"""


class DesignAgent(BaseAgent):
    """AI agent for chip design tasks."""

    def __init__(self):
        super().__init__(AgentType.DESIGN, "design_agent")

    async def process_task(self, message: AgentMessage) -> AgentMessage:
        self._record(message)

        user_text = message.content
        intent = self._classify_sub_intent(user_text)

        if intent == "recommend":
            response_text = await self._recommend_components(user_text)
        elif intent == "review":
            response_text = await self._review_design(user_text)
        elif intent == "predict":
            response_text = await self._predict_parameters(user_text)
        else:
            # Default: understand + generate code
            response_text = await self._understand_and_generate(user_text)

        resp = AgentMessage(
            sender=self.agent_id,
            receiver=message.sender,
            agent_type=self.agent_type,
            content=response_text,
            data={"intent": intent},
        )
        self._record(resp)
        return resp

    # ── sub-intent classification ────────────────────────────

    @staticmethod
    def _classify_sub_intent(text: str) -> str:
        t = text.lower()
        if any(w in t for w in ["recommend", "suggest", "推荐", "建议"]):
            return "recommend"
        if any(w in t for w in ["review", "check", "审查", "检查"]):
            return "review"
        if any(w in t for w in ["predict", "estimate", "预测", "估算"]):
            return "predict"
        return "generate"

    # ── capability methods ───────────────────────────────────

    async def _understand_and_generate(self, user_text: str) -> str:
        design_ctx = self._format_design_context()
        prompt = (
            f"User request:\n{user_text}\n\n"
            f"Current design context:\n{design_ctx}\n\n"
            "Please generate a complete GJ-QEDA design script."
        )
        return await self._call_llm(prompt, system=_SYSTEM_PROMPT)

    async def _recommend_components(self, user_text: str) -> str:
        prompt = (
            f"User request:\n{user_text}\n\n"
            "Recommend specific component types and parameters for this design. "
            "Include qubit type, coupler style, readout resonator topology, "
            "and control line geometry. Explain your choices."
        )
        return await self._call_llm(prompt, system=_SYSTEM_PROMPT)

    async def _predict_parameters(self, user_text: str) -> str:
        prompt = (
            f"User request:\n{user_text}\n\n"
            "Predict/estimate suitable initial parameter values for the described "
            "quantum chip design. Include qubit frequencies, anharmonicities, "
            "coupling strengths, line impedances, and resonator frequencies."
        )
        return await self._call_llm(prompt, system=_SYSTEM_PROMPT)

    async def _review_design(self, user_text: str) -> str:
        design_ctx = self._format_design_context()
        prompt = (
            f"Review request:\n{user_text}\n\n"
            f"Current design:\n{design_ctx}\n\n"
            "Identify potential issues: frequency collisions, crosstalk, "
            "routing congestion, missing components, or parameter out-of-range."
        )
        return await self._call_llm(prompt, system=_SYSTEM_PROMPT)

    # ── helpers ──────────────────────────────────────────────

    def _format_design_context(self) -> str:
        ctx = self.get_context("design")
        if not ctx:
            return "(No active design)"
        lines = []
        for k, v in ctx.items():
            lines.append(f"  {k}: {v}")
        return "\n".join(lines) or "(empty)"
