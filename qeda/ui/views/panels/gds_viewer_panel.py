"""
Read-only GDS/OASIS viewer panel.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QPointF, Signal
from PySide6.QtGui import QColor, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QGraphicsScene,
    QGraphicsView,
    QGraphicsPathItem,
    QPushButton,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QSplitter,
)


_LAYER_COLORS = {
    0: QColor("#C8C8C8"),
    10: QColor("#455A64"),
    11: QColor("#9B59B6"),
    12: QColor("#2ECC71"),
    13: QColor("#4A90D9"),
    14: QColor("#E74C3C"),
    20: QColor("#D81B60"),
    21: QColor("#607D8B"),
    24: QColor("#B0BEC5"),
    26: QColor("#795548"),
    27: QColor("#F39C12"),
}


class _FitGraphicsView(QGraphicsView):
    view_state_changed = Signal(float, float, float)

    def __init__(self, scene: QGraphicsScene, parent=None) -> None:
        super().__init__(scene, parent)
        self.setRenderHints(self.renderHints())
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.horizontalScrollBar().valueChanged.connect(self._emit_state)
        self.verticalScrollBar().valueChanged.connect(self._emit_state)

    def wheelEvent(self, event) -> None:
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale(factor, factor)
        self._emit_state()

    def _emit_state(self) -> None:
        self.view_state_changed.emit(
            self.transform().m11(),
            float(self.horizontalScrollBar().value()),
            float(self.verticalScrollBar().value()),
        )

    def apply_view_state(self, zoom: float, h_value: float, v_value: float) -> None:
        self.resetTransform()
        self.scale(zoom, zoom)
        self.horizontalScrollBar().setValue(int(h_value))
        self.verticalScrollBar().setValue(int(v_value))


class GDSViewerPanel(QWidget):
    """Display a read-only overview of a GDS/OASIS layout."""

    view_state_changed = Signal(float, float, float)

    def __init__(self, path: str | Path, parent=None) -> None:
        super().__init__(parent)
        self._path = Path(path)
        self._scene = QGraphicsScene(self)
        self._view = _FitGraphicsView(self._scene)
        self._summary = QLabel()
        self._summary.setWordWrap(True)
        self._layer_list = QListWidget()
        self._layer_items: dict[int, QGraphicsPathItem] = {}
        self._summary_data: dict[str, object] = {}
        self._setup_ui()
        self._view.view_state_changed.connect(self.view_state_changed)
        self.load_file(self._path)

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        top_bar = QHBoxLayout()
        top_bar.addWidget(QLabel(f"只读版图浏览: {self._path.name}"), stretch=1)
        fit_btn = QPushButton("适应窗口")
        fit_btn.clicked.connect(self.fit_in_view)
        top_bar.addWidget(fit_btn)
        layout.addLayout(top_bar)
        layout.addWidget(self._summary)
        self._layer_list.setMaximumWidth(180)
        self._layer_list.itemChanged.connect(self._on_layer_item_changed)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._layer_list)
        splitter.addWidget(self._view)
        splitter.setSizes([180, 820])
        layout.addWidget(splitter, stretch=1)

    def load_file(self, path: Path) -> None:
        import collections
        import gdstk

        self._scene.clear()
        self._layer_list.clear()
        self._layer_items.clear()
        lib = gdstk.read_oas(str(path)) if path.suffix.lower() == ".oas" else gdstk.read_gds(str(path))
        top = max(lib.cells, key=lambda c: len(c.polygons) + len(c.references)) if lib.cells else None
        if top is None:
            self._summary.setText("空版图")
            return

        layer_counter = collections.Counter()
        polygons_by_layer: dict[int, list] = collections.defaultdict(list)
        try:
            raw_polygons = top.get_polygons(apply_repetitions=True, include_paths=True)
        except Exception:
            raw_polygons = [poly.points for poly in top.polygons]
            for poly in top.polygons:
                polygons_by_layer[poly.layer].append(poly.points)
                layer_counter[poly.layer] += 1
        else:
            spec_polys = top.get_polygons(by_spec=True, apply_repetitions=True)
            for (layer, datatype), poly_list in spec_polys.items():
                for pts in poly_list:
                    polygons_by_layer[layer].append(pts)
                layer_counter[(layer, datatype)] += len(poly_list)

        if not polygons_by_layer and raw_polygons:
            polygons_by_layer[1] = raw_polygons

        for layer, poly_list in polygons_by_layer.items():
            path_item = QGraphicsPathItem()
            path_obj = QPainterPath()
            for pts in poly_list:
                if len(pts) < 3:
                    continue
                polygon = QPolygonF([QPointF(float(x), float(y)) for x, y in pts])
                path_obj.addPolygon(polygon)
            path_item.setPath(path_obj)
            color = _LAYER_COLORS.get(layer, QColor("#607D8B"))
            path_item.setPen(QPen(color, 1))
            path_item.setBrush(color.lighter(170))
            self._scene.addItem(path_item)
            self._layer_items[layer] = path_item

        for layer in sorted(self._layer_items):
            item = QListWidgetItem(f"Layer {layer}")
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            item.setData(Qt.ItemDataRole.UserRole, layer)
            item.setForeground(_LAYER_COLORS.get(layer, QColor("#607D8B")))
            self._layer_list.addItem(item)

        bb = top.bounding_box()
        layer_text = ", ".join(
            f"L{layer}/{datatype}:{count}" for (layer, datatype), count in layer_counter.most_common(8)
        )
        bbox_text = (
            f"({bb[0][0]:.2f}, {bb[0][1]:.2f}) - ({bb[1][0]:.2f}, {bb[1][1]:.2f})"
            if bb is not None
            else "N/A"
        )
        self._summary.setText(
            f"Cells: {len(lib.cells)} | Top Cell: {top.name} | "
            f"Polygons: {sum(layer_counter.values())} | References: {len(top.references)} | "
            f"BBox(um): {bbox_text}\n主要层: {layer_text}"
        )
        self._summary_data = {
            "path": str(path),
            "cells": len(lib.cells),
            "top_cell": top.name,
            "polygons": sum(layer_counter.values()),
            "references": len(top.references),
            "bbox": (
                (float(bb[0][0]), float(bb[0][1]), float(bb[1][0]), float(bb[1][1]))
                if bb is not None
                else None
            ),
            "layers": {
                f"{layer}/{datatype}": count
                for (layer, datatype), count in layer_counter.items()
            },
        }
        self.fit_in_view()

    def fit_in_view(self) -> None:
        items_rect = self._scene.itemsBoundingRect()
        if not items_rect.isNull():
            self._view.fitInView(items_rect, Qt.AspectRatioMode.KeepAspectRatio)
            self._view._emit_state()

    def _on_layer_item_changed(self, item: QListWidgetItem) -> None:
        layer = item.data(Qt.ItemDataRole.UserRole)
        if layer not in self._layer_items:
            return
        self._layer_items[layer].setVisible(item.checkState() == Qt.CheckState.Checked)

    def apply_view_state(self, zoom: float, h_value: float, v_value: float) -> None:
        self._view.apply_view_state(zoom, h_value, v_value)

    def set_visible_layers(self, visible_layers: set[int] | None) -> None:
        for i in range(self._layer_list.count()):
            item = self._layer_list.item(i)
            layer = item.data(Qt.ItemDataRole.UserRole)
            state = (
                Qt.CheckState.Checked
                if visible_layers is None or layer in visible_layers
                else Qt.CheckState.Unchecked
            )
            item.setCheckState(state)

    def visible_layers(self) -> set[int]:
        layers: set[int] = set()
        for i in range(self._layer_list.count()):
            item = self._layer_list.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                layer = item.data(Qt.ItemDataRole.UserRole)
                layers.add(int(layer))
        return layers

    def available_layers(self) -> list[int]:
        return sorted(self._layer_items.keys())

    def export_image(self, path: str | Path) -> None:
        from PySide6.QtGui import QImage, QPainter

        rect = self._view.viewport().rect()
        image = QImage(rect.size(), QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.white)
        painter = QPainter(image)
        self._view.render(painter)
        painter.end()
        image.save(str(path))

    @property
    def summary_data(self) -> dict[str, object]:
        return dict(self._summary_data)

