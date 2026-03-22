import os
import logging
from PyQt5.QtCore import Qt, pyqtSignal, QTimer
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (QDockWidget, QWidget, QVBoxLayout, QHBoxLayout,
                             QScrollArea, QSizePolicy, QMessageBox,
                             QLineEdit, QComboBox, QLabel, QFrame, QGridLayout,
                             QPushButton, QGroupBox)
from .Ledit_Launcher import launch_ledit
from .component_config import get_component_config
from .component_handlers import ComponentHandlers
from .ui_builder import UIBuilder
from .styles import get_component_styles

logger = logging.getLogger(__name__)

# Lazy import of metadata system
_meta_manager = None


def _get_meta_manager():
    global _meta_manager
    if _meta_manager is None:
        try:
            from api.component_metadata import get_component_library_manager
            _meta_manager = get_component_library_manager()
        except Exception:
            _meta_manager = None
    return _meta_manager


class ComponentDetailPanel(QFrame):
    """Panel showing details of a selected component (parameters, description)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.StyledPanel)
        self.setStyleSheet("""
            ComponentDetailPanel {
                background: #f8f9fa;
                border: 1px solid #dee2e6;
                border-radius: 4px;
            }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        self._name_label = QLabel("")
        self._name_label.setFont(QFont("Segoe UI", 10, QFont.Bold))
        layout.addWidget(self._name_label)

        self._source_label = QLabel("")
        self._source_label.setStyleSheet("color: #666; font-size: 11px;")
        layout.addWidget(self._source_label)

        self._desc_label = QLabel("")
        self._desc_label.setWordWrap(True)
        self._desc_label.setStyleSheet("font-size: 11px;")
        layout.addWidget(self._desc_label)

        self._params_label = QLabel("")
        self._params_label.setWordWrap(True)
        self._params_label.setStyleSheet("color: #444; font-size: 10px;")
        layout.addWidget(self._params_label)

        self.setVisible(False)

    def show_component(self, command: str):
        mgr = _get_meta_manager()
        if mgr is None:
            self.setVisible(False)
            return
        meta = mgr.get(command)
        if meta is None:
            self.setVisible(False)
            return
        self._name_label.setText(meta.display_name)
        self._source_label.setText(f"Source: {meta.source.value}  |  Category: {meta.category.value}")
        self._desc_label.setText(meta.description or "No description available.")
        if meta.parameters:
            param_text = "Parameters: " + ", ".join(
                f"{p.name}" + (f" ({p.unit})" if p.unit else "")
                for p in meta.parameters[:8]
            )
            if len(meta.parameters) > 8:
                param_text += f"  ... +{len(meta.parameters) - 8} more"
            self._params_label.setText(param_text)
        else:
            self._params_label.setText("")
        self.setVisible(True)

    def clear(self):
        self.setVisible(False)


