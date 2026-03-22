"""
尺寸标注系统 (Dimension Annotation Overlay)
=============================================
在 GDS 版图上叠加 CAD 风格的尺寸标注线，显示各组件的宽度、高度、间距等。
支持随缩放/平移实时更新。

标注类型:
    - 组件边界框 (Qubit, Coupling Line, Chip)
    - 芯片总尺寸
    - 组件间距
"""

import math
import logging
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from PyQt5.QtWidgets import QWidget
from PyQt5.QtCore import Qt, QPointF, QRectF
from PyQt5.QtGui import (
    QPainter, QPen, QColor, QFont, QFontMetrics,
    QPainterPath, QBrush, QPolygonF
)

logger = logging.getLogger(__name__)


# ── Data Structures ──────────────────────────────────────────────

@dataclass
class DimensionLine:
    """一条尺寸标注线"""
    # 物理坐标 (μm)
    x1: float
    y1: float
    x2: float
    y2: float
    label: str = ""           # 标注文字 (e.g. "5000 μm")
    category: str = "general" # chip / qubit / coupling / distance
    component_name: str = ""  # 关联组件名
    side: str = "top"         # 标注放置位置: top / bottom / left / right / outer_top / outer_right


@dataclass
class ComponentBox:
    """组件边界框 + 标注信息"""
    name: str
    category: str  # qubit / chip / coupling / readout / control
    x_min: float
    y_min: float
    x_max: float
    y_max: float

    @property
    def width(self):
        return self.x_max - self.x_min

    @property
    def height(self):
        return self.y_max - self.y_min

    @property
    def center_x(self):
        return (self.x_min + self.x_max) / 2

    @property
    def center_y(self):
        return (self.y_min + self.y_max) / 2


# ── DimensionAnnotator — Extract dimensions from Design ──────────

