# -*- coding: utf-8 -*-
"""
OptimizationAgent — AI agent specialised for design parameter optimisation.
Capabilities:
    - Suggest parameter sweep ranges
    - Build/query surrogate models (GP, NN)
    - Run Bayesian optimisation loops
    - Report Pareto-optimal trade-offs
"""

import logging
from typing import Dict, List

from GUI.gui_modules.AIAssistant.agents.base_agent import (
    AgentType, AgentMessage, BaseAgent,
)

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are a quantum chip parameter optimisation expert for GJ-QEDA.

Your capabilities:
1. **Sweep Planning**: Suggest which parameters to sweep, their ranges,
   and the objective function (e.g. maximise coherence, minimise crosstalk)
2. **Surrogate Models**: Explain when to use Gaussian Process (GP) vs
   Neural Network (NN) surrogates; predict performance from parameters
3. **Bayesian Optimisation**: Guide iterative experiments (suggest next
   sample point, interpret Expected Improvement / acquisition function)
4. **Trade-off Analysis**: Present Pareto fronts for multi-objective
   problems (frequency vs anharmonicity vs T1)

Output structured suggestions with parameter names, ranges, and rationale.
"""


class OptimizationAgent(BaseAgent):
    """AI agent for design optimisation tasks."""

    def __init__(self):
        super().__init__(AgentType.OPTIMIZATION, "optimization_agent")

    async def process_task(self, message: AgentMessage) -> AgentMessage:
        self._record(message)

        user_text = message.content
        intent = self._classify_sub_intent(user_text)

        if intent == "sweep":
            response_text = await self._plan_sweep(user_text)
        elif intent == "surrogate":
            response_text = await self._surrogate_advice(user_text)
        elif intent == "pareto":
            response_text = await self._pareto_analysis(user_text)
        else:
            response_text = await self._general_optimize(user_text)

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
        if any(w in t for w in ["sweep", "scan", "扫描", "扫参"]):
            return "sweep"
        if any(w in t for w in ["surrogate", "model", "代理模型", "拟合"]):
            return "surrogate"
        if any(w in t for w in ["pareto", "trade-off", "tradeoff", "帕累托", "权衡"]):
            return "pareto"
        return "general"

    async def _plan_sweep(self, user_text: str) -> str:
        design_ctx = self.get_context("design", "(none)")
        prompt = (
            f"User request:\n{user_text}\n\n"
            f"Design context:\n{design_ctx}\n\n"
            "Plan a parameter sweep: list parameters, ranges, step sizes, "
            "objective function, and estimated simulation count."
        )
        return await self._call_llm(prompt, system=_SYSTEM_PROMPT)

    async def _surrogate_advice(self, user_text: str) -> str:
        prompt = (
            f"User request:\n{user_text}\n\n"
            "Advise on building a surrogate model for design optimisation."
        )
        return await self._call_llm(prompt, system=_SYSTEM_PROMPT)

    async def _pareto_analysis(self, user_text: str) -> str:
        prompt = (
            f"User request:\n{user_text}\n\n"
            "Perform Pareto trade-off analysis and suggest optimal design points."
        )
        return await self._call_llm(prompt, system=_SYSTEM_PROMPT)

    async def _general_optimize(self, user_text: str) -> str:
        design_ctx = self.get_context("design", "(none)")
        prompt = (
            f"User request:\n{user_text}\n\n"
            f"Design context:\n{design_ctx}\n\n"
            "Provide optimisation recommendations for this design."
        )
        return await self._call_llm(prompt, system=_SYSTEM_PROMPT)
