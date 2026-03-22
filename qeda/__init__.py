"""
Q-EDA: Next-Generation Quantum Chip Electronic Design Automation Platform

Architecture: Five-layer design (端-边-云 协同)
  L0 - UI Layer (PySide6/Qt6): Desktop client with industrial-grade visualization
  L1 - Application Layer (FastAPI): Local sidecar with REST/WebSocket APIs
  L2 - Core Engine Layer: Geometry modeling, simulation, AI inference, DRC
  L3 - AetherQ Layer: AI agent collaboration via Gateway/Brain/Orchestrator
  L4 - Infrastructure Layer: HPC simulation cluster, data warehouse
"""

from qeda.version import __version__

__all__ = ["__version__"]
