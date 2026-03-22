# -*- coding: utf-8 -*-
"""
Auto-Placement Algorithms
==========================
Force-directed and simulated-annealing placement for quantum chip
components.  Minimises area, wire length, overlap, and crosstalk.
"""

import math
import random
import logging
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class PlacementNode:
    """A component to be placed."""
    name: str
    x: float = 0.0
    y: float = 0.0
    width: float = 300.0     # um
    height: float = 300.0    # um
    fixed: bool = False      # True → not moved by the algorithm


@dataclass
class PlacementEdge:
    """A connection between two components (coupler / route)."""
    src: str
    dst: str
    weight: float = 1.0      # importance


@dataclass
class PlacementResult:
    positions: Dict[str, Tuple[float, float]] = field(default_factory=dict)
    cost: float = 0.0
    iterations: int = 0
    converged: bool = False


# ─── Force-Directed Placement ──────────────────────────────────

class ForceDirectedPlacer:
    """
    Iterative force-directed algorithm.

    Forces:
        - *Repulsion*: all node pairs repel (Coulomb-like, 1/r²)
        - *Attraction*: connected node pairs attract (spring, Hooke)
    """

    def __init__(self,
                 repulsion_k: float = 5e6,
                 attraction_k: float = 0.01,
                 damping: float = 0.9,
                 max_iter: int = 300,
                 min_delta: float = 1.0,
                 chip_width: float = 0,
                 chip_height: float = 0):
        self.repulsion_k = repulsion_k
        self.attraction_k = attraction_k
        self.damping = damping
        self.max_iter = max_iter
        self.min_delta = min_delta
        self.chip_width = chip_width
        self.chip_height = chip_height

    def place(self,
              nodes: List[PlacementNode],
              edges: List[PlacementEdge],
              chip_width: float = 0,
              chip_height: float = 0) -> PlacementResult:
        """Run force-directed placement and return final positions."""
        cw = chip_width or self.chip_width
        ch = chip_height or self.chip_height
        node_map = {n.name: n for n in nodes}
        temperature = 1.0

        for iteration in range(self.max_iter):
            forces: Dict[str, Tuple[float, float]] = {n.name: (0.0, 0.0) for n in nodes}

            # Repulsion
            for i, na in enumerate(nodes):
                for nb in nodes[i + 1:]:
                    dx = nb.x - na.x
                    dy = nb.y - na.y
                    dist2 = dx * dx + dy * dy + 1.0
                    dist = math.sqrt(dist2)
                    force = self.repulsion_k / dist2
                    fx, fy = force * dx / dist, force * dy / dist
                    fa = forces[na.name]
                    fb = forces[nb.name]
                    forces[na.name] = (fa[0] - fx, fa[1] - fy)
                    forces[nb.name] = (fb[0] + fx, fb[1] + fy)

            # Attraction
            for edge in edges:
                na = node_map.get(edge.src)
                nb = node_map.get(edge.dst)
                if na is None or nb is None:
                    continue
                dx = nb.x - na.x
                dy = nb.y - na.y
                dist = math.sqrt(dx * dx + dy * dy + 1.0)
                force = self.attraction_k * dist * edge.weight
                fx, fy = force * dx / dist, force * dy / dist
                fa = forces[na.name]
                fb = forces[nb.name]
                forces[na.name] = (fa[0] + fx, fa[1] + fy)
                forces[nb.name] = (fb[0] - fx, fb[1] - fy)

            # Apply forces
            max_move = 0.0
            for n in nodes:
                if n.fixed:
                    continue
                fx, fy = forces[n.name]
                move = math.sqrt(fx * fx + fy * fy)
                # Clamp
                max_step = 200.0 * temperature
                if move > max_step:
                    fx *= max_step / move
                    fy *= max_step / move
                    move = max_step
                n.x += fx
                n.y += fy
                # Clamp to chip boundaries
                if cw > 0:
                    n.x = max(n.width / 2, min(cw - n.width / 2, n.x))
                if ch > 0:
                    n.y = max(n.height / 2, min(ch - n.height / 2, n.y))
                max_move = max(max_move, move)

            temperature *= self.damping
            if max_move < self.min_delta:
                logger.debug("ForceDirected converged at iteration %d", iteration)
                converged = True
                break
        else:
            converged = False

        return PlacementResult(
            positions={n.name: (round(n.x, 1), round(n.y, 1)) for n in nodes},
            cost=self._compute_cost(nodes, edges),
            iterations=iteration + 1,
            converged=converged,
        )

    @staticmethod
    def _compute_cost(nodes, edges) -> float:
        node_map = {n.name: n for n in nodes}
        wire_len = 0.0
        for e in edges:
            a, b = node_map.get(e.src), node_map.get(e.dst)
            if a and b:
                wire_len += math.hypot(b.x - a.x, b.y - a.y) * e.weight
        return wire_len


