# -*- coding: utf-8 -*-
"""
ANSYS Simulation Engine
========================
Wraps PyAEDT to drive HFSS eigenmode, driven-modal, and Q3D
capacitance simulations.  Falls back gracefully when ANSYS is not
available (returns mock results for development/testing).
"""

import logging
from typing import Dict, Any, Optional

from integration.simulation.config import SimulationConfig, SimulationType

logger = logging.getLogger(__name__)

# Try importing PyAEDT
_PYAEDT_AVAILABLE = False
try:
    import pyaedt
    _PYAEDT_AVAILABLE = True
except ImportError:
    logger.info("PyAEDT not available — simulation engine will use mock mode")


class ANSYSSimulationEngine:
    """
    Interface to ANSYS HFSS / Q3D via PyAEDT.

    If PyAEDT is not installed the engine operates in *mock mode*,
    returning placeholder results so that the rest of the UI can
    be developed and tested without an ANSYS licence.
    """

    def __init__(self):
        self._connected = False
        self._hfss = None
        self._q3d = None

    @property
    def is_available(self) -> bool:
        return _PYAEDT_AVAILABLE

    # ── connection ───────────────────────────────────────────

    def connect(self, project_path: str = "", non_graphical: bool = True) -> bool:
        """Connect to ANSYS Desktop (or start headless)."""
        if not _PYAEDT_AVAILABLE:
            logger.warning("PyAEDT not installed — running in mock mode")
            self._connected = False
            return False
        try:
            self._hfss = pyaedt.Hfss(
                projectname=project_path or "GJ_QEDA_Sim",
                non_graphical=non_graphical,
            )
            self._connected = True
            logger.info("Connected to ANSYS HFSS")
            return True
        except Exception as exc:
            logger.error("Failed to connect to ANSYS: %s", exc)
            self._connected = False
            return False

    def disconnect(self):
        if self._hfss:
            try:
                self._hfss.close_project()
                self._hfss.release_desktop()
            except Exception:
                pass
            self._hfss = None
        self._connected = False

    # ── build model ──────────────────────────────────────────

    def build_model(self, gds_path: str, config: SimulationConfig) -> bool:
        """Import GDS geometry and set up materials + substrate."""
        if not self._connected:
            logger.info("Mock: build_model(%s)", gds_path)
            return True
        try:
            self._hfss.import_gds(gds_path)
            # Set substrate
            self._hfss.modeler.create_box(
                [0, 0, -config.substrate_thickness],
                [10, 10, config.substrate_thickness],
                name="substrate",
                matname=config.substrate_material,
            )
            return True
        except Exception as exc:
            logger.error("build_model failed: %s", exc)
            return False

    # ── eigenmode ────────────────────────────────────────────

    def setup_eigenmode_analysis(self, config: SimulationConfig) -> bool:
        if not self._connected:
            logger.info("Mock: setup_eigenmode_analysis")
            return True
        try:
            setup = self._hfss.create_setup("EigenSetup")
            setup.props["MinimumFrequency"] = f"{config.freq_min}GHz"
            setup.props["NumModes"] = config.n_modes
            setup.props["MaxDeltaFreq"] = config.convergence_delta
            setup.props["MaximumPasses"] = config.mesh_refinement_cycles + 3
            setup.props["MinimumConvergedPasses"] = config.min_converged_passes
            return True
        except Exception as exc:
            logger.error("setup_eigenmode failed: %s", exc)
            return False

    # ── driven modal ─────────────────────────────────────────

    def setup_driven_modal_analysis(self, config: SimulationConfig) -> bool:
        if not self._connected:
            logger.info("Mock: setup_driven_modal_analysis")
            return True
        try:
            setup = self._hfss.create_setup("DrivenSetup")
            sweep = setup.create_frequency_sweep(
                "Sweep1",
                freqstart=f"{config.freq_min}GHz",
                freqstop=f"{config.freq_max}GHz",
                num_of_freq_points=config.freq_points,
            )
            return True
        except Exception as exc:
            logger.error("setup_driven_modal failed: %s", exc)
            return False

    # ── run ──────────────────────────────────────────────────

    def run_simulation(self, config: SimulationConfig) -> Dict[str, Any]:
        """Run the configured simulation and return results dict."""
        if not self._connected:
            return self._mock_results(config)
        try:
            self._hfss.analyze_nominal()
            if config.sim_type == SimulationType.EIGENMODE:
                return self._extract_eigenmode_results()
            elif config.sim_type == SimulationType.DRIVEN_MODAL:
                return self._extract_sparam_results()
            else:
                return {"status": "completed", "data": {}}
        except Exception as exc:
            logger.error("Simulation run failed: %s", exc)
            return {"status": "error", "error": str(exc)}

    # ── result extraction ────────────────────────────────────

    def _extract_eigenmode_results(self) -> Dict[str, Any]:
        try:
            data = self._hfss.post.get_solution_data("Freq")
            freqs = data.data_real() if data else []
            return {"status": "completed", "frequencies_ghz": freqs}
        except Exception:
            return {"status": "completed", "frequencies_ghz": []}

    def _extract_sparam_results(self) -> Dict[str, Any]:
        try:
            data = self._hfss.post.get_solution_data("S(1,1)")
            return {"status": "completed", "s11": data.data_real() if data else []}
        except Exception:
            return {"status": "completed", "s11": []}

    # ── mock results ─────────────────────────────────────────

    @staticmethod
    def _mock_results(config: SimulationConfig) -> Dict[str, Any]:
        """Return physically plausible placeholder results for development."""
        import random
        if config.sim_type == SimulationType.EIGENMODE:
            base_freq = random.uniform(4.8, 5.2)
            freqs = sorted([
                round(base_freq + i * random.uniform(0.3, 0.6), 4)
                for i in range(config.n_modes)
            ])
            freqs = [f for f in freqs if config.freq_min <= f <= config.freq_max] or freqs
            q_factors = [round(random.uniform(5e4, 5e5), 0) for _ in freqs]
            kappas_khz = [round(f_ghz * 1e6 / q, 1) for f_ghz, q in zip(freqs, q_factors)]
            return {
                "status": "completed_mock",
                "frequencies_ghz": freqs,
                "quality_factors": q_factors,
                "kappa_khz": kappas_khz,
                "anharmonicity_mhz": [round(random.uniform(-340, -200), 1) for _ in freqs],
            }
        elif config.sim_type == SimulationType.DRIVEN_MODAL:
            n_pts = min(config.freq_points, 50)
            f_step = (config.freq_max - config.freq_min) / max(n_pts - 1, 1)
            freq_axis = [round(config.freq_min + i * f_step, 4) for i in range(n_pts)]
            res_freq = round(random.uniform(5.0, 7.5), 3)
            s11_db = []
            for f in freq_axis:
                lorentzian = -25 / (1 + ((f - res_freq) / 0.05) ** 2)
                s11_db.append(round(lorentzian + random.uniform(-0.5, 0.5), 2))
            return {
                "status": "completed_mock",
                "freq_ghz": freq_axis,
                "s11_db": s11_db,
                "s11_min_db": round(min(s11_db), 1),
                "resonance_ghz": res_freq,
            }
        elif config.sim_type == SimulationType.CAPACITANCE:
            n = 4
            diag = [round(random.uniform(60, 120), 2) for _ in range(n)]
            matrix = [[0.0] * n for _ in range(n)]
            for i in range(n):
                matrix[i][i] = diag[i]
                for j in range(i + 1, n):
                    coupling = round(random.uniform(-15, -2), 2)
                    matrix[i][j] = coupling
                    matrix[j][i] = coupling
            return {"status": "completed_mock", "capacitance_matrix_fF": matrix}
        elif config.sim_type in (SimulationType.EPR, SimulationType.LOM):
            return {
                "status": "completed_mock",
                "participation_ratios": {f"mode_{i}": round(random.uniform(0.01, 0.5), 4)
                                          for i in range(min(config.n_modes, 4))},
                "estimated_t1_us": round(random.uniform(50, 300), 1),
            }
        return {"status": "completed_mock"}
