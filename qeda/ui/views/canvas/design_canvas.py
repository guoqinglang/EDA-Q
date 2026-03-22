"""
Design Canvas - 2D interactive chip layout canvas.

Supports drop from component library: MIME application/x-qeda-component.

基于 QGraphicsView/QGraphicsScene 实现:
  - 无极缩放 (0.01x - 100x)
  - 平移 (中键拖拽 / 空格+左键)
  - 框选、单选、多选
  - 拖拽移动元件
  - 坐标系统: 场景坐标使用 um (微米), 与设计模型 (米) 转换

Scene coordinates: micrometers (um) for typical chip dimensions.
Design model: meters (SI). Conversion: 1 m = 1e6 um.
"""

from __future__ import annotations

import json
from typing import Any, Callable, Optional

from PySide6.QtCore import (
    Qt,
    QRectF,
    QPointF,
    Signal,
    Slot,
)
from PySide6.QtGui import (
    QWheelEvent,
    QMouseEvent,
    QKeyEvent,
    QPainter,
    QPainterPath,
    QPolygonF,
    QTransform,
    QColor,
    QPen,
    QBrush,
)
from PySide6.QtWidgets import (
    QGraphicsView,
    QGraphicsScene,
    QGraphicsItem,
    QGraphicsRectItem,
    QGraphicsPathItem,
)
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent

from qeda.config import get_config
from qeda.core.events import (
    CanvasSelectionChanged,
    CanvasViewChanged,
    ComponentModifiedEvent,
    get_event_bus,
)
from qeda.core.geometry.generators import (
    generate_component_geometry_result_um,
    generate_component_polygon_um,
    generate_component_polygons_um,
)
from qeda.models.design import Design
from qeda.models.component import ComponentInstance
from qeda.utils.units import from_meters

# Scene coordinates in um. 1 m = 1e6 um.
M_TO_UM = 1e6


def design_to_scene_x(x_m: float) -> float:
    return from_meters(x_m, "um")


def design_to_scene_y(y_m: float) -> float:
    return from_meters(y_m, "um")


def scene_to_design_x(x_um: float) -> float:
    return x_um * 1e-6


def scene_to_design_y(y_um: float) -> float:
    return y_um * 1e-6


class ComponentGraphicsItem(QGraphicsPathItem):
    """
    QGraphicsItem for a single component on the canvas.

    Renders polygon geometry, supports selection, drag.
    Holds reference to ComponentInstance for two-way sync.
    """

    def __init__(
        self,
        instance: ComponentInstance,
        polygons_um: list[list[tuple[float, float]]],
        parent: QGraphicsItem | None = None,
    ) -> None:
        super().__init__(parent)
        self._instance = instance
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setAcceptHoverEvents(True)

        layer_colors = {
            0: QColor(200, 200, 200),
            1: QColor(74, 144, 217),
            2: QColor(231, 76, 60),
            3: QColor(46, 204, 113),
            4: QColor(243, 156, 18),
            5: QColor(155, 89, 182),
        }
        path = QPainterPath()
        for polygon_um in polygons_um:
            if not polygon_um:
                continue
            path.addPolygon(QPolygonF([QPointF(x, y) for x, y in polygon_um]))
        self.setPath(path)
        self._layer_colors = layer_colors

        # Position from instance (convert m -> um)
        pos_x = design_to_scene_x(instance.position_x)
        pos_y = design_to_scene_y(instance.position_y)
        self.setPos(pos_x, pos_y)
        self.setRotation(instance.rotation)
        self.setTransformOriginPoint(self.boundingRect().center())

        self.setZValue(10)
        self._update_brush()

    @property
    def instance(self) -> ComponentInstance:
        return self._instance

    @property
    def instance_id(self) -> str:
        return self._instance.instance_id

    def _update_brush(self) -> None:
        color = self._layer_colors.get(1, QColor(100, 100, 100))
        self.setBrush(QBrush(color, Qt.BrushStyle.SolidPattern))
        self.setPen(QPen(QColor(60, 60, 60), 1, Qt.PenStyle.SolidLine))

    def itemChange(self, change: QGraphicsItem.GraphicsItemChange, value: Any) -> Any:
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedChange:
            self._update_brush()
        elif change == QGraphicsItem.GraphicsItemChange.ItemPositionChange:
            pass  # Allow move
        elif change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            pos = self.pos()
            self._instance.position_x = scene_to_design_x(pos.x())
            self._instance.position_y = scene_to_design_y(pos.y())
            get_event_bus().publish(
                ComponentModifiedEvent(
                    component_id=self._instance.instance_id,
                    changes={
                        "position_x": self._instance.position_x,
                        "position_y": self._instance.position_y,
                    },
                    source="canvas",
                )
            )
        return super().itemChange(change, value)

    def hoverEnterEvent(self, event) -> None:
        self.setPen(QPen(QColor(25, 103, 210), 2, Qt.PenStyle.SolidLine))
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event) -> None:
        self.setPen(QPen(QColor(60, 60, 60), 1, Qt.PenStyle.SolidLine))
        super().hoverLeaveEvent(event)


