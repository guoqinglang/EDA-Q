import sys
import os
import logging

from GUI.icons.path_manager import get_icon_path

# Get the directory where the current script is located
GUI_PATH = os.path.dirname(os.path.abspath(__file__))
PROJ_PATH = os.path.dirname(GUI_PATH)

# Add paths
sys.path.append(GUI_PATH)
sys.path.append(PROJ_PATH)
from PyQt5.QtWidgets import (
    QTabWidget, QWidget, QVBoxLayout, QLabel,
    QHBoxLayout, QSizePolicy, QToolButton, QScrollArea
)
from PyQt5.QtCore import Qt, QPoint, QEvent, QSize, QTimer
from PyQt5.QtGui import QPixmap, QWheelEvent, QCursor, QIcon
from api.design import Design

from GUI.gui_modules.Global.global_state import global_state
from GUI.gui_modules.Global.i18n import tr
from GUI.gui_modules.Display.ruler import Ruler
from GUI.gui_modules.Display.gds_editor import GdsEditor
from GUI.gui_modules.Display.dimension_overlay import (
    DimensionAnnotator, DimensionOverlay
)
from GUI.gui_modules.Display.interactive_gds_editor import InteractiveGdsEditor


class DisplayArea(QTabWidget):
    """Main display area container, fixing drag-and-drop issues"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent = parent
        self.initial_gds_size = (800, 600)

        # Ruler components
        self.v_ruler = Ruler(orientation="vertical")
        self.h_ruler = Ruler(orientation="horizontal")

        # Dimension annotation system
        self.dimension_annotator = DimensionAnnotator()
        self._dimensions_enabled = True

        # Original (full-resolution) pixmaps for adaptive scaling
        self._topo_pixmap_orig = None
        self._gds_pixmap_orig = None

        # State management
        self._init_ui()
        self.current_scale = 1.0
        self.min_scale = 0.1
        self.max_scale = 5.0
        self.topo_image_path = ''
        self.gds_image_path = ''
        self.drag_offset = QPoint(0, 0)  # Drag offset
        self.image_pos = QPoint(0, 0)    # Current image position

        # Resize debounce timer
        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.setInterval(80)
        self._resize_timer.timeout.connect(self._on_resize_debounced)

        # Install event filter
        if hasattr(self, 'gds_image_container'):
            self.gds_image_container.installEventFilter(self)

        # Set adaptive size policy
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        # Add zoom button and dimension toggle
        self._add_zoom_button()
        self._add_dimension_toggle()

    def _init_ui(self):
        self.setDocumentMode(True)
        self.setMovable(True)
        self.setElideMode(Qt.ElideRight)

        # Create tabs (optimized layout structure)
        self.topo_tab = self._create_tab("Topology View", is_gds=False)
        self.gds_tab = self._create_tab("GDS View", is_gds=True)
        self.addTab(self.topo_tab, tr("display.topology"))
        self.addTab(self.gds_tab, tr("display.gds"))

        self.gds_editor = GdsEditor()
        self.addTab(self.gds_editor, tr("display.gds_editor"))

        # Interactive 2D GDS Editor (drag-and-drop routing / component placement)
        self.interactive_editor = InteractiveGdsEditor()
        self.addTab(self.interactive_editor, tr("display.2d_editor"))

    def _create_tab(self, title, is_gds=True):
        """Create a tab (supporting free drag-and-drop + adaptive sizing)"""
        tab = QWidget()
        tab.setMouseTracking(True)
        tab.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        # Main layout
        main_layout = QVBoxLayout(tab)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        if is_gds:
            # GDS tab: rulers + image container
            top_container = QWidget()
            top_container.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            top_container.setLayout(QHBoxLayout())
            top_container.layout().setContentsMargins(0, 0, 0, 0)
            top_container.layout().setSpacing(0)

            # Vertical ruler
            self.v_ruler.setFixedWidth(30)
            top_container.layout().addWidget(self.v_ruler)

            # Image container (key for drag-and-drop)
            self.gds_image_container = QWidget()
            self.gds_image_container.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            self.gds_image_container.setLayout(QVBoxLayout())
            self.gds_image_container.layout().setContentsMargins(0, 0, 0, 0)
            self.gds_image_label = QLabel(self.gds_image_container)
            self.gds_image_label.setAlignment(Qt.AlignCenter)
            self.gds_image_label.setMinimumSize(100, 100)
            self.gds_image_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            self.gds_image_label.setScaledContents(False)
            self.gds_image_container.layout().addWidget(self.gds_image_label)

            # Dimension annotation overlay (transparent, on top of GDS image)
            self.dimension_overlay = DimensionOverlay(self.gds_image_container)
            self.dimension_overlay.setVisible(self._dimensions_enabled)
            self.dimension_overlay.raise_()

            top_container.layout().addWidget(self.gds_image_container)
            main_layout.addWidget(top_container, stretch=1)

            # Horizontal ruler
            self.h_ruler.setFixedHeight(30)
            main_layout.addWidget(self.h_ruler)
        else:
            # Topology tab: image only
            self.topo_image_label = QLabel(tab)
            self.topo_image_label.setAlignment(Qt.AlignCenter)
            self.topo_image_label.setMinimumSize(100, 100)
            self.topo_image_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            self.topo_image_label.setScaledContents(False)
            main_layout.addWidget(self.topo_image_label, stretch=1)

        return tab

    def eventFilter(self, watched, event):
        """Handle container resize events – re-fit images on container resize."""
        if watched == self.gds_image_container and event.type() == QEvent.Resize:
            if self.currentIndex() == 1 and self._gds_pixmap_orig:
                scaled = self._fit_pixmap(self._gds_pixmap_orig, self.gds_image_label)
                self.gds_image_label.setPixmap(scaled)
                self._update_gds_display(scaled)
                self._update_dimension_overlay(scaled)
            return True
        return super().eventFilter(watched, event)

    def show_topo_image(self, image_path):
        self.topo_image_path = image_path
        pixmap = QPixmap(image_path)
        if not pixmap.isNull():
            self._topo_pixmap_orig = pixmap
            scaled = self._fit_pixmap(pixmap, self.topo_image_label)
            self.topo_image_label.setPixmap(scaled)
            self.topo_image_label.setText("")
        else:
            self.topo_image_label.setText("Failed to load topology")

    def show_gds_image(self, image_path):
        self.gds_image_path = image_path
        pixmap = QPixmap(image_path)
        if not pixmap.isNull():
            self._gds_pixmap_orig = pixmap
            scaled = self._fit_pixmap(pixmap, self.gds_image_label)
            self.gds_image_label.setPixmap(scaled)
            self.gds_image_label.setText("")
            self._update_gds_display(scaled)
            self._update_dimension_overlay(scaled)
        else:
            self.gds_image_label.setText("Failed to load GDS")

    def _fit_pixmap(self, pixmap, label):
        """Scale pixmap to fit the label's parent container, applying current_scale."""
        if pixmap is None or pixmap.isNull():
            return pixmap
        container = label.parentWidget()
        if container is None:
            container = label
        cw = max(container.width(), 200)
        ch = max(container.height(), 200)
        # Base scale: fit to container
        pw, ph = pixmap.width(), pixmap.height()
        if pw == 0 or ph == 0:
            return pixmap
        base_scale = min(cw / pw, ch / ph)
        effective_scale = base_scale * self.current_scale
        sw = max(1, int(pw * effective_scale))
        sh = max(1, int(ph * effective_scale))
        return pixmap.scaled(sw, sh, Qt.KeepAspectRatio, Qt.SmoothTransformation)

    def scale_pixmap(self, pixmap):
        """Scale the image while maintaining the aspect ratio (legacy)"""
        scaled_width = int(pixmap.width() * self.current_scale)
        scaled_height = int(pixmap.height() * self.current_scale)
        return pixmap.scaled(
            scaled_width, scaled_height,
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )

    def _update_gds_display(self, pixmap):
        try:
            if not self.parent.design_instance or not hasattr(self.parent.design_instance, 'gds'):
                self.h_ruler.set_coordinates(0, 0)
                self.v_ruler.set_coordinates(0, 0)
                return

            bbox = self.parent.design_instance.gds.get_gds_bounding_box()
            if not bbox or None in bbox:
                raise ValueError("Invalid GDS bounding box")

            # Ensure bbox is numeric (handle possible sequence type errors)
            min_coor = (float(bbox[0][0]), float(bbox[0][1]))  # Force conversion to float tuple
            max_coor = (float(bbox[1][0]), float(bbox[1][1]))
            design_width = max_coor[0] - min_coor[0]
            design_height = max_coor[1] - min_coor[1]

            viewport_width = self.gds_image_container.width()
            viewport_height = self.gds_image_container.height()

            # Calculate scale factors (ensure no division by zero)
            scale_x = self.initial_gds_size[0] / design_width if design_width != 0 else 1.0
            scale_y = self.initial_gds_size[1] / design_height if design_height != 0 else 1.0

            current_scale_x = scale_x * self.current_scale
            current_scale_y = scale_y * self.current_scale
            # Calculate coordinates element-wise (avoid sequence multiplication)
            start_x = min_coor[0] + (self.image_pos.x() / current_scale_x)
            end_x = start_x + (viewport_width / current_scale_x)
            start_y = min_coor[1] + (self.image_pos.y() / current_scale_y)
            end_y = start_y + (viewport_height / current_scale_y)
            # Update rulers
            self.h_ruler.set_coordinates(start_x, end_x)
            self.v_ruler.set_coordinates(start_y, end_y)
            self.h_ruler.set_scale_factor(current_scale_x)
            self.v_ruler.set_scale_factor(current_scale_y)

        except Exception as e:
            logging.warning(f"Ruler update failed: {str(e)}")
            self.h_ruler.set_coordinates(0, 0)
            self.v_ruler.set_coordinates(0, 0)

    def update_dimensions(self, design=None):
        """
        从 Design 对象更新尺寸标注数据。
        由主窗口在设计更新时调用。
        """
        if design is None and hasattr(self, 'parent') and hasattr(self.parent, 'design_instance'):
            design = self.parent.design_instance

        if design:
            try:
                self.dimension_annotator.extract_from_design(design)
                if hasattr(self, 'dimension_overlay'):
                    self.dimension_overlay.set_data(
                        self.dimension_annotator.dimension_lines,
                        self.dimension_annotator.component_boxes
                    )
            except Exception as e:
                logging.debug(f"Dimension update failed: {e}")

    def _update_dimension_overlay(self, pixmap):
        """更新尺寸标注叠加层的坐标映射"""
        if not hasattr(self, 'dimension_overlay'):
            return

        try:
            if not self.parent.design_instance or not hasattr(self.parent.design_instance, 'gds'):
                return

            bbox = self.parent.design_instance.gds.get_gds_bounding_box()
            if not bbox or None in bbox:
                return

            min_c = (float(bbox[0][0]), float(bbox[0][1]))
            max_c = (float(bbox[1][0]), float(bbox[1][1]))
            design_width = max_c[0] - min_c[0]
            design_height = max_c[1] - min_c[1]

            if design_width <= 0 or design_height <= 0:
                return

            # 图像在容器中的实际尺寸
            if pixmap:
                img_w = pixmap.width()
                img_h = pixmap.height()
            else:
                img_w = self.initial_gds_size[0]
                img_h = self.initial_gds_size[1]

            # 物理坐标 -> 像素的缩放比
            scale_x = img_w / design_width
            scale_y = img_h / design_height

            # 图像偏移 (含拖拽偏移)
            offset_x = self.image_pos.x()
            offset_y = self.image_pos.y()

            # 调整 overlay 大小覆盖整个容器
            container_w = self.gds_image_container.width()
            container_h = self.gds_image_container.height()
            self.dimension_overlay.setGeometry(0, 0, container_w, container_h)

            self.dimension_overlay.set_coordinate_mapping(
                phys_origin_x=min_c[0],
                phys_origin_y=min_c[1],
                scale_x=scale_x,
                scale_y=scale_y,
                image_offset_x=offset_x,
                image_offset_y=offset_y,
                image_width=img_h,  # Note: height for Y axis mapping
                image_height=img_h
            )
            self.dimension_overlay.raise_()

        except Exception as e:
            logging.debug(f"Dimension overlay update failed: {e}")

    def _add_dimension_toggle(self):
        """添加尺寸标注开关按钮"""
        self.dim_toggle_btn = QToolButton(self)
        self.dim_toggle_btn.setText("📐")
        self.dim_toggle_btn.setToolTip(tr("display.toggle_dimensions") if tr("display.toggle_dimensions") != "display.toggle_dimensions"
                                        else "Toggle Dimension Annotations")
        self.dim_toggle_btn.setCheckable(True)
        self.dim_toggle_btn.setChecked(self._dimensions_enabled)
        self.dim_toggle_btn.setStyleSheet("""
            QToolButton {
                background-color: rgba(255,255,255,0.85);
                border: 1px solid #CBD5E1;
                border-radius: 4px;
                padding: 4px 8px;
                font-size: 14px;
            }
            QToolButton:checked {
                background-color: #E0F2FE;
                border-color: #0EA5E9;
            }
            QToolButton:hover {
                background-color: #F0F9FF;
            }
        """)
        self.dim_toggle_btn.clicked.connect(self._toggle_dimensions)
        self.dim_toggle_btn.raise_()
        # Position will be set in resizeEvent

    def _toggle_dimensions(self, checked):
        """切换尺寸标注显示"""
        self._dimensions_enabled = checked
        if hasattr(self, 'dimension_overlay'):
            self.dimension_overlay.set_enabled(checked)
            if checked:
                # Refresh dimension data
                self.update_dimensions()
                if self.gds_image_label.pixmap():
                    self._update_dimension_overlay(self.gds_image_label.pixmap())

    def wheelEvent(self, event: QWheelEvent):
        """Zoom using the scroll wheel (centered on the mouse)"""
        delta = event.angleDelta().y()
        scale_factor = 1.15 if delta > 0 else 1.0 / 1.15
        new_scale = self.current_scale * scale_factor
        new_scale = max(min(new_scale, self.max_scale), self.min_scale)

        self.current_scale = new_scale

        # Refresh the display using fit-to-container logic
        if self.currentIndex() == 0 and self._topo_pixmap_orig:
            scaled = self._fit_pixmap(self._topo_pixmap_orig, self.topo_image_label)
            self.topo_image_label.setPixmap(scaled)
        elif self.currentIndex() == 1 and self._gds_pixmap_orig:
            scaled = self._fit_pixmap(self._gds_pixmap_orig, self.gds_image_label)
            self.gds_image_label.setPixmap(scaled)
            self._update_gds_display(scaled)
            self._update_dimension_overlay(scaled)
        event.accept()

    def mousePressEvent(self, event):
        """Mouse press event (record drag start point)"""
        if event.button() == Qt.LeftButton:
            self.drag_offset = event.pos()  # Record the starting position
            self.setCursor(QCursor(Qt.ClosedHandCursor))
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        """Mouse move event (remove boundary restrictions)"""
        if event.buttons() & Qt.LeftButton:
            delta = event.pos() - self.drag_offset
            self.drag_offset = event.pos()
            self.image_pos += delta  # Directly update the position without constraints

            # Move the image
            if self.currentIndex() == 0:
                self.topo_image_label.move(self.image_pos)
            else:
                self.gds_image_label.move(self.image_pos)
                self._update_gds_display(self.gds_image_label.pixmap())
                self._update_dimension_overlay(self.gds_image_label.pixmap())
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        """Mouse release event (restore cursor)"""
        if event.button() == Qt.LeftButton:
            self.setCursor(QCursor(Qt.ArrowCursor))
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        """Mouse double-click event: reset to initial position and zoom (fit to window)"""
        if event.button() == Qt.LeftButton:
            # Reset position and zoom scale
            self.image_pos = QPoint(0, 0)
            self.current_scale = 1.0

            # Re-fit images to container
            if self.currentIndex() == 0 and self._topo_pixmap_orig:
                scaled = self._fit_pixmap(self._topo_pixmap_orig, self.topo_image_label)
                self.topo_image_label.setPixmap(scaled)
                self.topo_image_label.move(QPoint(0, 0))
            elif self.currentIndex() == 1 and self._gds_pixmap_orig:
                scaled = self._fit_pixmap(self._gds_pixmap_orig, self.gds_image_label)
                self.gds_image_label.setPixmap(scaled)
                self.gds_image_label.move(QPoint(0, 0))
                self._update_gds_display(scaled)
                self._update_dimension_overlay(scaled)
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)

    def clear_all(self):
        # Clear design data
        null_design = Design()
        global_state.update_design(
            design_name=global_state.get_current_design_name(),
            updated_design=null_design
        )

        # Update current design reference
        self.parent.design_instance = null_design

        # Reset interface display
        # 1. Clear topology image
        self.topo_image_label.clear()
        self.topo_image_label.setText("No Topology Display")

        # 2. Clear GDS image
        self.gds_image_label.clear()
        self.gds_image_label.setText("No GDS Display")

        # 3. Reset ruler display
        # Modify ruler update call method
        self._update_gds_display(None)  # Now it is safe to pass a null value

        # Also clear ruler scales
        self.h_ruler.set_scale_factor(1.0)
        self.v_ruler.set_scale_factor(1.0)

        # 4. Clear dimension annotations
        if hasattr(self, 'dimension_overlay'):
            self.dimension_overlay.set_data([], [])

        # 5. Reset position and zoom state
        self.image_pos = QPoint(0, 0)
        self.current_scale = 1.0

        # 6. Force interface refresh
        if self.currentIndex() == 0:  # Topology tab
            self.topo_image_label.repaint()
        else:  # GDS tab
            self.gds_image_label.repaint()
            self._update_gds_display(None)  # Pass a null value to trigger ruler update

    def _add_zoom_button(self):  
        """Add a zoom button to the display area"""  
        self.zoom_button = QToolButton(self)
        # Icon path
        zoom_icon_path = get_icon_path("extend.png")
        self.zoom_button.setIcon(QIcon(str(zoom_icon_path)))
        self.zoom_button.setIconSize(self.zoom_button.sizeHint())  # Set icon size  
        self.zoom_button.clicked.connect(self._zoom_in)  # Bind zoom function  
        self.zoom_button.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)  # Fix button size  
        self.zoom_button.raise_()  # Bring button to the top layer  
        self.zoom_button.move(self.width() - self.zoom_button.width() - 10, 10)  # Place in the top-right corner

    def resizeEvent(self, event):
        """Auto-fit images and reposition buttons when the display area resizes."""
        super().resizeEvent(event)
        # Reposition toolbar buttons
        self.zoom_button.move(self.width() - self.zoom_button.width() - 10, 10)
        if hasattr(self, 'dim_toggle_btn'):
            self.dim_toggle_btn.move(self.width() - self.dim_toggle_btn.width() - 10, 45)
        # Resize overlay
        if hasattr(self, 'dimension_overlay') and hasattr(self, 'gds_image_container'):
            self.dimension_overlay.setGeometry(
                0, 0, self.gds_image_container.width(), self.gds_image_container.height()
            )
        # Debounced image re-fit (avoids excessive recomputation during live resize)
        if hasattr(self, '_resize_timer'):
            self._resize_timer.start()

    def _on_resize_debounced(self):
        """Re-fit images after resize stabilises."""
        idx = self.currentIndex()
        if idx == 0 and self._topo_pixmap_orig and not self._topo_pixmap_orig.isNull():
            scaled = self._fit_pixmap(self._topo_pixmap_orig, self.topo_image_label)
            self.topo_image_label.setPixmap(scaled)
        elif idx == 1 and self._gds_pixmap_orig and not self._gds_pixmap_orig.isNull():
            scaled = self._fit_pixmap(self._gds_pixmap_orig, self.gds_image_label)
            self.gds_image_label.setPixmap(scaled)
            self._update_gds_display(scaled)
            self._update_dimension_overlay(scaled)

    def _zoom_in(self):
        # Perform different actions based on the current tab
        if self.currentIndex() == 0:  # Topo tab
            if self.parent.design_instance and hasattr(self.parent.design_instance, 'topology'):
                self.parent.design_instance.topology.show_image()
            else:
                logging.warning("No topology instance available")
        elif self.currentIndex() == 1:  # GDS tab
            if self.parent.design_instance and hasattr(self.parent.design_instance, 'gds'):
                self.parent.design_instance.gds.show_gds()
            else:
                logging.warning("No GDS instance available")
        else:
            logging.warning("Unknown tab index")