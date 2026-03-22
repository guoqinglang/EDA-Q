"""
Geometry modeling kernel.

Provides an abstract interface over multiple geometry backends
(gdstk, Qiskit Metal QGeometry, KQCircuits PCell).
"""

from qeda.core.geometry.engine import AbstractGeometryEngine, GeometryResult

__all__ = ["AbstractGeometryEngine", "GeometryResult"]