# ─── Simulated Annealing Placement ─────────────────────────────

class SimulatedAnnealingPlacer:
    """
    Simulated-annealing placer with composite cost function:
        cost = w_area * Area + w_wire * WireLength
               + w_overlap * OverlapPenalty + w_xtalk * CrosstalkPenalty
    """

    def __init__(self,
                 initial_temp: float = 1000.0,
                 cooling_rate: float = 0.995,
                 min_temp: float = 0.1,
                 max_iter: int = 10000,
                 w_area: float = 0.1,
                 w_wire: float = 1.0,
                 w_overlap: float = 10.0,
                 w_xtalk: float = 2.0,
                 min_spacing: float = 400.0):
        self.initial_temp = initial_temp
        self.cooling_rate = cooling_rate
        self.min_temp = min_temp
        self.max_iter = max_iter
        self.w_area = w_area
        self.w_wire = w_wire
        self.w_overlap = w_overlap
        self.w_xtalk = w_xtalk
        self.min_spacing = min_spacing

    def place(self,
              nodes: List[PlacementNode],
              edges: List[PlacementEdge],
              chip_width: float = 20000,
              chip_height: float = 20000) -> PlacementResult:
        node_map = {n.name: n for n in nodes}
        best_cost = self._cost(nodes, edges, chip_width, chip_height)
        best_positions = {n.name: (n.x, n.y) for n in nodes}
        temp = self.initial_temp

        for iteration in range(self.max_iter):
            # Pick a random non-fixed node and perturb
            movable = [n for n in nodes if not n.fixed]
            if not movable:
                break
            node = random.choice(movable)
            old_x, old_y = node.x, node.y
            step = temp * 0.5
            node.x = max(0, min(chip_width, node.x + random.uniform(-step, step)))
            node.y = max(0, min(chip_height, node.y + random.uniform(-step, step)))

            new_cost = self._cost(nodes, edges, chip_width, chip_height)
            delta = new_cost - best_cost

            if delta < 0 or random.random() < math.exp(-delta / max(temp, 1e-9)):
                if new_cost < best_cost:
                    best_cost = new_cost
                    best_positions = {n.name: (n.x, n.y) for n in nodes}
            else:
                node.x, node.y = old_x, old_y

            temp *= self.cooling_rate
            if temp < self.min_temp:
                break

        # Restore best
        for n in nodes:
            pos = best_positions.get(n.name)
            if pos:
                n.x, n.y = pos

        return PlacementResult(
            positions={n.name: (round(n.x, 1), round(n.y, 1)) for n in nodes},
            cost=best_cost,
            iterations=iteration + 1,
        )

    def _cost(self, nodes, edges, chip_w, chip_h) -> float:
        node_map = {n.name: n for n in nodes}

        # Wire length
        wire_len = 0.0
        for e in edges:
            a, b = node_map.get(e.src), node_map.get(e.dst)
            if a and b:
                wire_len += math.hypot(b.x - a.x, b.y - a.y) * e.weight

        # Bounding box area
        if nodes:
            xs = [n.x for n in nodes]
            ys = [n.y for n in nodes]
            area = (max(xs) - min(xs)) * (max(ys) - min(ys))
        else:
            area = 0

        # Overlap penalty
        overlap = 0.0
        for i, na in enumerate(nodes):
            for nb in nodes[i + 1:]:
                dist = math.hypot(nb.x - na.x, nb.y - na.y)
                min_d = (na.width + nb.width) / 2
                if dist < min_d:
                    overlap += (min_d - dist) ** 2

        # Crosstalk penalty (non-connected nodes too close)
        connected = set()
        for e in edges:
            connected.add((e.src, e.dst))
            connected.add((e.dst, e.src))

        xtalk = 0.0
        for i, na in enumerate(nodes):
            for nb in nodes[i + 1:]:
                if (na.name, nb.name) in connected:
                    continue
                dist = math.hypot(nb.x - na.x, nb.y - na.y)
                if dist < self.min_spacing:
                    xtalk += (self.min_spacing - dist) ** 2

        return (self.w_area * area / 1e6
                + self.w_wire * wire_len
                + self.w_overlap * overlap
                + self.w_xtalk * xtalk)
