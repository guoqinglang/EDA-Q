"""
Side-by-side comparison panel for two read-only GDS/OASIS layouts.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QSplitter,
    QLabel,
    QCheckBox,
    QPushButton,
    QHBoxLayout,
    QFileDialog,
    QListWidget,
    QListWidgetItem,
)

from qeda.ui.views.panels.gds_viewer_panel import GDSViewerPanel


class GDSComparePanel(QWidget):
    """Display two GDS viewers side-by-side for visual comparison."""

    def __init__(self, left_path: str | Path, right_path: str | Path, parent=None) -> None:
        super().__init__(parent)
        self._left_path = Path(left_path)
        self._right_path = Path(right_path)
        self._syncing = False
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        self._title = QLabel(
            f"版图对比: 左侧 `{self._left_path.name}` / 右侧 `{self._right_path.name}`"
        )
        layout.addWidget(self._title)
        toolbar = QHBoxLayout()
        self._sync_check = QCheckBox("同步缩放/同步平移")
        self._sync_check.setChecked(True)
        toolbar.addWidget(self._sync_check)
        self._diff_layers_check = QCheckBox("高亮差异层（仅显示不一致层）")
        self._diff_layers_check.stateChanged.connect(self._on_diff_layers_toggled)
        toolbar.addWidget(self._diff_layers_check)
        align_btn = QPushButton("中心对齐")
        align_btn.clicked.connect(self._center_align_views)
        toolbar.addWidget(align_btn)
        fit_btn = QPushButton("BBox对齐")
        fit_btn.clicked.connect(self._fit_both_views)
        toolbar.addWidget(fit_btn)
        export_btn = QPushButton("导出对比报告")
        export_btn.clicked.connect(self._export_report)
        toolbar.addWidget(export_btn)
        export_img_btn = QPushButton("导出对比截图")
        export_img_btn.clicked.connect(self._export_screenshot)
        toolbar.addWidget(export_img_btn)
        toolbar.addStretch(1)
        layout.addLayout(toolbar)
        self._diff_summary = QLabel()
        self._diff_summary.setWordWrap(True)
        layout.addWidget(self._diff_summary)
        self._diff_layer_list = QListWidget()
        self._diff_layer_list.itemClicked.connect(self._on_diff_layer_clicked)
        layout.addWidget(self._diff_layer_list)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self._left_viewer = GDSViewerPanel(self._left_path, self)
        self._right_viewer = GDSViewerPanel(self._right_path, self)
        self._left_viewer.view_state_changed.connect(self._on_left_view_changed)
        self._right_viewer.view_state_changed.connect(self._on_right_view_changed)
        splitter.addWidget(self._left_viewer)
        splitter.addWidget(self._right_viewer)
        splitter.setSizes([700, 700])
        layout.addWidget(splitter, stretch=1)
        self._update_diff_summary()

    def _format_bbox(self, bbox) -> str:
        if not bbox:
            return "N/A"
        return f"({bbox[0]:.1f}, {bbox[1]:.1f}) - ({bbox[2]:.1f}, {bbox[3]:.1f})"

    def _update_diff_summary(self) -> None:
        left = self._left_viewer.summary_data
        right = self._right_viewer.summary_data
        left_layers = left.get("layers", {}) if isinstance(left, dict) else {}
        right_layers = right.get("layers", {}) if isinstance(right, dict) else {}
        only_left = sorted(set(left_layers) - set(right_layers))
        only_right = sorted(set(right_layers) - set(left_layers))
        shared = sorted(set(left_layers) & set(right_layers))
        left_layer_total = sum(int(v) for v in left_layers.values()) if isinstance(left_layers, dict) else 0
        right_layer_total = sum(int(v) for v in right_layers.values()) if isinstance(right_layers, dict) else 0
        left_polygons = int(left.get("polygons", 0))
        right_polygons = int(right.get("polygons", 0))
        left_refs = int(left.get("references", 0))
        right_refs = int(right.get("references", 0))
        polygon_ratio = (right_polygons / left_polygons) if left_polygons else 0.0
        ref_ratio = (right_refs / left_refs) if left_refs else 0.0
        lines = [
            f"左: polygons={left_polygons} refs={left_refs} bbox={self._format_bbox(left.get('bbox'))}",
            f"右: polygons={right_polygons} refs={right_refs} bbox={self._format_bbox(right.get('bbox'))}",
            f"差值: polygons={right_polygons - left_polygons} / refs={right_refs - left_refs} / layer_count_delta={right_layer_total - left_layer_total}",
            f"比例: polygon_ratio={polygon_ratio:.2f} / ref_ratio={ref_ratio:.2f}",
            f"公共层: {', '.join(shared[:10]) if shared else '无'}",
            f"仅左侧层: {', '.join(only_left[:10]) if only_left else '无'}",
            f"仅右侧层: {', '.join(only_right[:10]) if only_right else '无'}",
        ]
        self._diff_summary.setText("\n".join(lines))
        self._diff_layer_list.clear()
        for layer_key in only_left + only_right:
            item = QListWidgetItem(layer_key)
            item.setToolTip(f"仅在一侧出现: {layer_key}")
            self._diff_layer_list.addItem(item)

    def _on_left_view_changed(self, zoom: float, h_value: float, v_value: float) -> None:
        if not self._sync_check.isChecked() or self._syncing:
            return
        self._syncing = True
        try:
            self._right_viewer.apply_view_state(zoom, h_value, v_value)
        finally:
            self._syncing = False

    def _on_right_view_changed(self, zoom: float, h_value: float, v_value: float) -> None:
        if not self._sync_check.isChecked() or self._syncing:
            return
        self._syncing = True
        try:
            self._left_viewer.apply_view_state(zoom, h_value, v_value)
        finally:
            self._syncing = False

    def _on_diff_layers_toggled(self) -> None:
        left = self._left_viewer.summary_data
        right = self._right_viewer.summary_data
        left_layers = {
            int(str(k).split("/")[0]) for k in (left.get("layers", {}) or {}).keys()
        }
        right_layers = {
            int(str(k).split("/")[0]) for k in (right.get("layers", {}) or {}).keys()
        }
        if self._diff_layers_check.isChecked():
            diff_layers = (left_layers - right_layers) | (right_layers - left_layers)
            self._left_viewer.set_visible_layers(diff_layers)
            self._right_viewer.set_visible_layers(diff_layers)
        else:
            self._left_viewer.set_visible_layers(None)
            self._right_viewer.set_visible_layers(None)

    def _on_diff_layer_clicked(self, item: QListWidgetItem) -> None:
        text = item.text()
        try:
            layer = int(str(text).split("/")[0])
        except Exception:
            return
        self._left_viewer.set_visible_layers({layer})
        self._right_viewer.set_visible_layers({layer})

    def _center_align_views(self) -> None:
        self._left_viewer.fit_in_view()
        self._right_viewer.fit_in_view()

    def _fit_both_views(self) -> None:
        self._left_viewer.fit_in_view()
        self._right_viewer.fit_in_view()

    def _build_report_text(self) -> str:
        left = self._left_viewer.summary_data
        right = self._right_viewer.summary_data
        left_layers = left.get("layers", {}) if isinstance(left, dict) else {}
        right_layers = right.get("layers", {}) if isinstance(right, dict) else {}
        only_left = sorted(set(left_layers) - set(right_layers))
        only_right = sorted(set(right_layers) - set(left_layers))
        shared = sorted(set(left_layers) & set(right_layers))
        left_polygons = int(left.get("polygons", 0))
        right_polygons = int(right.get("polygons", 0))
        left_refs = int(left.get("references", 0))
        right_refs = int(right.get("references", 0))
        polygon_ratio = (right_polygons / left_polygons) if left_polygons else 0.0
        ref_ratio = (right_refs / left_refs) if left_refs else 0.0
        return "\n".join(
            [
                "## GDS 对比报告",
                "",
                f"左侧文件: {left.get('path', '')}",
                f"右侧文件: {right.get('path', '')}",
                "",
                f"左侧 polygons: {left_polygons}",
                f"右侧 polygons: {right_polygons}",
                f"polygon ratio: {polygon_ratio:.4f}",
                "",
                f"左侧 refs: {left_refs}",
                f"右侧 refs: {right_refs}",
                f"ref ratio: {ref_ratio:.4f}",
                "",
                f"左侧 bbox: {self._format_bbox(left.get('bbox'))}",
                f"右侧 bbox: {self._format_bbox(right.get('bbox'))}",
                "",
                f"公共层: {', '.join(shared) if shared else '无'}",
                f"仅左侧层: {', '.join(only_left) if only_left else '无'}",
                f"仅右侧层: {', '.join(only_right) if only_right else '无'}",
            ]
        )

    def _export_report(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "导出对比报告",
            f"{self._left_path.stem}_vs_{self._right_path.stem}.md",
            "Markdown (*.md);;文本文件 (*.txt)",
        )
        if not path:
            return
        Path(path).write_text(self._build_report_text(), encoding="utf-8")

    def _export_screenshot(self) -> None:
        base, _ = QFileDialog.getSaveFileName(
            self,
            "导出对比截图",
            f"{self._left_path.stem}_vs_{self._right_path.stem}.png",
            "PNG 图片 (*.png)",
        )
        if not base:
            return
        output = Path(base)
        left_path = output.with_name(f"{output.stem}_left{output.suffix}")
        right_path = output.with_name(f"{output.stem}_right{output.suffix}")
        self._left_viewer.export_image(left_path)
        self._right_viewer.export_image(right_path)

