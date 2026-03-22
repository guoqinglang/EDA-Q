# -*- coding: utf-8 -*-
"""
Smart Routing Engine
=====================
Multiple routing methods (shortest, manhattan, smooth, anchored)
with A*-based pathfinding that respects CPW constraints and
obstacle avoidance.
"""

import heapq
import math
import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Tuple, Optional, Set

logger = logging.getLogger(__name__)


class RoutingMethod(Enum):
    SHORTEST = "shortest"
    MANHATTAN = "manhattan"
    SMOOTH = "smooth"
    ANCHORED = "anchored"


@dataclass
class RoutePoint:
    x: float
    y: float


@dataclass
class RouteSegment:
    """A routed connection between two ports."""
    src_name: str
    dst_name: str
    points: List[RoutePoint] = field(default_factory=list)
    method: RoutingMethod = RoutingMethod.MANHATTAN
    length: float = 0.0


@dataclass
class Obstacle:
    """Rectangular keep-out zone."""
    x: float
    y: float
    width: float
    height: float
    name: str = ""


# ─── A* Grid Node ───────────────────────────────────────────────

@dataclass(order=True)
class _AStarNode:
    f: float = 0.0           # total cost
    g: float = field(default=0.0, compare=False)
    x: int = field(default=0, compare=False)
    y: int = field(default=0, compare=False)
    parent: Optional["_AStarNode"] = field(default=None, compare=False)


# ─── Routing Engine ─────────────────────────────────────────────

