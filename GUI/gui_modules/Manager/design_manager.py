import os
import sys
from functools import partial
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtWidgets import (
    QDockWidget, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QTreeWidget, QTreeWidgetItem, QMessageBox,
    QApplication, QMenu, QInputDialog
)
from GUI.gui_modules.Global.global_state import global_state  # Only import global_state
from GUI.gui_modules.Global.i18n import tr

class DesignManager(QDockWidget):
    """Design Manager - Fully integrated with GlobalState"""
    design_selected = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__("Design Manager", parent)
        self.design_data = {'children': {}}
        self.current_item = None

        self.init_ui()
        self.refresh_data()
        self.setMinimumWidth(320)
        sys.excepthook = self.handle_exception
        # Allow docking areas (key configuration)
        self.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        # Enable floating and closing features
        self.setFeatures(
            self.DockWidgetMovable |
            self.DockWidgetClosable |
            self.DockWidgetFloatable  # Must include this
        )
        # Connect global state signals
        global_state.design_created.connect(self.refresh_data)
        global_state.design_renamed.connect(self.handle_design_renamed)
        global_state.design_removed.connect(lambda _: self.refresh_data())
        global_state.current_design_changed.connect(self.update_current_item_highlight)
        global_state.design_updated.connect(self.refresh_data)

    def init_ui(self):
        """Initialize UI components"""
        central_widget = QWidget()
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ── Toolbar with New Project button ──
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(4, 4, 4, 4)
        toolbar.setSpacing(4)

        new_project_btn = QPushButton(tr("menu.file.new_project"))
        new_project_btn.setFixedHeight(26)
        new_project_btn.setStyleSheet("""
            QPushButton {
                background-color: #1a73e8; color: white;
                border: none; border-radius: 3px;
                padding: 0 12px; font-size: 12px; font-weight: bold;
            }
            QPushButton:hover { background-color: #1557b0; }
        """)
        new_project_btn.clicked.connect(self._open_new_project_dialog)
        toolbar.addWidget(new_project_btn)
        toolbar.addStretch()

        main_layout.addLayout(toolbar)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setStyleSheet("""
            QTreeWidget { border: none; background: white; }
            QTreeWidget::item { height: 28px; }
        """)
        main_layout.addWidget(self.tree)

        self.setWidget(central_widget)

        self.tree.itemClicked.connect(self.handle_item_click)
        self.tree.itemDoubleClicked.connect(self.show_design_details)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.show_context_menu)

    def refresh_data(self, _=None):
        """Unified full refresh method"""
        self.current_item = None
        self.design_data['children'].clear()

        # Directly get the latest design list from global_state
        for name in global_state.get_all_design_names():
            design = global_state.get_design(name)
            if design:  # Add None value protection
                self.design_data['children'][name] = self.convert_design_to_dict(design)

        # Rebuild the tree structure completely
        self.tree.clear()
        self.populate_tree()

        # Update the highlight display
        current_name = global_state.get_current_design_name()
        self.update_current_item_highlight(current_name)

    def _update_tree_item(self, design_name):
        """Update a single design node"""
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            if item.text(0) == design_name:
                self.tree.takeTopLevelItem(i)
                break
        new_item = QTreeWidgetItem(self.tree, [design_name])
        self.add_tree_children(new_item, self.design_data['children'][design_name]['children'])

    def convert_design_to_dict(self, design):
        """Convert design to nested dictionary structure"""
        def convert_node(obj):
            node = {'children': {}, 'is_leaf': False}
            if isinstance(obj, dict):
                for k, v in obj.items():
                    node['children'][k] = convert_node(v)
            elif hasattr(obj, '__dict__'):
                for attr, val in vars(obj).items():
                    if not attr.startswith('_') and val is not None:
                        node['children'][attr] = convert_node(val)
            elif isinstance(obj, list):
                for i, item in enumerate(obj):
                    node['children'][f"Item {i}"] = convert_node(item)
            else:
                node.update({'value': obj, 'is_leaf': True})
            return node
        return convert_node(design)

    def populate_tree(self):
        """Repaired tree construction method"""
        self.tree.clear()
        # Only display designs that exist in global_state
        valid_names = global_state.get_all_design_names()
        for design_name in list(self.design_data['children'].keys()):
            if design_name not in valid_names:
                del self.design_data['children'][design_name]

        # Rebuild all nodes
        for design_name, design_node in self.design_data['children'].items():
            top_item = QTreeWidgetItem(self.tree, [design_name])
            self.add_tree_children(top_item, design_node['children'])

    def add_tree_children(self, parent_item, children_dict):
        for key, node in children_dict.items():
            child_item = QTreeWidgetItem(parent_item, [key])
            if not node['is_leaf']:
                self.add_tree_children(child_item, node['children'])
            else:
                child_item.setText(1, str(node.get('value', '')))
                child_item.setData(1, Qt.UserRole, node.get('value'))

    def handle_item_click(self, item):
        """Handle item selection"""
        if item.parent() is None:
            design_name = item.text(0)
            try:
                global_state.update_current_design_name(design_name)
                self.design_selected.emit(design_name)
                self.highlight_item(item)
            except Exception as e:
                QMessageBox.warning(self, "Error", str(e))

    def highlight_item(self, item):
        """Highlight selected item"""
        if self.current_item:
            self.current_item.setForeground(0, QColor('black'))
            self.current_item.setFont(0, QFont())
        item.setForeground(0, QColor('blue'))
        item.setFont(0, QFont('Arial', 10, QFont.Bold))
        self.current_item = item

    def update_current_item_highlight(self, new_name):
        """Update highlight based on current design"""
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            if item.text(0) == new_name:
                self.highlight_item(item)
                break
        else:
            self.current_item = None

    def handle_design_renamed(self, old_name, new_name):
        """Handle design rename event"""
        self.refresh_data()
        if global_state.get_current_design_name() == new_name:
            self.update_current_item_highlight(new_name)

    def show_context_menu(self, pos):
        """Show context menu for design operations"""
        item = self.tree.itemAt(pos)
        menu = QMenu(self)

        if item and not item.parent():
            delete_action = menu.addAction(tr("dialog.confirm_delete"))
            delete_action.triggered.connect(partial(self.delete_design, item))

            rename_action = menu.addAction(tr("new_project.rename_design"))
            rename_action.triggered.connect(partial(self.rename_design, item))

            menu.addSeparator()

        new_project_action = menu.addAction(tr("menu.file.new_project"))
        new_project_action.triggered.connect(self._open_new_project_dialog)

        new_blank_action = menu.addAction(tr("new_project.quick_blank"))
        new_blank_action.triggered.connect(self.create_design)

        menu.exec_(self.tree.viewport().mapToGlobal(pos))

    # Add a confirmation dialog in the delete_design method
    def delete_design(self, item):
        """Add delete confirmation"""
        design_name = item.text(0)
        reply = QMessageBox.question(
            self,
            "Confirm Deletion",
            f"Are you sure you want to delete the design '{design_name}'?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            try:
                global_state.delete_design(design_name)
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))

    def rename_design(self, item):
        """Rename design using GlobalState API"""
        old_name = item.text(0)
        new_name, ok = QInputDialog.getText(self, "Rename", "New name:", text=old_name)
        if ok and new_name != old_name:
            try:
                global_state.rename_design(old_name, new_name)
            except Exception as e:
                QMessageBox.warning(self, "Error", str(e))

    def create_design(self):
        """Create new blank design using GlobalState API"""
        name, ok = QInputDialog.getText(
            self, tr("new_project.quick_blank"),
            tr("new_project.name")
        )
        if ok and name:
            try:
                global_state.create_design(name)
            except Exception as e:
                QMessageBox.warning(self, tr("dialog.error"), str(e))

    def _open_new_project_dialog(self):
        """Open the full New Project dialog."""
        try:
            from GUI.gui_modules.Menu.new_project_dialog import NewProjectDialog, generate_initial_code
        except ImportError:
            # Fallback to simple creation
            self.create_design()
            return

        dialog = NewProjectDialog(self)
        if dialog.exec_() != NewProjectDialog.Accepted:
            return

        config = dialog.get_project_config()
        project_name = config['name']
        project_dir = config['project_dir']

        try:
            os.makedirs(project_dir, exist_ok=True)

            design_name = project_name
            counter = 1
            while global_state.design_exists(design_name):
                design_name = f"{project_name}_{counter}"
                counter += 1

            global_state.create_design(design_name)
            current_design = global_state.get_design(design_name)

            if current_design and hasattr(current_design, 'gds') and hasattr(current_design.gds, 'options'):
                try:
                    current_design.gds.options.chip_width = config['chip_width_mm'] * 1000
                    current_design.gds.options.chip_height = config['chip_height_mm'] * 1000
                except Exception:
                    pass

            config_path = os.path.join(project_dir, f"{design_name}.txt")
            try:
                global_state.update_design_path(design_name, config_path)
            except Exception:
                pass

            if config.get('generate_code', True):
                code = generate_initial_code(config)
                code_path = os.path.join(project_dir, f"{design_name}_design.py")
                with open(code_path, 'w', encoding='utf-8') as f:
                    f.write(code)

                # Try to inject code into the code editor via main window
                if config.get('open_in_editor', True):
                    main_win = self.parent()
                    if main_win and hasattr(main_win, 'code_editor') and main_win.code_editor:
                        editor = main_win.code_editor
                        if hasattr(editor, 'code_edit'):
                            editor.code_edit.setPlainText(code)
                        elif hasattr(editor, 'set_code'):
                            editor.set_code(code)

            global_state.update_current_design_name(design_name)

            QMessageBox.information(
                self,
                tr("dialog.success"),
                tr("new_project.success").replace("{name}", design_name).replace(
                    "{path}", project_dir
                )
            )
        except Exception as e:
            QMessageBox.critical(
                self,
                tr("dialog.error"),
                tr("new_project.failed").replace("{error}", str(e))
            )

    def show_design_details(self, item):
        """Show design details using GlobalState API"""
        if item.parent() is None:
            design_name = item.text(0)
            metadata = global_state.get_design_metadata(design_name)
            if metadata:
                details = f"Design: {design_name}\nPath: {metadata[1]}"
                QMessageBox.information(self, "Design Details", details)
        else:
            self.show_property_value(item)

    def show_property_value(self, item):
        """Show property value"""
        property_name = item.text(0)
        property_value = item.data(1, Qt.UserRole)
        QMessageBox.information(
            self, "Property Value",
            f"Property: {property_name}\nValue: {property_value}"
        )

    def handle_exception(self, exc_type, exc_value, exc_traceback):
        """Handle uncaught exceptions"""
        QMessageBox.critical(
            self, "Error",
            f"Unhandled Exception:\nType: {exc_type}\nValue: {exc_value}"
        )
        sys.__excepthook__(exc_type, exc_value, exc_traceback)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    manager = DesignManager()
    manager.show()
    sys.exit(app.exec_())