class GridBackgroundItem(QGraphicsRectItem):
    """Background grid for the chip canvas (optional, improves readability)."""

    def __init__(self, width_um: float, height_um: float, parent: QGraphicsItem | None = None) -> None:
        super().__init__(0, 0, width_um, height_um, parent)
        self.setZValue(-100)
        self.setPen(Qt.PenStyle.NoPen)
        self.setBrush(QBrush(QColor(255, 255, 255)))

    def paint(self, painter: QPainter, option, widget) -> None:
        super().paint(painter, option, widget)
        rect = self.rect()
        painter.setPen(QPen(QColor(230, 230, 230), 1))
        step = 100.0  # 100 um grid
        x = rect.left()
        while x <= rect.right():
            painter.drawLine(int(x), int(rect.top()), int(x), int(rect.bottom()))
            x += step
        y = rect.top()
        while y <= rect.bottom():
            painter.drawLine(int(rect.left()), int(y), int(rect.right()), int(y))
            y += step


def make_placeholder_polygon_um(
    instance: ComponentInstance,
) -> list[tuple[float, float]]:
    """
    Generate a local component polygon in um.

    Kept for compatibility with existing canvas code paths.
    """
    return generate_component_polygon_um(instance)


def make_component_polygons_um(
    instance: ComponentInstance,
) -> list[list[tuple[float, float]]]:
    """Generate local component polygons in um for display/export."""
    return generate_component_polygons_um(instance)


class RouteGraphicsItem(QGraphicsPathItem):
    """Visualize a routing segment polyline on the scene."""

    def __init__(
        self,
        segment,
        points_um: list[tuple[float, float]],
        parent: QGraphicsItem | None = None,
    ) -> None:
        super().__init__(parent)
        self._segment = segment
        path = QPainterPath()
        if points_um:
            path.moveTo(QPointF(points_um[0][0], points_um[0][1]))
            for x, y in points_um[1:]:
                path.lineTo(QPointF(x, y))
        self.setPath(path)
        self.setZValue(2)
        pen_width = max(1.0, float(getattr(segment, "width_um", 10.0)) / 20.0)
        self.setPen(QPen(QColor(52, 152, 219), pen_width, Qt.PenStyle.SolidLine))