class RoutingEngine:
    """
    Quantum chip routing engine with multiple strategies.
    Operates on a discretised grid for A* pathfinding and supports
    CPW minimum spacing and obstacle avoidance.
    """

    def __init__(self,
                 chip_width: float = 20000,
                 chip_height: float = 20000,
                 grid_step: float = 50,
                 cpw_spacing: float = 20,
                 cpw_width: float = 10,
                 bend_radius: float = 100):
        self.chip_width = chip_width
        self.chip_height = chip_height
        self.grid_step = max(10.0, min(grid_step, 500.0))
        self.cpw_spacing = cpw_spacing
        self.cpw_width = cpw_width
        self.bend_radius = bend_radius
        self._obstacles: List[Obstacle] = []
        self._occupied: Set[Tuple[int, int]] = set()
        if grid_step != self.grid_step:
            logger.warning("grid_step clamped to %.0f (was %.0f)", self.grid_step, grid_step)

    def add_obstacle(self, obs: Obstacle):
        self._obstacles.append(obs)

    def clear_obstacles(self):
        self._obstacles.clear()
        self._occupied.clear()

    # ── main entry ───────────────────────────────────────────

    def route(self, src: RoutePoint, dst: RoutePoint,
              src_name: str = "", dst_name: str = "",
              method: RoutingMethod = RoutingMethod.MANHATTAN,
              anchors: Optional[List[RoutePoint]] = None) -> RouteSegment:
        """Route a single connection."""
        if method == RoutingMethod.SHORTEST:
            points = self._route_shortest(src, dst)
        elif method == RoutingMethod.MANHATTAN:
            points = self._route_manhattan(src, dst)
        elif method == RoutingMethod.SMOOTH:
            points = self._route_smooth(src, dst)
        elif method == RoutingMethod.ANCHORED:
            points = self._route_anchored(src, dst, anchors or [])
        else:
            points = self._route_manhattan(src, dst)

        length = self._path_length(points)
        # Mark path as occupied for future routes
        self._mark_occupied(points)

        return RouteSegment(
            src_name=src_name,
            dst_name=dst_name,
            points=points,
            method=method,
            length=length,
        )

    # ── strategies ───────────────────────────────────────────

    def _route_shortest(self, src: RoutePoint, dst: RoutePoint) -> List[RoutePoint]:
        """A*-based shortest path on the grid."""
        path = self._astar(src, dst)
        return path if path else [src, dst]

    def _route_manhattan(self, src: RoutePoint, dst: RoutePoint) -> List[RoutePoint]:
        """
        Manhattan (L-shaped) routing: prefer straight horizontal then
        vertical, or vice versa, picking the variant that avoids obstacles.
        """
        mid_h = RoutePoint(dst.x, src.y)  # H then V
        mid_v = RoutePoint(src.x, dst.y)  # V then H

        path_hv = [src, mid_h, dst]
        path_vh = [src, mid_v, dst]

        # Pick the one with fewer obstacle intersections
        if self._count_crossings(path_hv) <= self._count_crossings(path_vh):
            return path_hv
        return path_vh

    def _route_smooth(self, src: RoutePoint, dst: RoutePoint) -> List[RoutePoint]:
        """
        Smooth routing: Manhattan base with rounded corners.
        Inserts arc-approximation points at bend locations.
        """
        base = self._route_manhattan(src, dst)
        if len(base) < 3:
            return base

        smooth = [base[0]]
        for i in range(1, len(base) - 1):
            prev, cur, nxt = base[i - 1], base[i], base[i + 1]
            r = min(self.bend_radius,
                    math.hypot(cur.x - prev.x, cur.y - prev.y) / 2,
                    math.hypot(nxt.x - cur.x, nxt.y - cur.y) / 2)
            if r < 1:
                smooth.append(cur)
                continue
            # Insert two tangent points
            dx1 = cur.x - prev.x
            dy1 = cur.y - prev.y
            d1 = math.hypot(dx1, dy1) or 1
            t1 = RoutePoint(cur.x - r * dx1 / d1, cur.y - r * dy1 / d1)

            dx2 = nxt.x - cur.x
            dy2 = nxt.y - cur.y
            d2 = math.hypot(dx2, dy2) or 1
            t2 = RoutePoint(cur.x + r * dx2 / d2, cur.y + r * dy2 / d2)

            smooth.extend([t1, t2])
        smooth.append(base[-1])
        return smooth

    def _route_anchored(self, src: RoutePoint, dst: RoutePoint,
                        anchors: List[RoutePoint]) -> List[RoutePoint]:
        """Route through mandatory anchor points in order."""
        waypoints = [src] + anchors + [dst]
        full_path = [waypoints[0]]
        for i in range(len(waypoints) - 1):
            segment = self._route_manhattan(waypoints[i], waypoints[i + 1])
            full_path.extend(segment[1:])  # skip duplicate start
        return full_path

    # ── A* pathfinder ────────────────────────────────────────

    def _astar(self, src: RoutePoint, dst: RoutePoint) -> Optional[List[RoutePoint]]:
        gs = self.grid_step
        sx, sy = int(src.x / gs), int(src.y / gs)
        gx, gy = int(dst.x / gs), int(dst.y / gs)

        open_set: list = []
        start = _AStarNode(0, 0, sx, sy)
        heapq.heappush(open_set, start)
        visited: Set[Tuple[int, int]] = set()

        max_cells = int((self.chip_width / gs) * (self.chip_height / gs))
        limit = min(max_cells, 50000)  # safety limit
        count = 0

        while open_set and count < limit:
            count += 1
            node = heapq.heappop(open_set)
            if (node.x, node.y) == (gx, gy):
                return self._reconstruct(node, gs)
            if (node.x, node.y) in visited:
                continue
            visited.add((node.x, node.y))

            for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                nx, ny = node.x + dx, node.y + dy
                if (nx, ny) in visited or (nx, ny) in self._occupied:
                    continue
                # bounds check (cell must be fully within chip area)
                if nx < 0 or ny < 0 or (nx + 1) * gs > self.chip_width or (ny + 1) * gs > self.chip_height:
                    continue
                # obstacle check
                wx, wy = nx * gs, ny * gs
                if self._in_obstacle(wx, wy):
                    continue
                g = node.g + gs
                h = abs(nx - gx) * gs + abs(ny - gy) * gs  # Manhattan heuristic
                child = _AStarNode(g + h, g, nx, ny, node)
                heapq.heappush(open_set, child)

        if count >= limit:
            logger.warning("A* search limit reached (%d cells explored)", count)
        return None  # no path

    @staticmethod
    def _reconstruct(node: _AStarNode, gs: float) -> List[RoutePoint]:
        path = []
        cur = node
        while cur is not None:
            path.append(RoutePoint(cur.x * gs, cur.y * gs))
            cur = cur.parent
        path.reverse()
        return path

    # ── helpers ───────────────────────────────────────────────

    def _in_obstacle(self, x: float, y: float) -> bool:
        margin = self.cpw_spacing
        for obs in self._obstacles:
            if (obs.x - margin <= x <= obs.x + obs.width + margin and
                    obs.y - margin <= y <= obs.y + obs.height + margin):
                return True
        return False

    def _count_crossings(self, path: List[RoutePoint]) -> int:
        count = 0
        for i in range(len(path) - 1):
            a, b = path[i], path[i + 1]
            # Simple axis-aligned segment check
            xmin, xmax = min(a.x, b.x), max(a.x, b.x)
            ymin, ymax = min(a.y, b.y), max(a.y, b.y)
            for obs in self._obstacles:
                if (xmin <= obs.x + obs.width and xmax >= obs.x and
                        ymin <= obs.y + obs.height and ymax >= obs.y):
                    count += 1
        return count

    def _mark_occupied(self, path: List[RoutePoint]):
        gs = self.grid_step
        for pt in path:
            gx, gy = int(pt.x / gs), int(pt.y / gs)
            for dx in range(-1, 2):
                for dy in range(-1, 2):
                    self._occupied.add((gx + dx, gy + dy))

    @staticmethod
    def _path_length(points: List[RoutePoint]) -> float:
        length = 0.0
        for i in range(1, len(points)):
            dx = points[i].x - points[i - 1].x
            dy = points[i].y - points[i - 1].y
            length += math.hypot(dx, dy)
        return length