class DimensionAnnotator:
    """
    从 Design 对象中提取组件尺寸信息，生成标注数据。
    """

    def __init__(self):
        self._component_boxes: List[ComponentBox] = []
        self._dimension_lines: List[DimensionLine] = []
        self._chip_bbox: Optional[Tuple[float, float, float, float]] = None

    @property
    def component_boxes(self) -> List[ComponentBox]:
        return self._component_boxes

    @property
    def dimension_lines(self) -> List[DimensionLine]:
        return self._dimension_lines

    def extract_from_design(self, design):
        """
        从 Design 对象提取所有尺寸标注。
        
        Args:
            design: api.design.Design 实例
        """
        self._component_boxes.clear()
        self._dimension_lines.clear()
        self._chip_bbox = None

        if not design or not hasattr(design, 'gds'):
            return

        try:
            gds = design.gds
            # 确保 GDS 已绘制
            if not hasattr(gds, 'cell') or gds.cell is None:
                gds.draw_gds()

            # 提取整体边界
            bbox = gds.get_gds_bounding_box()
            if bbox and None not in bbox:
                min_c, max_c = bbox
                self._chip_bbox = (float(min_c[0]), float(min_c[1]),
                                   float(max_c[0]), float(max_c[1]))
                # 芯片总尺寸标注
                self._add_overall_dimensions()

            # 提取各组件边界框
            self._extract_component_boxes(gds)

            # 为 Qubit 生成尺寸标注
            self._generate_qubit_dimensions()

            # 生成组件间距标注 (选取相邻 Qubit 对)
            self._generate_distance_dimensions()

        except Exception as e:
            logger.warning(f"Dimension extraction failed: {e}")

    def _add_overall_dimensions(self):
        """添加芯片总尺寸标注"""
        if not self._chip_bbox:
            return
        x0, y0, x1, y1 = self._chip_bbox
        w = x1 - x0
        h = y1 - y0

        # 底部: 总宽度
        self._dimension_lines.append(DimensionLine(
            x1=x0, y1=y0, x2=x1, y2=y0,
            label=self._format_dim(w),
            category="chip", component_name="chip_width",
            side="outer_bottom"
        ))
        # 左侧: 总高度
        self._dimension_lines.append(DimensionLine(
            x1=x0, y1=y0, x2=x0, y2=y1,
            label=self._format_dim(h),
            category="chip", component_name="chip_height",
            side="outer_left"
        ))

    def _extract_component_boxes(self, gds):
        """提取各组件的边界框"""
        import gdspy

        # 提取 Qubits
        if hasattr(gds, 'qubits') and hasattr(gds.qubits, 'cmpnt_name_list'):
            for name in gds.qubits.cmpnt_name_list:
                cmpnt = getattr(gds.qubits, name, None)
                if cmpnt and hasattr(cmpnt, 'cell'):
                    bbox = cmpnt.cell.get_bounding_box()
                    if bbox is not None:
                        self._component_boxes.append(ComponentBox(
                            name=name, category="qubit",
                            x_min=float(bbox[0][0]), y_min=float(bbox[0][1]),
                            x_max=float(bbox[1][0]), y_max=float(bbox[1][1])
                        ))

        # 提取 Coupling Lines
        if hasattr(gds, 'coupling_lines') and hasattr(gds.coupling_lines, 'cmpnt_name_list'):
            for name in gds.coupling_lines.cmpnt_name_list:
                cmpnt = getattr(gds.coupling_lines, name, None)
                if cmpnt and hasattr(cmpnt, 'cell'):
                    bbox = cmpnt.cell.get_bounding_box()
                    if bbox is not None:
                        self._component_boxes.append(ComponentBox(
                            name=name, category="coupling",
                            x_min=float(bbox[0][0]), y_min=float(bbox[0][1]),
                            x_max=float(bbox[1][0]), y_max=float(bbox[1][1])
                        ))

        # 提取 Chips
        if hasattr(gds, 'chips') and hasattr(gds.chips, 'cmpnt_name_list'):
            for name in gds.chips.cmpnt_name_list:
                cmpnt = getattr(gds.chips, name, None)
                if cmpnt and hasattr(cmpnt, 'cell'):
                    bbox = cmpnt.cell.get_bounding_box()
                    if bbox is not None:
                        self._component_boxes.append(ComponentBox(
                            name=name, category="chip_comp",
                            x_min=float(bbox[0][0]), y_min=float(bbox[0][1]),
                            x_max=float(bbox[1][0]), y_max=float(bbox[1][1])
                        ))

        # 提取 Readout Lines
        if hasattr(gds, 'readout_lines') and hasattr(gds.readout_lines, 'cmpnt_name_list'):
            for name in gds.readout_lines.cmpnt_name_list:
                cmpnt = getattr(gds.readout_lines, name, None)
                if cmpnt and hasattr(cmpnt, 'cell'):
                    bbox = cmpnt.cell.get_bounding_box()
                    if bbox is not None:
                        self._component_boxes.append(ComponentBox(
                            name=name, category="readout",
                            x_min=float(bbox[0][0]), y_min=float(bbox[0][1]),
                            x_max=float(bbox[1][0]), y_max=float(bbox[1][1])
                        ))

    def _generate_qubit_dimensions(self):
        """为每个 Qubit 生成宽高尺寸标注"""
        for box in self._component_boxes:
            if box.category != "qubit":
                continue
            # 宽度标注 (上方)
            self._dimension_lines.append(DimensionLine(
                x1=box.x_min, y1=box.y_max,
                x2=box.x_max, y2=box.y_max,
                label=self._format_dim(box.width),
                category="qubit", component_name=box.name,
                side="top"
            ))
            # 高度标注 (右侧)
            self._dimension_lines.append(DimensionLine(
                x1=box.x_max, y1=box.y_min,
                x2=box.x_max, y2=box.y_max,
                label=self._format_dim(box.height),
                category="qubit", component_name=box.name,
                side="right"
            ))

    def _generate_distance_dimensions(self):
        """生成相邻 Qubit 间距标注"""
        qubits = [b for b in self._component_boxes if b.category == "qubit"]
        if len(qubits) < 2:
            return

        # 按 x 坐标排序，选择相邻对
        sorted_x = sorted(qubits, key=lambda q: q.center_x)
        used = set()

        for i in range(len(sorted_x) - 1):
            q1 = sorted_x[i]
            q2 = sorted_x[i + 1]
            pair_key = f"{q1.name}-{q2.name}"
            if pair_key in used:
                continue

            dx = q2.center_x - q1.center_x
            dy = q2.center_y - q1.center_y
            dist = math.sqrt(dx * dx + dy * dy)

            # 仅标注水平方向间距 (中心到中心)
            if abs(dx) > 10:  # 忽略极近组件
                mid_y = max(q1.y_max, q2.y_max)
                self._dimension_lines.append(DimensionLine(
                    x1=q1.center_x, y1=mid_y,
                    x2=q2.center_x, y2=mid_y,
                    label=self._format_dim(abs(dx)),
                    category="distance",
                    component_name=pair_key,
                    side="outer_top"
                ))
                used.add(pair_key)

            # 限制标注数量避免过于密集
            if len(used) >= 8:
                break

    @staticmethod
    def _format_dim(value: float) -> str:
        """格式化尺寸值 (μm)"""
        if abs(value) >= 1000:
            return f"{value / 1000:.1f} mm"
        elif abs(value) >= 1:
            return f"{value:.0f} μm"
        else:
            return f"{value:.2f} μm"


