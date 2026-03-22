# -*- coding: utf-8 -*-
"""
InteractiveGdsEditor – 2D drag-and-drop chip layout editor
============================================================
Features:
  - Component palette: drag qubit / coupler / launchpad / resonator / lines onto canvas
  - Select / move / delete components with mouse
  - Interactive routing: click two ports to draw a CPW route
  - Property panel: inspect and edit selected component parameters
  - GDS file loading: parse real .gds files and display on canvas
  - Grid snapping + coordinate readout
  - Undo / redo stack
  - Export canvas as JPG / PDF
  - Every edit emits a signal for code synchronisation
"""

import math
import logging
import json
import os
import time

from PyQt5.QtCore import (
    Qt, QRectF, QPointF, QLineF, QSizeF, pyqtSignal, QMimeData, QSize
)
from PyQt5.QtGui import (
    QPen, QBrush, QColor, QPainter, QFont, QDrag,
    QPixmap, QPainterPath, QPolygonF, QCursor, QTransform, QIcon
)
from PyQt5.QtWidgets import (
    QGraphicsView, QGraphicsScene, QGraphicsItem, QGraphicsRectItem,
    QGraphicsEllipseItem, QGraphicsPathItem, QGraphicsPolygonItem,
    QGraphicsTextItem, QGraphicsLineItem, QGraphicsItemGroup,
    QWidget, QVBoxLayout, QHBoxLayout, QToolBar, QToolButton,
    QLabel, QListWidget, QListWidgetItem, QSplitter, QAction,
    QMenu, QMessageBox, QInputDialog, QSizePolicy, QFrame,
    QApplication, QUndoStack, QUndoCommand, QGraphicsDropShadowEffect,
    QAbstractItemView, QGroupBox, QScrollArea, QTreeWidget, QTreeWidgetItem,
    QHeaderView, QFileDialog, QLineEdit, QSpinBox, QDoubleSpinBox,
    QFormLayout, QTabWidget,
)

logger = logging.getLogger(__name__)

# ================================================================
# Constants
# ================================================================
GRID = 50          # snap grid size (scene units = µm)
PORT_R = 8         # port circle radius
COLORS = {
    'qubit':       QColor('#2196F3'),
    'coupler':     QColor('#E91E63'),
    'launchpad':   QColor('#FF9800'),
    'resonator':   QColor('#4CAF50'),
    'control_line': QColor('#9C27B0'),
    'xy_line':     QColor('#00BCD4'),
    'z_line':      QColor('#795548'),
    'readout_line': QColor('#009688'),
    'airbridge':   QColor('#607D8B'),
    'route':       QColor('#455A64'),
    'port':        QColor('#F44336'),
    'grid':        QColor('#ECECEC'),
    'selected':    QColor('#FFEB3B'),
    'gds_poly':    QColor('#1565C0'),
}


def snap(val, grid=GRID):
    return round(val / grid) * grid


# ================================================================
# Port item (connection point on a component)
# ================================================================
class PortItem(QGraphicsEllipseItem):
    """Small red circle on a component where routes can connect."""

    def __init__(self, name, parent_comp, local_x, local_y):
        super().__init__(-PORT_R, -PORT_R, PORT_R * 2, PORT_R * 2, parent_comp)
        self.port_name = name
        self.parent_comp = parent_comp
        self.setPos(local_x, local_y)
        self.setBrush(QBrush(COLORS['port']))
        self.setPen(QPen(Qt.NoPen))
        self.setZValue(10)
        self.setToolTip(f"Port: {name}")
        self.setAcceptHoverEvents(True)
        self.connected_routes = []

    def scene_center(self):
        return self.scenePos()

    def hoverEnterEvent(self, ev):
        self.setBrush(QBrush(QColor('#FFEB3B')))
        super().hoverEnterEvent(ev)

    def hoverLeaveEvent(self, ev):
        self.setBrush(QBrush(COLORS['port']))
        super().hoverLeaveEvent(ev)


# ================================================================
# Base chip component item
# ================================================================
class ChipComponentItem(QGraphicsItemGroup):
    """Base class for interactive chip components."""

    def __init__(self, comp_type, name, x=0, y=0, params=None):
        super().__init__()
        self.comp_type = comp_type
        self.comp_name = name
        self.comp_params = params or {}
        self.ports = {}  # name -> PortItem

        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
        self.setPos(snap(x), snap(y))
        self.setZValue(5)
        self.setToolTip(f"{comp_type}: {name}")

        self._build_shape()

    def _build_shape(self):
        pass

    def _add_port(self, name, lx, ly):
        p = PortItem(name, self, lx, ly)
        self.ports[name] = p

    def _make_label(self, text, x, y, color=None, size=8):
        txt = QGraphicsTextItem(text)
        txt.setFont(QFont("Consolas", size))
        txt.setDefaultTextColor(color or QColor('#333'))
        txt.setPos(x, y)
        self.addToGroup(txt)
        return txt

    # ---------- Selection highlight ----------
    def paint(self, painter, option, widget=None):
        super().paint(painter, option, widget)
        if self.isSelected():
            br = self.boundingRect().adjusted(-4, -4, 4, 4)
            pen = QPen(COLORS['selected'], 2.5, Qt.DashLine)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(br, 6, 6)

    # ---------- Snapping ----------
    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionChange and self.scene():
            new_pos = value
            sx = snap(new_pos.x())
            sy = snap(new_pos.y())
            return QPointF(sx, sy)
        return super().itemChange(change, value)

    def mouseReleaseEvent(self, ev):
        super().mouseReleaseEvent(ev)
        scene = self.scene()
        if scene and hasattr(scene, 'component_moved'):
            scene.component_moved(self)

    def to_dict(self):
        return {
            'type': self.comp_type,
            'name': self.comp_name,
            'pos_x': self.pos().x(),
            'pos_y': self.pos().y(),
            'params': self.comp_params,
        }