class DesignCanvas(QGraphicsView):
    """
    Main 2D design canvas widget.

    Displays design components, routing, supports pan/zoom/select/drag.
    Emits signals and events for integration with DesignViewModel and CodeSynchronizer.
    """

    selection_changed = Signal(list)
    coordinates_changed = Signal(float, float)
    view_changed = Signal(float, float, float)
    component_dropped = Signal(str, float, float)  # definition_id, scene_x_um, scene_y_um

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        cfg = get_config().ui
        self._min_zoom = cfg.canvas_min_zoom
        self._max_zoom = cfg.canvas_max_zoom
        self._current_zoom = 1.0
        self._panning = False
        self._last_pan_pos = QPointF()
        self._design: Optional[Design] = None

        # Scene: default chip size 10mm x 10mm = 10000um x 10000um
        chip_w_um = 10000.0
        chip_h_um = 10000.0
        self._scene = QGraphicsScene(-chip_w_um / 2, -chip_h_um / 2, chip_w_um, chip_h_um)
        self._scene.setBackgroundBrush(QBrush(QColor(250, 251, 252)))
        self.setScene(self._scene)

        # Grid background
        self._grid = GridBackgroundItem(chip_w_um, chip_h_um)
        self._scene.addItem(self._grid)

        # Chip boundary rectangle
        self._chip_boundary = QGraphicsRectItem(0, 0, chip_w_um, chip_h_um)
        self._chip_boundary.setPos(-chip_w_um / 2, -chip_h_um / 2)
        self._chip_boundary.setPen(QPen(QColor(180, 180, 180), 2))
        self._chip_boundary.setBrush(Qt.BrushStyle.NoBrush)
        self._chip_boundary.setZValue(-50)
        self._scene.addItem(self._chip_boundary)

        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setFrameShape(QGraphicsView.Shape.NoFrame)

        self._scene.selectionChanged.connect(self._on_selection_changed)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)

    def wheelEvent(self, event: QWheelEvent) -> None:
        """Zoom with mouse wheel."""
        factor = 1.15
        if event.angleDelta().y() > 0:
            zoom = min(self._current_zoom * factor, self._max_zoom)
        else:
            zoom = max(self._current_zoom / factor, self._min_zoom)
        self._set_zoom(zoom)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.MiddleButton:
            self._panning = True
            self._last_pan_pos = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._panning:
            delta = event.position() - self._last_pan_pos
            self._last_pan_pos = event.position()
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - int(delta.x())
            )
            self.verticalScrollBar().setValue(
                self.verticalScrollBar().value() - int(delta.y())
            )
            event.accept()
            return

        # Update coordinate display in status bar
        scene_pos = self.mapToScene(event.position().toPoint())
        x_um = scene_pos.x()
        y_um = scene_pos.y()
        x_mm = x_um / 1000.0
        y_mm = y_um / 1000.0
        self.coordinates_changed.emit(x_mm, y_mm)

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.MiddleButton:
            self._panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Space:
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Space:
            self.setCursor(Qt.CursorShape.ArrowCursor)
        super().keyReleaseEvent(event)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasFormat("application/x-qeda-component"):
            event.acceptProposedAction()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        if event.mimeData().hasFormat("application/x-qeda-component"):
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        if not event.mimeData().hasFormat("application/x-qeda-component"):
            return
        if not self._design:
            event.ignore()
            return

        data = bytes(event.mimeData().data("application/x-qeda-component")).decode("utf-8")
        try:
            info = json.loads(data)
            definition_id = info.get("definition_id")
            if not definition_id:
                event.ignore()
                return
        except (json.JSONDecodeError, TypeError):
            event.ignore()
            return

        scene_pos = self.mapToScene(event.position().toPoint())
        scene_x = scene_pos.x()
        scene_y = scene_pos.y()

        event.acceptProposedAction()
        self.component_dropped.emit(definition_id, scene_x, scene_y)

    def _set_zoom(self, zoom: float) -> None:
        self._current_zoom = zoom
        self.setTransform(QTransform().scale(zoom, zoom))
        self.view_changed.emit(self._current_zoom, 0.0, 0.0)
        get_event_bus().publish(CanvasViewChanged(zoom=zoom, source="design_canvas"))

    def _on_selection_changed(self) -> None:
        items = self._scene.selectedItems()
        ids = [
            item.instance_id
            for item in items
            if isinstance(item, ComponentGraphicsItem)
        ]
        self.selection_changed.emit(ids)
        get_event_bus().publish(CanvasSelectionChanged(selected_ids=tuple(ids)))

    def load_design(self, design: Design) -> None:
        """Load a design and populate the canvas with component items."""
        self._design = design
        self._clear_design_items()

        for seg in design.routing_segments:
            if not seg.waypoints or len(seg.waypoints) < 2:
                continue
            points_um = [
                (design_to_scene_x(x_m), design_to_scene_y(y_m))
                for x_m, y_m in seg.waypoints
            ]
            self._scene.addItem(RouteGraphicsItem(seg, points_um))

        for comp in design.components:
            polygons_um = make_component_polygons_um(comp)
            item = ComponentGraphicsItem(comp, polygons_um)
            self._scene.addItem(item)

        self._on_selection_changed()

    def _clear_design_items(self) -> None:
        for item in list(self._scene.items()):
            if isinstance(item, (ComponentGraphicsItem, RouteGraphicsItem)):
                self._scene.removeItem(item)
                del item

    def add_component_item(self, instance: ComponentInstance) -> ComponentGraphicsItem:
        """Add a single component to the canvas."""
        polygons_um = make_component_polygons_um(instance)
        item = ComponentGraphicsItem(instance, polygons_um)
        self._scene.addItem(item)
        return item

    def remove_component_item(self, instance_id: str) -> bool:
        """Remove a component from the canvas."""
        for item in self._scene.items():
            if isinstance(item, ComponentGraphicsItem) and item.instance_id == instance_id:
                self._scene.removeItem(item)
                return True
        return False

    def fit_in_view(self) -> None:
        """Fit the chip boundary in view."""
        self.fitInView(
            self._chip_boundary.sceneBoundingRect(),
            Qt.AspectRatioMode.KeepAspectRatio,
        )
        self._current_zoom = self.transform().m11()
        self.view_changed.emit(self._current_zoom, 0.0, 0.0)

    def zoom_in(self) -> None:
        self._set_zoom(min(self._current_zoom * 1.5, self._max_zoom))

    def zoom_out(self) -> None:
        self._set_zoom(max(self._current_zoom / 1.5, self._min_zoom))

    def zoom_reset(self) -> None:
        self._set_zoom(1.0)

    @property
    def design(self) -> Design | None:
        return self._design
