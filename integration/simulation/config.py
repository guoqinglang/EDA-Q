# -*- coding: utf-8 -*-
"""
Simulation Configuration
=========================
Defines simulation types, config dataclasses, and preset templates.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Any, Optional, List


class SimulationType(Enum):
    EIGENMODE = "eigenmode"
    DRIVEN_MODAL = "driven_modal"
    CAPACITANCE = "capacitance"
    EPR = "epr"
    LOM = "lom"


@dataclass
class SimulationConfig:
    """Complete configuration for a single simulation run."""
    sim_type: SimulationType = SimulationType.EIGENMODE
    name: str = ""

    # Geometry / mesh
    mesh_max_length: float = 0.1    # mm
    mesh_refinement_cycles: int = 3
    adaptive_frequency: float = 5.0  # GHz

    # Frequency range
    freq_min: float = 1.0           # GHz
    freq_max: float = 12.0          # GHz
    freq_points: int = 201

    # Eigenmode specific
    n_modes: int = 6
    min_converged_passes: int = 3
    convergence_delta: float = 0.01

    # Boundary conditions
    radiation_boundary: bool = True
    pec_ground_plane: bool = True

    # Substrate
    substrate_material: str = "silicon"
    substrate_thickness: float = 0.5  # mm
    substrate_permittivity: float = 11.45

    # Extra solver settings (free-form)
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = {
            "sim_type": self.sim_type.value,
            "name": self.name,
            "mesh_max_length": self.mesh_max_length,
            "mesh_refinement_cycles": self.mesh_refinement_cycles,
            "n_modes": self.n_modes,
            "freq_min": self.freq_min,
            "freq_max": self.freq_max,
            "freq_points": self.freq_points,
            "convergence_delta": self.convergence_delta,
            "substrate_material": self.substrate_material,
            "substrate_thickness": self.substrate_thickness,
        }
        d.update(self.extra)
        return d


# ── Preset templates ─────────────────────────────────────────

EIGENMODE_STANDARD = SimulationConfig(
    sim_type=SimulationType.EIGENMODE,
    name="eigenmode_standard",
    n_modes=6,
    mesh_refinement_cycles=3,
    convergence_delta=0.01,
    adaptive_frequency=5.0,
)

S_PARAMETER_STANDARD = SimulationConfig(
    sim_type=SimulationType.DRIVEN_MODAL,
    name="s_parameter_standard",
    freq_min=1.0,
    freq_max=12.0,
    freq_points=201,
    mesh_refinement_cycles=5,
)

CAPACITANCE_EXTRACTION = SimulationConfig(
    sim_type=SimulationType.CAPACITANCE,
    name="capacitance_extraction",
    mesh_refinement_cycles=5,
    convergence_delta=0.005,
)

PRESETS: Dict[str, SimulationConfig] = {
    "eigenmode_standard": EIGENMODE_STANDARD,
    "s_parameter_standard": S_PARAMETER_STANDARD,
    "capacitance_extraction": CAPACITANCE_EXTRACTION,
}


class SimulationConfigService:
    """Helper for validation and AI-assisted config recommendation."""

    @staticmethod
    def validate_config(cfg: SimulationConfig) -> List[str]:
        errors = []
        if cfg.mesh_max_length <= 0:
            errors.append("mesh_max_length must be > 0")
        if cfg.freq_min >= cfg.freq_max:
            errors.append("freq_min must be < freq_max")
        if cfg.n_modes < 1:
            errors.append("n_modes must be >= 1")
        return errors

    @staticmethod
    def get_preset(name: str) -> Optional[SimulationConfig]:
        return PRESETS.get(name)

    @staticmethod
    def get_ai_recommendation(design_info: Dict[str, Any]) -> SimulationConfig:
        """
        Return a recommended SimulationConfig based on design info.
        Currently uses heuristic rules; can be extended with LLM call.
        """
        n_qubits = design_info.get("num_qubits", 1)
        cfg = SimulationConfig(
            sim_type=SimulationType.EIGENMODE,
            name=f"auto_{n_qubits}q",
            n_modes=max(6, n_qubits * 2),
            mesh_refinement_cycles=3 if n_qubits <= 4 else 5,
            adaptive_frequency=5.0 + (n_qubits - 1) * 0.1,
        )
        return cfg