# ================================================================
# Concrete component types
# ================================================================
class QubitItem(ChipComponentItem):
    SIZE = 120

    def _build_shape(self):
        s = self.SIZE
        pen = QPen(COLORS['qubit'], 3)
        brush = QBrush(COLORS['qubit'].lighter(170))
        h = QGraphicsRectItem(-s / 2, -s / 8, s, s / 4)
        h.setPen(pen); h.setBrush(brush)
        self.addToGroup(h)
        v = QGraphicsRectItem(-s / 8, -s / 2, s / 4, s)
        v.setPen(pen); v.setBrush(brush)
        self.addToGroup(v)
        # center dot
        dot = QGraphicsEllipseItem(-6, -6, 12, 12)
        dot.setPen(QPen(Qt.NoPen))
        dot.setBrush(QBrush(COLORS['qubit']))
        self.addToGroup(dot)
        self._make_label(self.comp_name, -s / 3, s / 2 + 4, COLORS['qubit'].darker(130))
        self._add_port('left',   -s / 2, 0)
        self._add_port('right',   s / 2, 0)
        self._add_port('top',     0, -s / 2)
        self._add_port('bottom',  0,  s / 2)


class CouplerItem(ChipComponentItem):
    SIZE = 50

    def _build_shape(self):
        s = self.SIZE
        pen = QPen(COLORS['coupler'], 2)
        brush = QBrush(COLORS['coupler'].lighter(180))
        body = QGraphicsEllipseItem(-s / 2, -s / 2, s, s)
        body.setPen(pen); body.setBrush(brush)
        self.addToGroup(body)
        self._make_label(self.comp_name, -s / 3, s / 2 + 2, COLORS['coupler'].darker(120), 7)
        self._add_port('a', -s / 2, 0)
        self._add_port('b',  s / 2, 0)


class LaunchpadItem(ChipComponentItem):
    W, H = 100, 60

    def _build_shape(self):
        pen = QPen(COLORS['launchpad'], 2)
        brush = QBrush(COLORS['launchpad'].lighter(170))
        body = QGraphicsRectItem(-self.W / 2, -self.H / 2, self.W, self.H)
        body.setPen(pen); body.setBrush(brush)
        self.addToGroup(body)
        # inner pad
        inner = QGraphicsRectItem(-self.W / 4, -self.H / 4, self.W / 2, self.H / 2)
        inner.setPen(QPen(COLORS['launchpad'].darker(110), 1))
        inner.setBrush(QBrush(COLORS['launchpad'].lighter(140)))
        self.addToGroup(inner)
        self._make_label(self.comp_name, -self.W / 3, self.H / 2 + 2, COLORS['launchpad'].darker(120), 7)
        self._add_port('tip', 0, -self.H / 2)
        self._add_port('inner', 0, self.H / 2)


class ResonatorItem(ChipComponentItem):
    W, H = 60, 140

    def _build_shape(self):
        pen = QPen(COLORS['resonator'], 2)
        path = QPainterPath()
        segs = 5
        seg_h = self.H / segs
        for i in range(segs):
            y0 = -self.H / 2 + i * seg_h
            x_off = self.W / 2 if i % 2 == 0 else -self.W / 2
            path.lineTo(x_off, y0 + seg_h / 2)
            path.lineTo(0, y0 + seg_h)
        pi = QGraphicsPathItem(path)
        pi.setPen(pen)
        self.addToGroup(pi)
        self._make_label(self.comp_name, -self.W / 3, self.H / 2 + 2, COLORS['resonator'].darker(120), 7)
        self._add_port('top', 0, -self.H / 2)
        self._add_port('bottom', 0, self.H / 2)


class ControlLineItem(ChipComponentItem):
    W, H = 150, 20

    def _build_shape(self):
        pen = QPen(COLORS['control_line'], 3)
        brush = QBrush(COLORS['control_line'].lighter(180))
        body = QGraphicsRectItem(-self.W / 2, -self.H / 2, self.W, self.H)
        body.setPen(pen); body.setBrush(brush)
        self.addToGroup(body)
        self._make_label(self.comp_name, -self.W / 3, self.H / 2 + 2, COLORS['control_line'].darker(120), 7)
        self._add_port('start', -self.W / 2, 0)
        self._add_port('end',    self.W / 2, 0)


class XYLineItem(ChipComponentItem):
    W, H = 140, 18

    def _build_shape(self):
        pen = QPen(COLORS['xy_line'], 3)
        brush = QBrush(COLORS['xy_line'].lighter(180))
        body = QGraphicsRectItem(-self.W / 2, -self.H / 2, self.W, self.H)
        body.setPen(pen); body.setBrush(brush)
        self.addToGroup(body)
        # Arrow marker at end
        arrow = QPainterPath()
        ax = self.W / 2 - 15
        arrow.moveTo(ax, -self.H)
        arrow.lineTo(self.W / 2, 0)
        arrow.lineTo(ax, self.H)
        ai = QGraphicsPathItem(arrow)
        ai.setPen(QPen(COLORS['xy_line'], 2))
        self.addToGroup(ai)
        self._make_label(self.comp_name, -self.W / 3, self.H / 2 + 2, COLORS['xy_line'].darker(120), 7)
        self._add_port('start', -self.W / 2, 0)
        self._add_port('end',    self.W / 2, 0)


class ZLineItem(ChipComponentItem):
    W, H = 120, 18

    def _build_shape(self):
        pen = QPen(COLORS['z_line'], 3, Qt.DashLine)
        brush = QBrush(COLORS['z_line'].lighter(180))
        body = QGraphicsRectItem(-self.W / 2, -self.H / 2, self.W, self.H)
        body.setPen(pen); body.setBrush(brush)
        self.addToGroup(body)
        self._make_label(self.comp_name, -self.W / 3, self.H / 2 + 2, COLORS['z_line'].darker(120), 7)
        self._add_port('start', -self.W / 2, 0)
        self._add_port('end',    self.W / 2, 0)


class ReadoutLineItem(ChipComponentItem):
    W, H = 160, 20

    def _build_shape(self):
        pen = QPen(COLORS['readout_line'], 3)
        brush = QBrush(COLORS['readout_line'].lighter(180))
        body = QGraphicsRectItem(-self.W / 2, -self.H / 2, self.W, self.H)
        body.setPen(pen); body.setBrush(brush)
        self.addToGroup(body)
        # double line marker
        m = QGraphicsRectItem(-self.W / 2 + 5, -self.H / 2 + 3, self.W - 10, self.H - 6)
        m.setPen(QPen(COLORS['readout_line'].darker(110), 1, Qt.DotLine))
        m.setBrush(QBrush(Qt.NoBrush))
        self.addToGroup(m)
        self._make_label(self.comp_name, -self.W / 3, self.H / 2 + 2, COLORS['readout_line'].darker(120), 7)
        self._add_port('start', -self.W / 2, 0)
        self._add_port('end',    self.W / 2, 0)