class ComponentLibrary(QDockWidget):
    """Main component library dock widget with search and filter capabilities."""

    operation_completed = pyqtSignal(str)

    def __init__(self, parent=None, current_design=None, categories=None):
        super().__init__("Component Library", parent)
        self.categories = categories or get_component_config()
        self.handlers = ComponentHandlers(current_design, parent)
        self.isResizing = False
        self._category_widgets = []  # (header_btn, container_widget, [comp_btns])

        self._setup_ui()
        self._setup_connections()

    def _setup_ui(self):
        """Initialize the user interface"""
        UIBuilder.setup_custom_titlebar(self)

        wrapper = QWidget()
        wrapper_layout = QVBoxLayout(wrapper)
        wrapper_layout.setContentsMargins(8, 8, 8, 4)
        wrapper_layout.setSpacing(6)

        # ── Search bar ──
        search_row = QHBoxLayout()
        search_row.setSpacing(4)
        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("Search components...")
        self._search_edit.setClearButtonEnabled(True)
        self._search_edit.setMinimumHeight(28)
        self._search_edit.setStyleSheet("""
            QLineEdit {
                border: 1px solid #ccc;
                border-radius: 4px;
                padding: 2px 6px;
            }
            QLineEdit:focus {
                border: 1px solid #1a73e8;
            }
        """)
        search_row.addWidget(self._search_edit)
        wrapper_layout.addLayout(search_row)

        # ── Source filter ──
        filter_row = QHBoxLayout()
        filter_row.setSpacing(4)
        filter_row.addWidget(QLabel("Source:"))
        self._source_combo = QComboBox()
        self._source_combo.addItem("All", "all")
        self._source_combo.addItem("EDA-Q", "edaq")
        self._source_combo.addItem("Qiskit Metal", "qiskit_metal")
        self._source_combo.addItem("KQCircuits", "kqcircuits")
        self._source_combo.setMinimumHeight(26)
        filter_row.addWidget(self._source_combo)
        filter_row.addStretch()
        wrapper_layout.addLayout(filter_row)

        # ── Scrollable category list ──
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._content_widget = QWidget()
        scroll.setWidget(self._content_widget)

        self._content_layout = QVBoxLayout(self._content_widget)
        self._content_layout.setAlignment(Qt.AlignTop)
        self._content_layout.setContentsMargins(0, 4, 0, 4)
        self._content_layout.setSpacing(8)

        self._build_category_widgets()
        wrapper_layout.addWidget(scroll, 1)

        # ── Detail panel ──
        self._detail_panel = ComponentDetailPanel()
        wrapper_layout.addWidget(self._detail_panel)

        self.setWidget(wrapper)

    def _build_category_widgets(self):
        """Build the collapsible category UI from self.categories."""
        self._category_widgets.clear()
        for category in self.categories:
            header, container, btns = self._create_filterable_category(
                category, self.handle_component_click
            )
            self._content_layout.addWidget(header)
            self._content_layout.addWidget(container)
            self._category_widgets.append((header, container, btns))

    def _create_filterable_category(self, category, click_handler):
        """Like UIBuilder.create_category but returns (header, container, btn_list)."""
        header = QPushButton(f"▶ {category['name']}")
        header.setCheckable(True)
        header.setStyleSheet(get_component_styles()["category_header"])
        header.toggled.connect(lambda checked, h=header: UIBuilder._toggle_category(h, checked))

        container = QWidget()
        container.setVisible(False)
        grid = QGridLayout(container)
        style = get_component_styles()["container_layout"]
        grid.setContentsMargins(*style["margins"])
        grid.setHorizontalSpacing(style["spacing"][0])
        grid.setVerticalSpacing(style["spacing"][1])

        btns = []
        row, col = 0, 0
        for comp in category["components"]:
            btn = UIBuilder.create_component_button(comp, click_handler)
            btn.setProperty("command", comp["command"])
            btn.setProperty("comp_name", comp["name"])
            grid.addWidget(btn, row, col)
            btns.append(btn)
            col = 1 - col
            if col == 0:
                row += 1

        container.setMinimumWidth(380)
        container.setMaximumWidth(500)
        header.container = container
        return header, container, btns

    def _setup_connections(self):
        """Setup signal connections"""
        self.operation_completed.connect(self._handle_operation_completed)
        self._search_edit.textChanged.connect(self._on_filter_changed)
        self._source_combo.currentIndexChanged.connect(self._on_filter_changed)

    # ── Filtering ────────────────────────────────────────────
    def _on_filter_changed(self, *_args):
        """Apply search text + source filter to show/hide component buttons."""
        query = self._search_edit.text().strip().lower()
        source_key = self._source_combo.currentData()

        for header, container, btns in self._category_widgets:
            any_visible = False
            for btn in btns:
                cmd = btn.property("command") or ""
                name = btn.property("comp_name") or btn.text()
                # Source filter
                visible = True
                if source_key == "edaq" and (cmd.startswith("qm_") or cmd.startswith("kqc_")):
                    visible = False
                elif source_key == "qiskit_metal" and not cmd.startswith("qm_"):
                    visible = False
                elif source_key == "kqcircuits" and not cmd.startswith("kqc_"):
                    visible = False
                # Text filter
                if visible and query:
                    if query not in name.lower() and query not in cmd.lower():
                        visible = False
                btn.setVisible(visible)
                if visible:
                    any_visible = True
            # Hide entire category if nothing matches
            header.setVisible(any_visible)
            if not any_visible:
                container.setVisible(False)

    def handle_component_click(self, command):
        """Handle component button clicks"""
        # Show detail panel for the clicked component
        if hasattr(self, '_detail_panel'):
            self._detail_panel.show_component(command)

        if handler := self.handlers.get_handler(command):
            try:
                handler()
                self.operation_completed.emit(f"Component {command} added successfully")
            except Exception as e:
                self.operation_completed.emit(f"Operation exception: {str(e)}")
        else:
            self.operation_completed.emit(f"Undefined operation: {command}")

    def handle_custom_button_clicked(self):
        """Handle custom button click (import GDS)"""
        try:
            launch_ledit(self)
            self.operation_completed.emit("LedIt launch initiated")
        except Exception as e:
            QMessageBox.critical(self, "Launch Error", f"Failed to start LedIt: {str(e)}")

    def toggle_floating(self):
        """Toggle floating state of the dock widget"""
        self.setFloating(not self.isFloating())

    def _handle_operation_completed(self, message):
        """Handle operation completion signals"""
        print(f"ComponentLibrary: {message}")

    def mousePressEvent(self, event):
        """Handle mouse press for resizing"""
        if event.button() == Qt.LeftButton:
            self.isResizing = True
            self.startPos = event.pos()

    def mouseMoveEvent(self, event):
        """Handle mouse move for resizing"""
        if self.isResizing:
            newWidth = self.width() + (event.x() - self.startPos.x())
            if 380 <= newWidth <= 550:
                self.setFixedWidth(newWidth)

    def mouseReleaseEvent(self, event):
        """Handle mouse release after resizing"""
        if event.button() == Qt.LeftButton:
            self.isResizing = False