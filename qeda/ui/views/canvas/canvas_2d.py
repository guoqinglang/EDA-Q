"""
2D chip layout canvas with QPainter rendering.

Provides interactive visualization and editing of quantum chip layouts:
  - Layer-based polygon rendering with configurable colors
  - Zoom (scroll wheel, centered on cursor), pan (middle-button / Space+drag)
  - Click-to-select, rubber-band multi-select, drag-to-move
  - Drop target for component library drag-and-drop
  - Grid overlay, coordinate ruler, snap-to-grid
  - Port visualization with connection indicators
"""

from __future__ import annotations

import math
from enum import Enum, auto
from typing import Any, Optional

from PySide6.QtCore import (
    QPointF, QRectF, QSizeF, Qt, Signal, QMimeData, QTimer,
)
from PySide6.QtGui import (
    QBrush, QColor, QFont, QMouseEvent, QPainter, QPainterPath, QPen,
    QPolygonF, QTransform, QWheelEvent, QKeyEvent, QPaintEvent,
    QDragEnterEvent, QDropEvent, QResizeEvent,
)
from PySide6.QtWidgets import QWidget

from qeda.models.common import DEFAULT_LAYERS, LayerDefinition
from qeda.models.component import ComponentCategory, ComponentInstance
from qeda.models.design import Design, RoutingSegment

# Conversion: all internal coords in meters; display in mm
_M_TO_MM = 1000.0
_MM_TO_M = 0.001
_CROSS_HALF = 0.0002  # Default Xmon half-size in meters


class InteractionMode(Enum):
    SELECT = auto()
    PAN = auto()
    MOVE = auto()
    RUBBER_BAND = auto()
    ROUTE = auto()


# --- Layer colors ---

_LAYER_COLORS: dict[str, QColor] = {
    "qubit": QColor("#4A90D9"),
    "coupler": QColor("#2ECC71"),
    "resonator": QColor("#9B59B6"),
    "control_line": QColor("#E67E22"),
    "readout_line": QColor("#E74C3C"),
    "airbridge": QColor("#F39C12"),
    "launch_pad": QColor("#95A5A6"),
    "flux_line": QColor("#1ABC9C"),
    "junction": QColor("#E74C3C"),
    "custom": QColor("#7F8C8D"),
    "route": QColor("#3498DB"),
    "port": QColor("#E74C3C"),
    "selection": QColor("#FF6B35"),
    "grid_major": QColor("#E0E0E0"),
    "grid_minor": QColor("#F0F0F0"),
    "background": QColor("#FFFFFF"),
    "chip_boundary": QColor("#B0B8C4"),
    "ruler": QColor("#5F6368"),
}