class AirbridgeItem(ChipComponentItem):
    SIZE = 40

    def _build_shape(self):
        s = self.SIZE
        pen = QPen(COLORS['airbridge'], 2)
        brush = QBrush(COLORS['airbridge'].lighter(170))
        # Bridge shape (small arch)
        path = QPainterPath()
        path.moveTo(-s / 2, s / 4)
        path.quadTo(0, -s / 2, s / 2, s / 4)
        path.lineTo(s / 2, s / 4 + 5)
        path.quadTo(0, -s / 2 + 5, -s / 2, s / 4 + 5)
        path.closeSubpath()
        pi = QGraphicsPathItem(path)
        pi.setPen(pen); pi.setBrush(brush)
        self.addToGroup(pi)
        self._make_label(self.comp_name, -s / 3, s / 2 + 2, COLORS['airbridge'].darker(120), 6)
        self._add_port('a', -s / 2, s / 4)
        self._add_port('b',  s / 2, s / 4)


# ================================================================
# Route item (CPW line between two ports)
# ================================================================
class RouteItem(QGraphicsPathItem):
    """Right-angle routed CPW line between two ports."""

    def __init__(self, name, port_a, port_b):
        super().__init__()
        self.route_name = name
        self.port_a = port_a
        self.port_b = port_b
        self.setPen(QPen(COLORS['route'], 3))
        self.setZValue(2)
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        port_a.connected_routes.append(self)
        port_b.connected_routes.append(self)
        self.update_path()

    def update_path(self):
        p1 = self.port_a.scene_center()
        p2 = self.port_b.scene_center()
        path = QPainterPath(p1)
        mx = (p1.x() + p2.x()) / 2
        path.lineTo(mx, p1.y())
        path.lineTo(mx, p2.y())
        path.lineTo(p2)
        self.setPath(path)

    def to_dict(self):
        return {
            'name': self.route_name,
            'start_comp': self.port_a.parent_comp.comp_name,
            'start_port': self.port_a.port_name,
            'end_comp':   self.port_b.parent_comp.comp_name,
            'end_port':   self.port_b.port_name,
        }


# ================================================================
# Undo commands
# ================================================================
class AddComponentCmd(QUndoCommand):
    def __init__(self, scene, item, text="Add component"):
        super().__init__(text)
        self.scene = scene
        self.item = item

    def redo(self):
        self.scene.addItem(self.item)
        self.scene._components[self.item.comp_name] = self.item
        self.scene.emit_change('add_component', self.item.to_dict())

    def undo(self):
        self.scene.removeItem(self.item)
        self.scene._components.pop(self.item.comp_name, None)
        self.scene.emit_change('remove_component', {'name': self.item.comp_name})


class RemoveComponentCmd(QUndoCommand):
    def __init__(self, scene, item, text="Remove component"):
        super().__init__(text)
        self.scene = scene
        self.item = item

    def redo(self):
        self.scene.removeItem(self.item)
        self.scene._components.pop(self.item.comp_name, None)
        self.scene.emit_change('remove_component', {'name': self.item.comp_name})

    def undo(self):
        self.scene.addItem(self.item)
        self.scene._components[self.item.comp_name] = self.item
        self.scene.emit_change('add_component', self.item.to_dict())


class AddRouteCmd(QUndoCommand):
    def __init__(self, scene, route, text="Add route"):
        super().__init__(text)
        self.scene = scene
        self.route = route

    def redo(self):
        self.scene.addItem(self.route)
        self.scene._routes[self.route.route_name] = self.route
        self.scene.emit_change('add_route', self.route.to_dict())

    def undo(self):
        self.scene.removeItem(self.route)
        self.scene._routes.pop(self.route.route_name, None)
        self.scene.emit_change('remove_route', {'name': self.route.route_name})


class MoveComponentCmd(QUndoCommand):
    def __init__(self, scene, item, old_pos, new_pos, text="Move component"):
        super().__init__(text)
        self.scene = scene
        self.item = item
        self.old_pos = old_pos
        self.new_pos = new_pos

    def redo(self):
        self.item.setPos(self.new_pos)
        self.scene.emit_change('move_component', {
            'name': self.item.comp_name,
            'pos_x': self.new_pos.x(),
            'pos_y': self.new_pos.y(),
        })

    def undo(self):
        self.item.setPos(self.old_pos)
        self.scene.emit_change('move_component', {
            'name': self.item.comp_name,
            'pos_x': self.old_pos.x(),
            'pos_y': self.old_pos.y(),
        })


