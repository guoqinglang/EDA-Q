# -*- coding: utf-8 -*-
"""
Quantum Analysis Wrappers
==========================
EPR and LOM quantization analysis using Qiskit Metal's analysis APIs.
Falls back gracefully when qiskit-metal is not installed.
"""

import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

_QISKIT_METAL_AVAILABLE = False
try:
    from qiskit_metal.analyses.quantization import EPRanalysis, LOManalysis
    _QISKIT_METAL_AVAILABLE = True
except ImportError:
    logger.info("qiskit-metal analysis not available — using mock quantization")


class EPRAnalysis:
    """
    Energy Participation Ratio analysis.
    Wraps qiskit_metal.analyses.quantization.EPRanalysis when available.
    """

    def __init__(self):
        self._epr = None

    @property
    def is_available(self) -> bool:
        return _QISKIT_METAL_AVAILABLE

    def setup(self, metal_design, hfss_project: str = "") -> bool:
        """Initialise the EPR analysis with a Qiskit Metal design."""
        if not _QISKIT_METAL_AVAILABLE:
            logger.info("Mock EPR setup")
            return True
        try:
            self._epr = EPRanalysis(metal_design, "hfss")
            if hfss_project:
                self._epr.sim.renderer.options.project_path = hfss_project
            return True
        except Exception as exc:
            logger.error("EPR setup failed: %s", exc)
            return False

    def run(self, n_modes: int = 4) -> Dict[str, Any]:
        """Run EPR analysis and return results."""
        if not _QISKIT_METAL_AVAILABLE or self._epr is None:
            return self._mock_results(n_modes)
        try:
            self._epr.sim.run()
            self._epr.run_epr()
            return {
                "status": "completed",
                "frequencies_ghz": list(self._epr.get_frequencies().values()),
                "anharmonicities_mhz": list(self._epr.get_anharmonicities().values()),
                "chi_matrix_mhz": self._epr.get_chi_matrix().tolist()
                    if hasattr(self._epr, 'get_chi_matrix') else [],
            }
        except Exception as exc:
            logger.error("EPR run failed: %s", exc)
            return {"status": "error", "error": str(exc)}

    @staticmethod
    def _mock_results(n_modes: int) -> Dict[str, Any]:
        import random
        return {
            "status": "completed_mock",
            "frequencies_ghz": [round(4.5 + i * 0.5 + random.uniform(-0.1, 0.1), 4)
                                for i in range(n_modes)],
            "anharmonicities_mhz": [round(-200 + random.uniform(-20, 20), 1)
                                     for _ in range(n_modes)],
        }


class LOMAnalysis:
    """
    Lumped Oscillator Model analysis.
    Wraps qiskit_metal.analyses.quantization.LOManalysis when available.
    """

    def __init__(self):
        self._lom = None

    @property
    def is_available(self) -> bool:
        return _QISKIT_METAL_AVAILABLE

    def setup(self, metal_design) -> bool:
        if not _QISKIT_METAL_AVAILABLE:
            logger.info("Mock LOM setup")
            return True
        try:
            self._lom = LOManalysis(metal_design, "q3d")
            return True
        except Exception as exc:
            logger.error("LOM setup failed: %s", exc)
            return False

    def run(self, n_qubits: int = 1) -> Dict[str, Any]:
        if not _QISKIT_METAL_AVAILABLE or self._lom is None:
            return self._mock_results(n_qubits)
        try:
            self._lom.sim.run()
            self._lom.run_lom()
            return {
                "status": "completed",
                "capacitance_matrix": self._lom.get_cap_matrix().tolist()
                    if hasattr(self._lom, 'get_cap_matrix') else [],
            }
        except Exception as exc:
            logger.error("LOM run failed: %s", exc)
            return {"status": "error", "error": str(exc)}

    @staticmethod
    def _mock_results(n_qubits: int) -> Dict[str, Any]:
        import random
        n = max(1, n_qubits)
        matrix = [[round(random.uniform(-5, 80), 2) for _ in range(n)] for _ in range(n)]
        return {
            "status": "completed_mock",
            "capacitance_matrix_fF": matrix,
            "qubit_frequencies_ghz": [round(5.0 + random.uniform(-0.3, 0.3), 3)
                                       for _ in range(n)],
        }