class Canvas2DWidget(QWidget):
    """
    Interactive 2D canvas for quantum chip layout editing.

    Coordinate system:
      World coordinates: meters (origin at chip center)
      Screen coordinates: pixels (origin at top-left)
    """

    coordinate_changed = Signal(float, float)
    zoom_changed = Signal(float)
    selection_changed = Signal(list)
    component_dropped = Signal(str, float, float)
    component_moved = Signal(str, float, float)

    ZOOM_MIN = 0.01
    ZOOM_MAX = 100.0
    ZOOM_FACTOR = 1.15

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(400, 300)

        self._design: Optional[Design] = None

        # View transform
        self._scale = 5000.0  # pixels per meter (initial: 5px/um)
        self._offset = QPointF(0, 0)  # pan offset in pixels
        self._center_world = QPointF(0.005, 0.005)  # world center (5mm, 5mm)

        # Interaction state
        self._mode = InteractionMode.SELECT
        self._mouse_press_pos: Optional[QPointF] = None
        self._mouse_press_world: Optional[QPointF] = None
        self._mouse_current: Optional[QPointF] = None
        self._panning = False
        self._space_held = False
        self._rubber_band_rect: Optional[QRectF] = None
        self._drag_component_id: Optional[str] = None
        self._drag_start_positions: dict[str, tuple[float, float]] = {}

        # Selection
        self._selected_ids: set[str] = set()

        # Display options
        self._show_grid = True
        self._show_ports = True
        self._show_labels = True
        self._show_ruler = True
        self._snap_to_grid = True
        self._grid_spacing_mm = 0.5
        self._chip_size_mm = (10.0, 10.0)

    # --- Public API ---

    def set_design(self, design: Design) -> None:
        self._design = design
        self._chip_size_mm = (
            design.metadata.chip_size_x_mm,
            design.metadata.chip_size_y_mm,
        )
        self._fit_to_chip()
        self.update()

    def set_selection(self, ids: list[str]) -> None:
        self._selected_ids = set(ids)
        self.update()
        self.selection_changed.emit(list(self._selected_ids))

    def clear_selection(self) -> None:
        self._selected_ids.clear()
        self.update()
        self.selection_changed.emit([])

    def fit_view(self) -> None:
        self._fit_to_chip()
        self.update()

    def set_grid_visible(self, visible: bool) -> None:
        self._show_grid = visible
        self.update()

    def set_labels_visible(self, visible: bool) -> None:
        self._show_labels = visible
        self.update()

    # --- Coordinate Transforms ---

    def _world_to_screen(self, wx: float, wy: float) -> QPointF:
        cx = self.width() / 2 + self._offset.x()
        cy = self.height() / 2 + self._offset.y()
        sx = cx + (wx - self._center_world.x()) * self._scale
        sy = cy - (wy - self._center_world.y()) * self._scale  # Y-flip
        return QPointF(sx, sy)

    def _screen_to_world(self, sx: float, sy: float) -> QPointF:
        cx = self.width() / 2 + self._offset.x()
        cy = self.height() / 2 + self._offset.y()
        wx = (sx - cx) / self._scale + self._center_world.x()
        wy = -(sy - cy) / self._scale + self._center_world.y()
        return QPointF(wx, wy)

    def _snap(self, world_pt: QPointF) -> QPointF:
        if not self._snap_to_grid:
            return world_pt
        gs = self._grid_spacing_mm * _MM_TO_M
        return QPointF(
            round(world_pt.x() / gs) * gs,
            round(world_pt.y() / gs) * gs,
        )

    def _fit_to_chip(self) -> None:
        w_mm, h_mm = self._chip_size_mm
        margin = 1.2
        sx = self.width() / (w_mm * _MM_TO_M * margin) if self.width() > 0 else 5000
        sy = self.height() / (h_mm * _MM_TO_M * margin) if self.height() > 0 else 5000
        self._scale = min(sx, sy)
        self._center_world = QPointF(w_mm * _MM_TO_M / 2, h_mm * _MM_TO_M / 2)
        self._offset = QPointF(0, 0)
        self.zoom_changed.emit(self._scale / 5000.0)

    # --- Hit Testing ---

    def _hit_test(self, world_pt: QPointF, tolerance_m: float = 0.0002) -> Optional[str]:
        if not self._design:
            return None
        for comp in reversed(self._design.components):
            if not comp.visible:
                continue
            dx = abs(world_pt.x() - comp.position_x)
            dy = abs(world_pt.y() - comp.position_y)
            hit_r = self._component_hit_radius(comp)
            if dx < hit_r and dy < hit_r:
                return comp.instance_id
        return None

    def _component_hit_radius(self, comp: ComponentInstance) -> float:
        cw = comp.parameters.get("cross_length", 0.2) * _MM_TO_M
        return max(cw * 0.6, 0.0003)

    def _rubber_band_select(self, rect: QRectF) -> list[str]:
        if not self._design:
            return []
        tl = self._screen_to_world(rect.left(), rect.top())
        br = self._screen_to_world(rect.right(), rect.bottom())
        min_x, max_x = min(tl.x(), br.x()), max(tl.x(), br.x())
        min_y, max_y = min(tl.y(), br.y()), max(tl.y(), br.y())
        hits = []
        for comp in self._design.components:
            if not comp.visible:
                continue
            if min_x <= comp.position_x <= max_x and min_y <= comp.position_y <= max_y:
                hits.append(comp.instance_id)
        return hits

    # --- Paint ---

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        painter.fillRect(self.rect(), _LAYER_COLORS["background"])

        if self._show_grid:
            self._draw_grid(painter)

        self._draw_chip_boundary(painter)

        if self._design:
            self._draw_routes(painter)
            self._draw_components(painter)
            if self._show_ports:
                self._draw_ports(painter)

        if self._rubber_band_rect:
            self._draw_rubber_band(painter)

        if self._show_ruler:
            self._draw_ruler(painter)

        painter.end()

    def _draw_grid(self, p: QPainter) -> None:
        gs_m = self._grid_spacing_mm * _MM_TO_M
        gs_px = gs_m * self._scale

        if gs_px < 8:
            return

        tl = self._screen_to_world(0, 0)
        br = self._screen_to_world(self.width(), self.height())
        min_x = min(tl.x(), br.x())
        max_x = max(tl.x(), br.x())
        min_y = min(tl.y(), br.y())
        max_y = max(tl.y(), br.y())

        start_x = math.floor(min_x / gs_m) * gs_m
        start_y = math.floor(min_y / gs_m) * gs_m

        # Minor grid
        pen_minor = QPen(_LAYER_COLORS["grid_minor"], 1)
        pen_major = QPen(_LAYER_COLORS["grid_major"], 1)

        x = start_x
        while x <= max_x:
            sp = self._world_to_screen(x, 0)
            is_major = abs(round(x / gs_m)) % 5 == 0
            p.setPen(pen_major if is_major else pen_minor)
            p.drawLine(QPointF(sp.x(), 0), QPointF(sp.x(), self.height()))
            x += gs_m

        y = start_y
        while y <= max_y:
            sp = self._world_to_screen(0, y)
            is_major = abs(round(y / gs_m)) % 5 == 0
            p.setPen(pen_major if is_major else pen_minor)
            p.drawLine(QPointF(0, sp.y()), QPointF(self.width(), sp.y()))
            y += gs_m

    def _draw_chip_boundary(self, p: QPainter) -> None:
        w_m = self._chip_size_mm[0] * _MM_TO_M
        h_m = self._chip_size_mm[1] * _MM_TO_M
        tl = self._world_to_screen(0, h_m)
        br = self._world_to_screen(w_m, 0)
        rect = QRectF(tl, br)
        pen = QPen(_LAYER_COLORS["chip_boundary"], 2, Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(rect)

    def _draw_components(self, p: QPainter) -> None:
        if not self._design:
            return

        for comp in self._design.components:
            if not comp.visible:
                continue
            selected = comp.instance_id in self._selected_ids
            self._draw_single_component(p, comp, selected)

    def _draw_single_component(
        self, p: QPainter, comp: ComponentInstance, selected: bool
    ) -> None:
        cx = comp.position_x
        cy = comp.position_y
        center = self._world_to_screen(cx, cy)

        category = comp.metadata.get("category", "qubit")
        color = QColor(_LAYER_COLORS.get(category, _LAYER_COLORS["qubit"]))

        if selected:
            outline_pen = QPen(_LAYER_COLORS["selection"], 3)
            color.setAlpha(220)
        else:
            outline_pen = QPen(color.darker(130), 1.5)
            color.setAlpha(180)

        p.setPen(outline_pen)
        p.setBrush(QBrush(color))

        if category in ("qubit",):
            self._draw_xmon_shape(p, comp, center)
        elif category in ("coupler",):
            self._draw_coupler_shape(p, comp, center)
        elif category in ("resonator",):
            self._draw_resonator_shape(p, comp, center)
        else:
            self._draw_generic_shape(p, comp, center)

        if self._show_labels:
            self._draw_component_label(p, comp, center, selected)

    def _draw_xmon_shape(self, p: QPainter, comp: ComponentInstance, center: QPointF) -> None:
        cw = comp.parameters.get("cross_width", 0.02) * _MM_TO_M
        cl = comp.parameters.get("cross_length", 0.2) * _MM_TO_M

        hw = cw / 2 * self._scale
        hl = cl / 2 * self._scale

        path = QPainterPath()
        # Horizontal arm
        path.addRect(QRectF(center.x() - hl, center.y() - hw, hl * 2, hw * 2))
        # Vertical arm
        path.addRect(QRectF(center.x() - hw, center.y() - hl, hw * 2, hl * 2))
        p.drawPath(path)

    def _draw_coupler_shape(self, p: QPainter, comp: ComponentInstance, center: QPointF) -> None:
        pw = comp.parameters.get("pad_width", 0.1) * _MM_TO_M * self._scale
        ph = comp.parameters.get("pad_height", 0.08) * _MM_TO_M * self._scale
        hw, hh = pw / 2, ph / 2
        p.drawRoundedRect(QRectF(center.x() - hw, center.y() - hh, pw, ph), 4, 4)

    def _draw_resonator_shape(self, p: QPainter, comp: ComponentInstance, center: QPointF) -> None:
        tl = comp.parameters.get("total_length", 5.0) * _MM_TO_M
        cw = comp.parameters.get("center_width", 0.01) * _MM_TO_M

        display_w = min(tl * 0.15, 0.001) * self._scale
        display_h = tl * 0.08 * self._scale
        hw, hh = display_w / 2, display_h / 2

        path = QPainterPath()
        path.moveTo(center.x() - hw, center.y() + hh)
        num_turns = 4
        seg_h = (2 * hh) / num_turns
        for i in range(num_turns):
            y_top = center.y() + hh - i * seg_h
            y_bot = y_top - seg_h
            if i % 2 == 0:
                path.lineTo(center.x() - hw, y_bot)
                path.lineTo(center.x() + hw, y_bot)
            else:
                path.lineTo(center.x() + hw, y_bot)
                path.lineTo(center.x() - hw, y_bot)

        pen = p.pen()
        pen.setWidthF(max(cw * self._scale, 1.5))
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

    def _draw_generic_shape(self, p: QPainter, comp: ComponentInstance, center: QPointF) -> None:
        r = 0.0003 * self._scale
        p.drawEllipse(center, r, r)

    def _draw_component_label(
        self, p: QPainter, comp: ComponentInstance, center: QPointF, selected: bool
    ) -> None:
        font = QFont("Segoe UI", 8)
        if selected:
            font.setBold(True)
        p.setFont(font)

        label_color = _LAYER_COLORS["selection"] if selected else QColor("#1A1A2E")
        p.setPen(QPen(label_color))

        cl = comp.parameters.get("cross_length", 0.2) * _MM_TO_M
        offset_y = cl / 2 * self._scale + 14
        label_pos = QPointF(center.x(), center.y() - offset_y)

        p.drawText(
            QRectF(label_pos.x() - 50, label_pos.y() - 8, 100, 16),
            Qt.AlignmentFlag.AlignCenter,
            comp.name,
        )

    def _draw_ports(self, p: QPainter) -> None:
        if not self._design:
            return
        port_pen = QPen(_LAYER_COLORS["port"], 2)
        port_r = max(3, 0.00005 * self._scale)

        for comp in self._design.components:
            if not comp.visible:
                continue
            center = self._world_to_screen(comp.position_x, comp.position_y)
            cl = comp.parameters.get("cross_length", 0.2) * _MM_TO_M
            hl = cl / 2 * self._scale

            ports_offsets = [
                (0, -hl - port_r * 2),   # N
                (0, hl + port_r * 2),     # S
                (hl + port_r * 2, 0),     # E
                (-hl - port_r * 2, 0),    # W
            ]

            p.setPen(port_pen)
            p.setBrush(QBrush(_LAYER_COLORS["port"]))
            for dx, dy in ports_offsets:
                p.drawEllipse(QPointF(center.x() + dx, center.y() + dy), port_r, port_r)

    def _draw_routes(self, p: QPainter) -> None:
        if not self._design:
            return
        pen = QPen(_LAYER_COLORS["route"], 2)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)

        for seg in self._design.routing_segments:
            src = self._design.get_component(seg.source_instance_id)
            tgt = self._design.get_component(seg.target_instance_id)
            if src and tgt:
                p1 = self._world_to_screen(src.position_x, src.position_y)
                p2 = self._world_to_screen(tgt.position_x, tgt.position_y)
                p.drawLine(p1, p2)

    def _draw_rubber_band(self, p: QPainter) -> None:
        if self._rubber_band_rect is None:
            return
        pen = QPen(QColor("#1967D2"), 1, Qt.PenStyle.DashLine)
        brush = QBrush(QColor(25, 103, 210, 30))
        p.setPen(pen)
        p.setBrush(brush)
        p.drawRect(self._rubber_band_rect)

    def _draw_ruler(self, p: QPainter) -> None:
        ruler_h = 24
        font = QFont("Consolas", 7)
        p.setFont(font)

        # Horizontal ruler
        p.fillRect(QRectF(0, 0, self.width(), ruler_h), QColor("#F5F6FA"))
        p.setPen(QPen(_LAYER_COLORS["ruler"]))
        p.drawLine(QPointF(0, ruler_h), QPointF(self.width(), ruler_h))

        gs_m = self._grid_spacing_mm * _MM_TO_M
        gs_px = gs_m * self._scale
        if gs_px < 20:
            gs_m *= 5
            gs_px *= 5

        tl = self._screen_to_world(0, 0)
        br = self._screen_to_world(self.width(), self.height())
        start = math.floor(min(tl.x(), br.x()) / gs_m) * gs_m
        x = start
        while x <= max(tl.x(), br.x()):
            sp = self._world_to_screen(x, 0)
            if 0 <= sp.x() <= self.width():
                p.drawLine(QPointF(sp.x(), ruler_h - 6), QPointF(sp.x(), ruler_h))
                label = f"{x * _M_TO_MM:.1f}"
                p.drawText(QRectF(sp.x() - 25, 2, 50, 16), Qt.AlignmentFlag.AlignCenter, label)
            x += gs_m

        # Vertical ruler
        p.fillRect(QRectF(0, ruler_h, ruler_h, self.height() - ruler_h), QColor("#F5F6FA"))
        p.drawLine(QPointF(ruler_h, ruler_h), QPointF(ruler_h, self.height()))

        start_y = math.floor(min(tl.y(), br.y()) / gs_m) * gs_m
        y = start_y
        while y <= max(tl.y(), br.y()):
            sp = self._world_to_screen(0, y)
            if ruler_h <= sp.y() <= self.height():
                p.drawLine(QPointF(ruler_h - 6, sp.y()), QPointF(ruler_h, sp.y()))
                label = f"{y * _M_TO_MM:.1f}"
                p.save()
                p.translate(12, sp.y())
                p.rotate(-90)
                p.drawText(QRectF(-25, -8, 50, 16), Qt.AlignmentFlag.AlignCenter, label)
                p.restore()
            y += gs_m

    # --- Mouse Events ---

    def mousePressEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        self._mouse_press_pos = pos
        self._mouse_press_world = self._screen_to_world(pos.x(), pos.y())

        if event.button() == Qt.MouseButton.MiddleButton or self._space_held:
            self._panning = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return

        if event.button() == Qt.MouseButton.LeftButton:
            hit_id = self._hit_test(self._mouse_press_world)

            if hit_id:
                modifiers = event.modifiers()
                if modifiers & Qt.KeyboardModifier.ControlModifier:
                    if hit_id in self._selected_ids:
                        self._selected_ids.discard(hit_id)
                    else:
                        self._selected_ids.add(hit_id)
                else:
                    if hit_id not in self._selected_ids:
                        self._selected_ids = {hit_id}

                self._mode = InteractionMode.MOVE
                self._drag_start_positions.clear()
                if self._design:
                    for sid in self._selected_ids:
                        c = self._design.get_component(sid)
                        if c:
                            self._drag_start_positions[sid] = (c.position_x, c.position_y)
            else:
                if not (event.modifiers() & Qt.KeyboardModifier.ControlModifier):
                    self._selected_ids.clear()
                self._mode = InteractionMode.RUBBER_BAND
                self._rubber_band_rect = QRectF(pos, QSizeF(0, 0))

            self.selection_changed.emit(list(self._selected_ids))
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        world = self._screen_to_world(pos.x(), pos.y())
        self.coordinate_changed.emit(world.x() * _M_TO_MM, world.y() * _M_TO_MM)
        self._mouse_current = pos

        if self._panning and self._mouse_press_pos:
            delta = pos - self._mouse_press_pos
            self._offset += delta
            self._mouse_press_pos = pos
            self.update()
            return

        if self._mode == InteractionMode.MOVE and self._mouse_press_world and self._design:
            delta_w = world - self._mouse_press_world
            for sid, (sx, sy) in self._drag_start_positions.items():
                comp = self._design.get_component(sid)
                if comp and not comp.locked:
                    new_pos = self._snap(QPointF(sx + delta_w.x(), sy + delta_w.y()))
                    comp.position_x = new_pos.x()
                    comp.position_y = new_pos.y()
            self.update()

        elif self._mode == InteractionMode.RUBBER_BAND and self._mouse_press_pos:
            self._rubber_band_rect = QRectF(self._mouse_press_pos, pos).normalized()
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._panning:
            self._panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            return

        if self._mode == InteractionMode.MOVE:
            for sid in self._selected_ids:
                if self._design:
                    comp = self._design.get_component(sid)
                    if comp:
                        self.component_moved.emit(sid, comp.position_x, comp.position_y)

        elif self._mode == InteractionMode.RUBBER_BAND and self._rubber_band_rect:
            hits = self._rubber_band_select(self._rubber_band_rect)
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                self._selected_ids |= set(hits)
            else:
                self._selected_ids = set(hits)
            self.selection_changed.emit(list(self._selected_ids))

        self._mode = InteractionMode.SELECT
        self._rubber_band_rect = None
        self._mouse_press_pos = None
        self._mouse_press_world = None
        self._drag_start_positions.clear()
        self.update()

    def wheelEvent(self, event: QWheelEvent) -> None:
        pos = event.position()
        world_before = self._screen_to_world(pos.x(), pos.y())

        delta = event.angleDelta().y()
        if delta > 0:
            factor = self.ZOOM_FACTOR
        else:
            factor = 1.0 / self.ZOOM_FACTOR

        new_scale = self._scale * factor
        new_scale = max(self.ZOOM_MIN * 5000, min(self.ZOOM_MAX * 5000, new_scale))
        self._scale = new_scale

        world_after = self._screen_to_world(pos.x(), pos.y())
        delta_world = world_after - world_before
        self._center_world -= delta_world

        self.zoom_changed.emit(self._scale / 5000.0)
        self.update()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Space:
            self._space_held = True
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        elif event.key() == Qt.Key.Key_Delete:
            self.selection_changed.emit(["__delete__"] + list(self._selected_ids))
        elif event.key() == Qt.Key.Key_Escape:
            self.clear_selection()
        elif event.key() == Qt.Key.Key_F:
            self.fit_view()
        elif event.key() == Qt.Key.Key_G:
            self._show_grid = not self._show_grid
            self.update()
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Space:
            self._space_held = False
            if not self._panning:
                self.setCursor(Qt.CursorShape.ArrowCursor)
        super().keyReleaseEvent(event)

    # --- Drag and Drop ---

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def dragMoveEvent(self, event) -> None:
        event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        component_name = event.mimeData().text()
        pos = event.position()
        world = self._snap(self._screen_to_world(pos.x(), pos.y()))
        self.component_dropped.emit(component_name, world.x(), world.y())
        event.acceptProposedAction()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