# ── DimensionOverlay — Transparent paint layer ───────────────────

class DimensionOverlay(QWidget):
    """
    尺寸标注叠加层。

    作为透明 Widget 叠加在 GDS 图像 QLabel 上方，
    使用 QPainter 绘制 CAD 风格的尺寸线、箭头和标签。
    """

    # 标注类别对应颜色
    CATEGORY_COLORS = {
        "chip":      QColor(220, 50, 50, 200),      # 红色 - 芯片整体
        "chip_comp": QColor(220, 50, 50, 160),
        "qubit":     QColor(0, 120, 215, 200),       # 蓝色 - Qubit
        "coupling":  QColor(40, 167, 69, 200),       # 绿色 - 耦合线
        "readout":   QColor(140, 82, 255, 200),      # 紫色 - 读出线
        "distance":  QColor(255, 140, 0, 220),       # 橙色 - 间距
        "general":   QColor(100, 100, 100, 180),
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("background: transparent;")

        self._dimension_lines: List[DimensionLine] = []
        self._component_boxes: List[ComponentBox] = []

        # 坐标映射参数 (物理坐标 -> 屏幕像素)
        self._phys_origin_x = 0.0  # 物理坐标左下角 x
        self._phys_origin_y = 0.0  # 物理坐标左下角 y
        self._scale_x = 1.0        # px per μm
        self._scale_y = 1.0        # px per μm
        self._image_offset_x = 0   # 图像在容器中的偏移 (像素)
        self._image_offset_y = 0
        self._image_width = 0
        self._image_height = 0

        # 显示控制
        self._show_qubit_dims = True
        self._show_chip_dims = True
        self._show_distance_dims = True
        self._show_component_names = True
        self._enabled = True

        # 字体
        self._dim_font = QFont("Consolas", 8, QFont.Bold)
        self._name_font = QFont("Segoe UI", 7)

    def set_enabled(self, enabled: bool):
        self._enabled = enabled
        self.setVisible(enabled)
        self.update()

    def set_data(self, dimension_lines: List[DimensionLine],
                 component_boxes: List[ComponentBox]):
        """设置标注数据"""
        self._dimension_lines = dimension_lines
        self._component_boxes = component_boxes
        self.update()

    def set_coordinate_mapping(self, phys_origin_x: float, phys_origin_y: float,
                                scale_x: float, scale_y: float,
                                image_offset_x: int = 0, image_offset_y: int = 0,
                                image_width: int = 0, image_height: int = 0):
        """
        设置物理坐标到屏幕像素的映射。
        """
        self._phys_origin_x = phys_origin_x
        self._phys_origin_y = phys_origin_y
        self._scale_x = scale_x if scale_x != 0 else 1.0
        self._scale_y = scale_y if scale_y != 0 else 1.0
        self._image_offset_x = image_offset_x
        self._image_offset_y = image_offset_y
        self._image_width = image_width
        self._image_height = image_height
        self.update()

    def _phys_to_screen(self, px: float, py: float) -> Tuple[float, float]:
        """物理坐标 (μm) -> 屏幕像素"""
        sx = self._image_offset_x + (px - self._phys_origin_x) * self._scale_x
        # Y 轴翻转 (物理坐标 Y 向上, 屏幕 Y 向下)
        sy = self._image_offset_y + self._image_height - (py - self._phys_origin_y) * self._scale_y
        return sx, sy

    def paintEvent(self, event):
        if not self._enabled or (not self._dimension_lines and not self._component_boxes):
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        try:
            # 绘制组件名称标签
            if self._show_component_names:
                self._draw_component_names(painter)

            # 绘制尺寸标注线
            for dim in self._dimension_lines:
                if dim.category == "chip" and not self._show_chip_dims:
                    continue
                if dim.category == "qubit" and not self._show_qubit_dims:
                    continue
                if dim.category == "distance" and not self._show_distance_dims:
                    continue
                self._draw_dimension_line(painter, dim)

        except Exception as e:
            logger.debug(f"DimensionOverlay paint error: {e}")

        painter.end()

    def _draw_component_names(self, painter):
        """在组件中心绘制名称标签"""
        painter.setFont(self._name_font)
        fm = QFontMetrics(self._name_font)

        for box in self._component_boxes:
            if box.category not in ("qubit", "chip_comp"):
                continue

            cx, cy = self._phys_to_screen(box.center_x, box.center_y)

            text = box.name
            tw = fm.horizontalAdvance(text)
            th = fm.height()

            # 背景
            bg_rect = QRectF(cx - tw / 2 - 3, cy - th / 2 - 2, tw + 6, th + 4)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(QColor(255, 255, 255, 180)))
            painter.drawRoundedRect(bg_rect, 3, 3)

            # 文字
            color = self.CATEGORY_COLORS.get(box.category, QColor(80, 80, 80))
            painter.setPen(QPen(color, 1))
            painter.drawText(bg_rect, Qt.AlignCenter, text)

    def _draw_dimension_line(self, painter, dim: DimensionLine):
        """绘制一条 CAD 风格的尺寸标注"""
        sx1, sy1 = self._phys_to_screen(dim.x1, dim.y1)
        sx2, sy2 = self._phys_to_screen(dim.x2, dim.y2)

        color = self.CATEGORY_COLORS.get(dim.category, self.CATEGORY_COLORS["general"])
        pen = QPen(color, 1.5)
        pen.setStyle(Qt.SolidLine)
        painter.setPen(pen)
        painter.setFont(self._dim_font)
        fm = QFontMetrics(self._dim_font)

        # 判断方向
        is_horizontal = abs(sy2 - sy1) < abs(sx2 - sx1)
        offset = 18  # 标注线到组件的偏移像素

        if dim.side in ("top", "outer_top", "outer_bottom"):
            # 水平尺寸线
            line_y = min(sy1, sy2) - offset if "top" in dim.side else max(sy1, sy2) + offset
            if "bottom" in dim.side:
                line_y = max(sy1, sy2) + offset

            # 引出线 (从组件到标注线)
            painter.drawLine(QPointF(sx1, sy1), QPointF(sx1, line_y))
            painter.drawLine(QPointF(sx2, sy2), QPointF(sx2, line_y))

            # 尺寸线 (箭头之间)
            painter.drawLine(QPointF(sx1, line_y), QPointF(sx2, line_y))

            # 箭头
            self._draw_arrow(painter, sx1, line_y, sx2, line_y, color)

            # 标签
            self._draw_dim_label(painter, dim.label,
                                 (sx1 + sx2) / 2, line_y - 4,
                                 color, fm)

        elif dim.side in ("right", "outer_right", "left", "outer_left"):
            # 垂直尺寸线
            line_x = max(sx1, sx2) + offset if "right" in dim.side else min(sx1, sx2) - offset
            if "left" in dim.side:
                line_x = min(sx1, sx2) - offset

            # 引出线
            painter.drawLine(QPointF(sx1, sy1), QPointF(line_x, sy1))
            painter.drawLine(QPointF(sx2, sy2), QPointF(line_x, sy2))

            # 尺寸线
            painter.drawLine(QPointF(line_x, sy1), QPointF(line_x, sy2))

            # 箭头
            self._draw_arrow(painter, line_x, sy1, line_x, sy2, color)

            # 标签 (旋转)
            self._draw_dim_label_vertical(painter, dim.label,
                                           line_x - 4, (sy1 + sy2) / 2,
                                           color, fm)

    def _draw_arrow(self, painter, x1, y1, x2, y2, color):
        """在两端绘制箭头"""
        arrow_size = 6
        pen = QPen(color, 1.5)
        painter.setPen(pen)
        painter.setBrush(QBrush(color))

        angle = math.atan2(y2 - y1, x2 - x1)

        # 起点箭头 (指向 x1,y1 方向)
        a1 = angle
        p1 = QPolygonF([
            QPointF(x1, y1),
            QPointF(x1 + arrow_size * math.cos(a1 + 2.7), y1 + arrow_size * math.sin(a1 + 2.7)),
            QPointF(x1 + arrow_size * math.cos(a1 - 2.7), y1 + arrow_size * math.sin(a1 - 2.7)),
        ])
        painter.drawPolygon(p1)

        # 终点箭头 (指向 x2,y2 方向)
        a2 = angle + math.pi
        p2 = QPolygonF([
            QPointF(x2, y2),
            QPointF(x2 + arrow_size * math.cos(a2 + 2.7), y2 + arrow_size * math.sin(a2 + 2.7)),
            QPointF(x2 + arrow_size * math.cos(a2 - 2.7), y2 + arrow_size * math.sin(a2 - 2.7)),
        ])
        painter.drawPolygon(p2)

    def _draw_dim_label(self, painter, text, cx, cy, color, fm):
        """绘制水平尺寸标签 (带白色背景)"""
        tw = fm.horizontalAdvance(text)
        th = fm.height()

        # 白色背景
        bg = QRectF(cx - tw / 2 - 4, cy - th - 2, tw + 8, th + 4)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor(255, 255, 255, 210)))
        painter.drawRoundedRect(bg, 2, 2)

        # 文字
        painter.setPen(QPen(color, 1))
        painter.drawText(bg, Qt.AlignCenter, text)

    def _draw_dim_label_vertical(self, painter, text, cx, cy, color, fm):
        """绘制垂直尺寸标签 (旋转 90°)"""
        tw = fm.horizontalAdvance(text)
        th = fm.height()

        painter.save()
        painter.translate(cx, cy)
        painter.rotate(-90)

        # 白色背景
        bg = QRectF(-tw / 2 - 4, -th / 2 - 2, tw + 8, th + 4)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor(255, 255, 255, 210)))
        painter.drawRoundedRect(bg, 2, 2)

        # 文字
        painter.setPen(QPen(color, 1))
        painter.drawText(bg, Qt.AlignCenter, text)

        painter.restore()