# ================================================================
# The Scene
# ================================================================
class ChipScene(QGraphicsScene):
    """Scene that holds all chip components and routes."""

    design_changed = pyqtSignal(str, dict)
    selection_changed_detail = pyqtSignal(object)  # ChipComponentItem or None

    COMP_CLASSES = {
        'qubit':        QubitItem,
        'coupler':      CouplerItem,
        'launchpad':    LaunchpadItem,
        'resonator':    ResonatorItem,
        'control_line': ControlLineItem,
        'xy_line':      XYLineItem,
        'z_line':       ZLineItem,
        'readout_line': ReadoutLineItem,
        'airbridge':    AirbridgeItem,
    }

    def __init__(self, chip_w=10000, chip_h=10000, parent=None):
        super().__init__(parent)
        self.chip_w = chip_w
        self.chip_h = chip_h
        self.setSceneRect(-chip_w / 2 - 500, -chip_h / 2 - 500,
                          chip_w + 1000, chip_h + 1000)
        self._components = {}
        self._routes = {}
        self._counters = {}
        self.undo_stack = QUndoStack(self)
        self._routing_start_port = None

        self.selectionChanged.connect(self._on_selection_changed)

    def _on_selection_changed(self):
        items = self.selectedItems()
        comp = None
        for it in items:
            if isinstance(it, ChipComponentItem):
                comp = it
                break
        self.selection_changed_detail.emit(comp)

    def emit_change(self, action, details):
        self.design_changed.emit(action, details)

    def next_name(self, comp_type):
        self._counters[comp_type] = self._counters.get(comp_type, 0) + 1
        return f"{comp_type}_{self._counters[comp_type]}"

    def add_component(self, comp_type, x=0, y=0, name=None, params=None):
        if name is None:
            name = self.next_name(comp_type)
        cls = self.COMP_CLASSES.get(comp_type)
        if cls is None:
            return None
        item = cls(comp_type, name, x, y, params)
        cmd = AddComponentCmd(self, item, f"Add {comp_type} '{name}'")
        self.undo_stack.push(cmd)
        return item

    def remove_selected(self):
        for item in list(self.selectedItems()):
            if isinstance(item, ChipComponentItem):
                for port in item.ports.values():
                    for r in list(port.connected_routes):
                        self._remove_route_direct(r)
                cmd = RemoveComponentCmd(self, item, f"Remove '{item.comp_name}'")
                self.undo_stack.push(cmd)
            elif isinstance(item, RouteItem):
                self._remove_route_direct(item)

    def _remove_route_direct(self, route):
        if route.port_a:
            route.port_a.connected_routes = [
                r for r in route.port_a.connected_routes if r is not route]
        if route.port_b:
            route.port_b.connected_routes = [
                r for r in route.port_b.connected_routes if r is not route]
        if route.route_name in self._routes:
            self.removeItem(route)
            self._routes.pop(route.route_name, None)
            self.emit_change('remove_route', {'name': route.route_name})

    def component_moved(self, item):
        for port in item.ports.values():
            for r in port.connected_routes:
                r.update_path()
        self.emit_change('move_component', {
            'name': item.comp_name,
            'pos_x': item.pos().x(),
            'pos_y': item.pos().y(),
        })

    def start_routing(self, port):
        self._routing_start_port = port

    def finish_routing(self, port):
        if self._routing_start_port is None:
            return
        if port is self._routing_start_port:
            self._routing_start_port = None
            return
        name = self.next_name('route')
        route = RouteItem(name, self._routing_start_port, port)
        cmd = AddRouteCmd(self, route, f"Route {name}")
        self.undo_stack.push(cmd)
        self._routing_start_port = None

    def drawBackground(self, painter, rect):
        super().drawBackground(painter, rect)
        # Chip outline
        chip_rect = QRectF(-self.chip_w / 2, -self.chip_h / 2, self.chip_w, self.chip_h)
        painter.setPen(QPen(QColor('#AAAAAA'), 2, Qt.DashLine))
        painter.drawRect(chip_rect)
        # Corner marks
        mark = 200
        pen_mark = QPen(QColor('#666'), 1.5)
        painter.setPen(pen_mark)
        for cx, cy in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
            px = cx * self.chip_w / 2
            py = cy * self.chip_h / 2
            painter.drawLine(QPointF(px, py), QPointF(px - cx * mark, py))
            painter.drawLine(QPointF(px, py), QPointF(px, py - cy * mark))

        # Grid (only draw when zoomed in enough)
        view = self.views()[0] if self.views() else None
        if view:
            # Estimate zoom from transform
            sx = view.transform().m11()
            if sx * GRID < 6:
                return  # too dense, skip grid
        pen = QPen(COLORS['grid'], 0.5)
        painter.setPen(pen)
        left = int(rect.left() // GRID) * GRID
        top = int(rect.top() // GRID) * GRID
        right = int(rect.right())
        bottom = int(rect.bottom())
        x = left
        while x <= right:
            painter.drawLine(x, top, x, bottom)
            x += GRID
        y = top
        while y <= bottom:
            painter.drawLine(left, y, right, y)
            y += GRID

    def to_json(self):
        data = {'components': [], 'routes': []}
        for c in self._components.values():
            data['components'].append(c.to_dict())
        for r in self._routes.values():
            data['routes'].append(r.to_dict())
        return data

    # ---------- Load GDS file into scene ----------
    def load_gds_file(self, gds_path):
        """Parse a .gds file using gdspy and render polygons on the canvas."""
        try:
            import gdspy
        except ImportError:
            logger.warning("gdspy not installed; cannot load GDS.")
            return False

        try:
            lib = gdspy.GdsLibrary(infile=gds_path)
        except Exception as e:
            logger.error(f"Failed to load GDS: {e}")
            return False

        count = 0
        for cell_name, cell in lib.cells.items():
            polys = cell.get_polygons(by_spec=True)
            for (layer, dtype), poly_list in polys.items():
                # Pick color by layer
                hue = (layer * 67 + dtype * 37) % 360
                color = QColor.fromHsv(hue, 160, 200)
                pen = QPen(color.darker(120), 1)
                brush = QBrush(color)
                brush.setStyle(Qt.Dense4Pattern)
                for pts in poly_list:
                    if len(pts) < 3:
                        continue
                    polygon = QPolygonF([QPointF(p[0], -p[1]) for p in pts])
                    poly_item = QGraphicsPolygonItem(polygon)
                    poly_item.setPen(pen)
                    poly_item.setBrush(brush)
                    poly_item.setZValue(1)
                    poly_item.setToolTip(f"L{layer}.{dtype} | {cell_name}")
                    self.addItem(poly_item)
                    count += 1

        if count > 0:
            self.setSceneRect(self.itemsBoundingRect().adjusted(-500, -500, 500, 500))
        return count > 0


# ================================================================
# The View
# ================================================================
class ChipView(QGraphicsView):
    """Pannable, zoomable view for the chip scene."""

    mouse_scene_pos = pyqtSignal(float, float)

    ZOOM_MIN = 0.02
    ZOOM_MAX = 20.0

    zoom_changed = pyqtSignal(float)   # current zoom scale factor

    def __init__(self, scene, parent=None):
        super().__init__(scene, parent)
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setViewportUpdateMode(QGraphicsView.SmartViewportUpdate)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self._pan = False
        self._pan_start = QPointF()
        self._routing_mode = False
        self._routing_preview_line = None
        self.fitInView(scene.sceneRect(), Qt.KeepAspectRatio)

    def current_zoom(self) -> float:
        return self.transform().m11()

    def set_routing_mode(self, on):
        self._routing_mode = on
        self.setDragMode(QGraphicsView.NoDrag if on else QGraphicsView.RubberBandDrag)
        self.setCursor(Qt.CrossCursor if on else Qt.ArrowCursor)
        if not on and self._routing_preview_line:
            self.scene().removeItem(self._routing_preview_line)
            self._routing_preview_line = None

    def fit_all(self):
        """Zoom to fit all items in view."""
        items_rect = self.scene().itemsBoundingRect()
        if not items_rect.isEmpty():
            self.fitInView(items_rect.adjusted(-200, -200, 200, 200), Qt.KeepAspectRatio)
            self.zoom_changed.emit(self.current_zoom())

    def fit_selection(self):
        """Zoom to fit the selected items."""
        items = self.scene().selectedItems()
        if not items:
            return
        rect = items[0].sceneBoundingRect()
        for it in items[1:]:
            rect = rect.united(it.sceneBoundingRect())
        self.fitInView(rect.adjusted(-300, -300, 300, 300), Qt.KeepAspectRatio)
        self.zoom_changed.emit(self.current_zoom())

    def wheelEvent(self, ev):
        factor = 1.2 if ev.angleDelta().y() > 0 else 1 / 1.2
        new_zoom = self.current_zoom() * factor
        if new_zoom < self.ZOOM_MIN or new_zoom > self.ZOOM_MAX:
            return
        self.scale(factor, factor)
        self.zoom_changed.emit(self.current_zoom())

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MiddleButton or \
           (ev.button() == Qt.RightButton and not self._routing_mode):
            self._pan = True
            self._pan_start = ev.pos()
            self.setCursor(Qt.ClosedHandCursor)
            return
        if self._routing_mode and ev.button() == Qt.LeftButton:
            scene_pos = self.mapToScene(ev.pos())
            item = self.scene().itemAt(scene_pos, self.transform())
            if isinstance(item, PortItem):
                if self.scene()._routing_start_port is None:
                    self.scene().start_routing(item)
                else:
                    self.scene().finish_routing(item)
                return
        super().mousePressEvent(ev)

    def mouseMoveEvent(self, ev):
        sp = self.mapToScene(ev.pos())
        self.mouse_scene_pos.emit(sp.x(), sp.y())
        if self._pan:
            delta = ev.pos() - self._pan_start
            self._pan_start = ev.pos()
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - delta.x())
            self.verticalScrollBar().setValue(
                self.verticalScrollBar().value() - delta.y())
            return
        # Routing preview line
        if self._routing_mode and self.scene()._routing_start_port is not None:
            start_pt = self.scene()._routing_start_port.scene_center()
            if self._routing_preview_line is None:
                pen = QPen(COLORS['route'], 2, Qt.DashLine)
                self._routing_preview_line = self.scene().addLine(
                    start_pt.x(), start_pt.y(), sp.x(), sp.y(), pen)
                self._routing_preview_line.setZValue(100)
            else:
                self._routing_preview_line.setLine(
                    start_pt.x(), start_pt.y(), sp.x(), sp.y())
        elif self._routing_preview_line:
            self.scene().removeItem(self._routing_preview_line)
            self._routing_preview_line = None
        super().mouseMoveEvent(ev)

    def mouseReleaseEvent(self, ev):
        if self._pan:
            self._pan = False
            self.setCursor(Qt.CrossCursor if self._routing_mode else Qt.ArrowCursor)
            return
        super().mouseReleaseEvent(ev)

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Delete:
            self.scene().remove_selected()
        elif ev.key() == Qt.Key_Z and ev.modifiers() == Qt.ControlModifier:
            self.scene().undo_stack.undo()
        elif ev.key() == Qt.Key_Y and ev.modifiers() == Qt.ControlModifier:
            self.scene().undo_stack.redo()
        elif ev.key() == Qt.Key_0 and ev.modifiers() == Qt.ControlModifier:
            self.fit_all()
        elif ev.key() == Qt.Key_F and ev.modifiers() == Qt.ControlModifier:
            self.fit_selection()
        elif ev.key() == Qt.Key_Escape:
            if self._routing_mode:
                self.scene()._routing_start_port = None
                if self._routing_preview_line:
                    self.scene().removeItem(self._routing_preview_line)
                    self._routing_preview_line = None
        else:
            super().keyPressEvent(ev)

    def dragEnterEvent(self, ev):
        if ev.mimeData().hasText():
            ev.acceptProposedAction()

    def dragMoveEvent(self, ev):
        ev.acceptProposedAction()

    def dropEvent(self, ev):
        comp_type = ev.mimeData().text()
        scene_pos = self.mapToScene(ev.pos())
        self.scene().add_component(comp_type, scene_pos.x(), scene_pos.y())
        ev.acceptProposedAction()


# ================================================================
# Component Palette (drag source)
# ================================================================
class ComponentPalette(QWidget):
    """Palette of component types that can be dragged onto the canvas."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(2)

        title = QLabel("Components")
        title.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        title.setStyleSheet("color: #333; padding: 2px;")
        lay.addWidget(title)

        self.list = QListWidget()
        self.list.setDragEnabled(True)
        self.list.setIconSize(QSize(20, 20))
        self.list.setStyleSheet("""
            QListWidget {
                border: 1px solid #ddd; border-radius: 4px;
                background: #fafafa; font-size: 12px;
            }
            QListWidget::item {
                padding: 6px 8px; margin: 1px 2px; border-radius: 3px;
            }
            QListWidget::item:hover { background: #e3f2fd; }
            QListWidget::item:selected { background: #bbdefb; }
        """)

        components = [
            ('qubit',        'Qubit (Transmon)',    '#2196F3'),
            ('coupler',      'Coupler',             '#E91E63'),
            ('launchpad',    'Launchpad (Pad)',     '#FF9800'),
            ('resonator',    'Resonator',           '#4CAF50'),
            ('xy_line',      'XY Control Line',     '#00BCD4'),
            ('z_line',       'Z Control Line',      '#795548'),
            ('readout_line', 'Readout Line',        '#009688'),
            ('control_line', 'Control Line',        '#9C27B0'),
            ('airbridge',    'Airbridge',           '#607D8B'),
        ]
        for ctype, label, color in components:
            item = QListWidgetItem(f"  {label}")
            item.setData(Qt.UserRole, ctype)
            item.setForeground(QColor(color))
            item.setFont(QFont("Microsoft YaHei", 9))
            # Create a small color swatch icon
            pm = QPixmap(16, 16)
            pm.fill(QColor(color))
            item.setIcon(QIcon(pm))
            self.list.addItem(item)

        self.list.setDragDropMode(QAbstractItemView.DragOnly)
        lay.addWidget(self.list)

        hint = QLabel("Drag component onto canvas")
        hint.setStyleSheet("color: #888; font-size: 10px;")
        hint.setAlignment(Qt.AlignCenter)
        lay.addWidget(hint)

        self.list.startDrag = self._start_drag

    def _start_drag(self, actions):
        item = self.list.currentItem()
        if item is None:
            return
        comp_type = item.data(Qt.UserRole)
        drag = QDrag(self.list)
        mime = QMimeData()
        mime.setText(comp_type)
        drag.setMimeData(mime)
        pm = QPixmap(60, 24)
        pm.fill(QColor(item.foreground().color()))
        drag.setPixmap(pm)
        drag.exec_(Qt.CopyAction)


# ================================================================
# Property Panel (inspect / edit selected component)
# ================================================================
class PropertyPanel(QWidget):
    """Displays and allows inline editing of selected component properties."""

    param_changed = pyqtSignal(str, str, object)  # comp_name, param_name, new_value

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(2)

        title = QLabel("Properties")
        title.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        title.setStyleSheet("color: #333; padding: 2px;")
        lay.addWidget(title)

        self._info_label = QLabel("No selection")
        self._info_label.setStyleSheet("color: #888; padding: 4px; font-size: 11px;")
        self._info_label.setWordWrap(True)
        lay.addWidget(self._info_label)

        self._tree = QTreeWidget()
        self._tree.setHeaderLabels(["Property", "Value"])
        self._tree.header().setSectionResizeMode(QHeaderView.Stretch)
        self._tree.setStyleSheet("""
            QTreeWidget {
                border: 1px solid #ddd; border-radius: 4px;
                background: #fafafa; font-size: 11px;
            }
            QTreeWidget::item { padding: 3px 0; }
            QTreeWidget::item:selected { background: #D6EAFF; }
        """)
        self._tree.setAlternatingRowColors(True)
        self._tree.itemChanged.connect(self._on_item_edited)
        lay.addWidget(self._tree)
        self._current_comp = None
        self._editable_items = {}  # QTreeWidgetItem -> (param_type, param_name)

    def show_component(self, comp):
        """Display the properties of a component."""
        self._tree.blockSignals(True)
        self._tree.clear()
        self._editable_items.clear()
        self._current_comp = comp
        if comp is None:
            self._info_label.setText("No selection")
            self._tree.blockSignals(False)
            return

        self._info_label.setText(f"{comp.comp_type.upper()}: {comp.comp_name}")

        # Basic info (position is editable)
        basic = QTreeWidgetItem(self._tree, ["Basic Info", ""])
        basic.setExpanded(True)
        QTreeWidgetItem(basic, ["Type", comp.comp_type])
        QTreeWidgetItem(basic, ["Name", comp.comp_name])

        item_x = QTreeWidgetItem(basic, ["X (µm)", f"{comp.pos().x():.0f}"])
        item_x.setFlags(item_x.flags() | Qt.ItemIsEditable)
        self._editable_items[id(item_x)] = ("pos", "pos_x")

        item_y = QTreeWidgetItem(basic, ["Y (µm)", f"{comp.pos().y():.0f}"])
        item_y.setFlags(item_y.flags() | Qt.ItemIsEditable)
        self._editable_items[id(item_y)] = ("pos", "pos_y")

        # Ports (read-only)
        if comp.ports:
            ports_node = QTreeWidgetItem(self._tree, ["Ports", f"({len(comp.ports)})"])
            ports_node.setExpanded(True)
            for pname, port in comp.ports.items():
                sp = port.scenePos()
                QTreeWidgetItem(ports_node, [pname, f"({sp.x():.0f}, {sp.y():.0f})"])
                for r in port.connected_routes:
                    QTreeWidgetItem(ports_node, [f"  → {r.route_name}", ""])

        # Custom params (editable)
        if comp.comp_params:
            params_node = QTreeWidgetItem(self._tree, ["Parameters", ""])
            params_node.setExpanded(True)
            for k, v in comp.comp_params.items():
                item = QTreeWidgetItem(params_node, [str(k), str(v)])
                item.setFlags(item.flags() | Qt.ItemIsEditable)
                self._editable_items[id(item)] = ("param", str(k))

        self._tree.blockSignals(False)

    def _on_item_edited(self, item, column):
        """Handle inline edits from the tree widget."""
        if column != 1 or self._current_comp is None:
            return
        key = id(item)
        info = self._editable_items.get(key)
        if info is None:
            return

        ptype, pname = info
        raw = item.text(1).strip()
        comp = self._current_comp
        try:
            value = float(raw) if '.' in raw else int(raw)
        except ValueError:
            value = raw

        if ptype == "pos":
            if pname == "pos_x":
                comp.setPos(snap(float(value)), comp.pos().y())
            elif pname == "pos_y":
                comp.setPos(comp.pos().x(), snap(float(value)))
            scene = comp.scene()
            if scene and hasattr(scene, 'component_moved'):
                scene.component_moved(comp)
        elif ptype == "param":
            comp.comp_params[pname] = value

        self.param_changed.emit(comp.comp_name, pname, value)


# ================================================================
# Main widget: combines palette + canvas + toolbar + property panel
# ================================================================
class InteractiveGdsEditor(QWidget):
    """Top-level interactive GDS editor widget.

    Signals:
        design_changed(action: str, details: dict)
            Emitted on every design modification for code sync.
    """

    design_changed = pyqtSignal(str, dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ── Toolbar ──
        tb = QToolBar()
        tb.setIconSize(QSize(16, 16))
        tb.setStyleSheet(
            "QToolBar { background: #f5f5f5; border-bottom: 1px solid #ddd; "
            "padding: 2px; spacing: 2px; }")

        self.btn_select = self._make_btn("🖱 Select", True, True)
        self.btn_select.clicked.connect(lambda: self._set_mode('select'))
        tb.addWidget(self.btn_select)

        self.btn_route = self._make_btn("🔗 Route", True)
        self.btn_route.clicked.connect(lambda: self._set_mode('route'))
        tb.addWidget(self.btn_route)

        tb.addSeparator()

        tb.addWidget(self._make_btn("↩ Undo", False, False,
                                     lambda: self.scene.undo_stack.undo()))
        tb.addWidget(self._make_btn("↪ Redo", False, False,
                                     lambda: self.scene.undo_stack.redo()))

        tb.addSeparator()

        tb.addWidget(self._make_btn("🗑 Delete", False, False,
                                     lambda: self.scene.remove_selected()))
        tb.addWidget(self._make_btn("⊞ Fit", False, False, self._fit_view))

        tb.addSeparator()

        # Export buttons
        tb.addWidget(self._make_btn("📷 JPG", False, False, self._export_jpg))
        tb.addWidget(self._make_btn("📄 PDF", False, False, self._export_pdf))

        tb.addSeparator()

        # Load GDS
        tb.addWidget(self._make_btn("📂 Load GDS", False, False, self._load_gds))

        tb.addSeparator()

        # Auto Layout & Route
        tb.addWidget(self._make_btn("⊞ Auto Layout", False, False, self._auto_layout))
        tb.addWidget(self._make_btn("⤳ Auto Route", False, False, self._auto_route))

        tb.addSeparator()

        # Status + coordinate display
        self.status = QLabel("Select mode")
        self.status.setStyleSheet("color: #555; padding: 0 6px; font-size: 11px;")
        tb.addWidget(self.status)

        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        tb.addWidget(spacer)

        self.zoom_label = QLabel("100%")
        self.zoom_label.setStyleSheet(
            "color: #666; font-family: Consolas; font-size: 11px; "
            "padding: 2px 6px; background: #F5F5F5; border-radius: 3px;")
        tb.addWidget(self.zoom_label)

        self.coord_label = QLabel("X: 0  Y: 0")
        self.coord_label.setStyleSheet(
            "color: #0D47A1; font-family: Consolas; font-size: 11px; "
            "padding: 2px 8px; background: #E3F2FD; border-radius: 3px;")
        tb.addWidget(self.coord_label)

        layout.addWidget(tb)

        # ── Main body: palette | canvas | properties ──
        body_splitter = QSplitter(Qt.Horizontal)

        # Left: Component palette
        self.palette = ComponentPalette()
        self.palette.setMinimumWidth(140)
        self.palette.setMaximumWidth(220)
        body_splitter.addWidget(self.palette)

        # Center: Canvas
        self.scene = ChipScene()
        self.scene.design_changed.connect(self._on_design_changed)
        self.view = ChipView(self.scene)
        self.view.mouse_scene_pos.connect(self._on_mouse_pos)
        self.view.zoom_changed.connect(self._on_zoom_changed)
        body_splitter.addWidget(self.view)

        # Right: Property panel
        self.prop_panel = PropertyPanel()
        self.prop_panel.setMinimumWidth(160)
        self.prop_panel.setMaximumWidth(260)
        self.scene.selection_changed_detail.connect(self.prop_panel.show_component)
        body_splitter.addWidget(self.prop_panel)

        body_splitter.setSizes([180, 600, 200])
        body_splitter.setStretchFactor(0, 0)
        body_splitter.setStretchFactor(1, 1)
        body_splitter.setStretchFactor(2, 0)
        layout.addWidget(body_splitter, stretch=1)

    def _make_btn(self, text, checkable=False, checked=False, handler=None):
        btn = QToolButton()
        btn.setText(text)
        btn.setCheckable(checkable)
        btn.setChecked(checked)
        btn.setStyleSheet(
            "QToolButton { padding: 3px 8px; border: 1px solid #ccc; "
            "border-radius: 3px; background: white; font-size: 11px; }"
            "QToolButton:checked { background: #BBDEFB; border-color: #2196F3; }"
            "QToolButton:hover { background: #E3F2FD; }"
            "QToolButton:pressed { background: #90CAF9; }")
        if handler:
            btn.clicked.connect(handler)
        return btn

    def _set_mode(self, mode):
        if mode == 'select':
            self.btn_select.setChecked(True)
            self.btn_route.setChecked(False)
            self.view.set_routing_mode(False)
            self.status.setText("Select mode – click to select, drag to move")
        else:
            self.btn_select.setChecked(False)
            self.btn_route.setChecked(True)
            self.view.set_routing_mode(True)
            self.status.setText("Route mode – click two ports to connect")

    def _fit_view(self):
        self.view.fitInView(self.scene.sceneRect(), Qt.KeepAspectRatio)

    def _on_mouse_pos(self, x, y):
        self.coord_label.setText(f"X: {x:.0f}  Y: {y:.0f} µm")

    def _on_zoom_changed(self, scale):
        pct = scale * 100
        self.zoom_label.setText(f"{pct:.0f}%")

    def _on_design_changed(self, action, details):
        n_comps = len(self.scene._components)
        n_routes = len(self.scene._routes)
        self.status.setText(f"{action} | {n_comps} components, {n_routes} routes")
        self.design_changed.emit(action, details)

    # ── Export JPG ──
    def _export_jpg(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export as JPG", "", "JPEG Images (*.jpg);;All Files (*)")
        if not path:
            return
        if not path.lower().endswith(('.jpg', '.jpeg')):
            path += '.jpg'
        self._render_scene_to_file(path, "JPEG")

    # ── Export PDF ──
    def _export_pdf(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export as PDF", "", "PDF Documents (*.pdf);;All Files (*)")
        if not path:
            return
        if not path.lower().endswith('.pdf'):
            path += '.pdf'
        try:
            from PyQt5.QtCore import QMarginsF, QSizeF as QSF
            from PyQt5.QtGui import QPageSize, QPageLayout
            from PyQt5.QtPrintSupport import QPrinter

            printer = QPrinter(QPrinter.HighResolution)
            printer.setOutputFormat(QPrinter.PdfFormat)
            printer.setOutputFileName(path)
            page_size = QPageSize(QPageSize.A3)
            printer.setPageLayout(QPageLayout(page_size, QPageLayout.Landscape,
                                              QMarginsF(10, 10, 10, 10)))

            painter = QPainter()
            painter.begin(printer)
            self.scene.render(painter)
            # Footer
            painter.setFont(QFont("Microsoft YaHei", 8))
            rect = painter.viewport()
            painter.drawText(rect.left() + 20, rect.bottom() - 10,
                             f"GJ-QEDA | {time.strftime('%Y-%m-%d %H:%M')}")
            painter.end()
            self.status.setText(f"Exported PDF: {path}")
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", str(e))

    def _render_scene_to_file(self, path, fmt):
        """Render scene to an image file."""
        rect = self.scene.sceneRect()
        w = max(1, int(rect.width()))
        h = max(1, int(rect.height()))
        # Limit size to avoid memory issues
        max_dim = 4000
        if w > max_dim or h > max_dim:
            ratio = min(max_dim / w, max_dim / h)
            w = int(w * ratio)
            h = int(h * ratio)
        pixmap = QPixmap(w, h)
        pixmap.fill(Qt.white)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        self.scene.render(painter)
        painter.end()
        pixmap.save(path, fmt, 95)
        self.status.setText(f"Exported: {path}")

    # ── Load GDS ──
    def _load_gds(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Load GDS File", "", "GDS Files (*.gds);;All Files (*)")
        if not path:
            return
        ok = self.scene.load_gds_file(path)
        if ok:
            self._fit_view()
            self.status.setText(f"Loaded GDS: {os.path.basename(path)}")
        else:
            QMessageBox.warning(self, "Load Failed",
                                "Could not parse the GDS file. Make sure gdspy is installed.")

    # ── Auto Layout ──
    def _auto_layout(self):
        """Run force-directed auto-layout on all movable components."""
        try:
            from routing.auto_placement import (
                ForceDirectedPlacer, PlacementNode, PlacementEdge
            )
        except ImportError:
            QMessageBox.warning(self, "Auto Layout",
                                "Auto-placement module not available.")
            return

        comps = getattr(self.scene, '_components', {})
        if not comps:
            QMessageBox.information(self, "Auto Layout", "No components on canvas.")
            return

        nodes = []
        for name, item in comps.items():
            pos = item.scenePos()
            br = item.boundingRect()
            nodes.append(PlacementNode(
                name=name, x=pos.x(), y=pos.y(),
                width=br.width(), height=br.height(),
            ))

        edges = []
        for route in getattr(self.scene, '_routes', {}).values():
            pa = getattr(route, 'port_a', None)
            pb = getattr(route, 'port_b', None)
            if pa and pb:
                src_name = getattr(pa.parent_comp, 'comp_name', '') if pa.parent_comp else ''
                dst_name = getattr(pb.parent_comp, 'comp_name', '') if pb.parent_comp else ''
                if src_name and dst_name and src_name != dst_name:
                    edges.append(PlacementEdge(src=src_name, dst=dst_name))

        placer = ForceDirectedPlacer()
        result = placer.place(nodes, edges)

        for name, (x, y) in result.positions.items():
            item = comps.get(name)
            if item:
                item.setPos(snap(x), snap(y))

        self.status.setText(f"Auto Layout done ({result.iterations} iterations, cost={result.cost:.0f})")
        self.design_changed.emit("auto_layout", {"positions": result.positions})

    def _auto_route(self):
        """Run smart routing on all unrouted connections."""
        try:
            from routing.smart_router import RoutingEngine, RoutingMethod, RoutePoint
        except ImportError:
            QMessageBox.warning(self, "Auto Route",
                                "Smart routing module not available.")
            return

        comps = getattr(self.scene, '_components', {})
        if len(comps) < 2:
            QMessageBox.information(self, "Auto Route", "Need at least 2 components.")
            return

        self.status.setText("Auto routing...")
        QApplication.processEvents()

        engine = RoutingEngine(
            chip_width=getattr(self.scene, 'chip_w', 20000),
            chip_height=getattr(self.scene, 'chip_h', 20000),
        )

        already_routed = set()
        for route in self.scene._routes.values():
            pa, pb = route.port_a, route.port_b
            if pa and pb and pa.parent_comp and pb.parent_comp:
                key = tuple(sorted([
                    f"{pa.parent_comp.comp_name}.{pa.port_name}",
                    f"{pb.parent_comp.comp_name}.{pb.port_name}",
                ]))
                already_routed.add(key)

        unrouted_pairs = []
        for name, item in comps.items():
            if getattr(item, 'comp_type', '') != 'coupler':
                continue
            ports = list(item.ports.values())
            if len(ports) < 2:
                continue
            pa, pb = ports[0], ports[1]
            if not pa.connected_routes and not pb.connected_routes:
                neighbors = self._find_nearest_ports(pa, pb, comps, name)
                if neighbors:
                    unrouted_pairs.extend(neighbors)

        for comp_a, port_a, comp_b, port_b in unrouted_pairs:
            if not comp_a or not comp_b:
                continue
            key = tuple(sorted([
                f"{comp_a.comp_name}.{port_a.port_name}",
                f"{comp_b.comp_name}.{port_b.port_name}",
            ]))
            if key in already_routed:
                continue

            route_name = self.scene.next_name('route')
            route_item = RouteItem(route_name, port_a, port_b)
            cmd = AddRouteCmd(self.scene, route_item, f"Auto Route {route_name}")
            self.scene.undo_stack.push(cmd)
            already_routed.add(key)

        routed_count = len(already_routed)
        self.status.setText(f"Auto Route: {routed_count} routes created")
        self.design_changed.emit("auto_route", {"routes_created": routed_count})

    @staticmethod
    def _find_nearest_ports(coupler_port_a, coupler_port_b, comps, coupler_name):
        """Find the nearest component ports to a coupler's two ports."""
        import math
        results = []
        for port in (coupler_port_a, coupler_port_b):
            center = port.scene_center()
            best_dist = float('inf')
            best_port = None
            best_comp = None
            for cname, comp in comps.items():
                if cname == coupler_name:
                    continue
                for p in comp.ports.values():
                    pc = p.scene_center()
                    d = math.hypot(pc.x() - center.x(), pc.y() - center.y())
                    if d < best_dist:
                        best_dist = d
                        best_port = p
                        best_comp = comp
            if best_port and best_comp:
                results.append((port.parent_comp, port, best_comp, best_port))
        return results

    # ── Public API ──
    def get_design_json(self):
        return self.scene.to_json()

    def clear(self):
        self.scene.clear()
        self.scene._components.clear()
        self.scene._routes.clear()
