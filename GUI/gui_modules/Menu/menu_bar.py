import os
import sys

from GUI.gui_modules.Menu.gds_processor import GDSProcessor
from GUI.gui_modules.Menu.physical_calculations import  LambdaQuarterFrequencyDialog
from GUI.gui_modules.Menu.new_project_dialog import NewProjectDialog, generate_initial_code
from GUI.gui_modules.Tool.Widget.Widget_Integration import Dialog_Integration, Dialog_CrossPlatformExport
from api.design import Design

# Get the directory where the current script is located
current_path = os.path.dirname(os.path.abspath(__file__))
GUI_PATH = os.path.dirname(current_path)
PROJ_PATH = os.path.dirname(GUI_PATH)

# Add paths
sys.path.append(GUI_PATH)
sys.path.append(PROJ_PATH)

from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import (QMenuBar,
                             QAction, QMenu, QFileDialog, QMessageBox)
from PyQt5.QtCore import pyqtSignal, QObject, QUrl
from GUI.gui_modules.Global.global_state import global_state  # Import global state
from GUI.gui_modules.Global.i18n import tr  # 国际化


class MenuBarManager(QObject):
    # New signals
    save_as_requested = pyqtSignal(str)  # Signal for save as path
    toggle_design_manager = pyqtSignal(bool)  # Signal for design manager visibility
    toggle_component_lib = pyqtSignal(bool)  # Signal for component library visibility
    toggle_python_interpreter = pyqtSignal(bool) # Signal for python interpreter visibility
    toggle_code_editor = pyqtSignal(bool)  # Signal for code editor visibility
    toggle_ai_panel = pyqtSignal(bool)  # Signal for AI panel visibility

    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent = parent
        self.menu_bar = self._create_menu_bar()

    def _create_menu_bar(self):
        """Create the complete menu structure (fixed version)"""
        menu_bar = QMenuBar()

        # Revised menu structure
        menus = {
            tr("menu.file"): [
                (tr("menu.file.new_project"), "Ctrl+N", self._handle_new_project),
                (tr("menu.file.open"), "Ctrl+O", self._handle_import),
                (tr("menu.file.save"), "Ctrl+S", self._handle_save),
                (tr("menu.file.save_as"), "Ctrl+Shift+S", self._handle_save_as),
                None,  # Separator
                self._create_export_drawing_submenu(),
                None,
                (tr("menu.file.exit"), "Ctrl+Q", self.parent.close)
            ],
            tr("menu.edit"): [
                (tr("menu.edit.undo"), "Ctrl+Z", self._handle_undo),
                (tr("menu.edit.redo"), "Ctrl+Y", self._handle_redo),
                (tr("menu.edit.export_gds"), "Ctrl+E", self._handle_export_gds),
                (tr("menu.edit.import_gds"), None, self._handle_import_gds),
                None,
                (tr("menu.edit.delete"), "Del", self._handle_delete)
            ],
            tr("menu.view"): [
                self._create_checkable_action(tr("menu.view.design_manager"), True, self._toggle_design_manager),
                self._create_checkable_action(tr("menu.view.component_library"), True, self._toggle_component_lib),
                self._create_checkable_action(tr("menu.view.python_interpreter"), True, self._toggle_python_interpreter),
                None,  # Separator
                self._create_checkable_action(tr("menu.view.code_editor"), True, self._toggle_code_editor),
                self._create_checkable_action(tr("menu.view.ai_assistant"), True, self._toggle_ai_panel),
            ],
            tr("menu.tools"): [
                # Add Physical Calculation submenu
                self._create_physical_calculation_submenu(),
                self._create_integration_submenu(),
                None,  # Separator
                (tr("menu.tools.settings"), None, self._handle_settings),
                (tr("menu.tools.options"), None, self._handle_options)
            ],
            tr("menu.help"): [
                (tr("menu.help.documentation"), "F1", self._handle_documentation),
                (tr("menu.help.about"), None, self._handle_about)
            ]
        }

        # Dynamically create menu items
        for menu_name, actions in menus.items():
            menu = menu_bar.addMenu(menu_name)
            for action_config in actions:
                if action_config is None:
                    menu.addSeparator()
                    continue

                if isinstance(action_config, QMenu):  # Processing submenus
                    menu.addMenu(action_config)
                elif isinstance(action_config, QAction):  # Process preset actions
                    menu.addAction(action_config)
                else:
                    # Standard menu items (text, Shortcut keys, Handler)
                    text, shortcut, handler = action_config
                    action = QAction(text, menu_bar)
                    if shortcut:
                        action.setShortcut(shortcut)
                    action.triggered.connect(handler)
                    menu.addAction(action)

        return menu_bar

    def _create_physical_calculation_submenu(self):
        """Create Physical Calculation submenu"""
        submenu = QMenu(tr("menu.tools.physical_calc"), self.parent)

        # Add new computing functions
        lambda4_action = QAction(tr("menu.tools.lambda4_freq"), submenu)
        lambda4_action.triggered.connect(self._handle_lambda4_frequency)
        submenu.addAction(lambda4_action)

        return submenu


    def _create_integration_submenu(self):
        """Create Integration Platform submenu"""
        submenu = QMenu(tr("menu.tools.integration"), self.parent)

        actions_config = [
            (tr("menu.tools.integration_panel"), self._handle_integration_panel),
            None,  # Separator
            (tr("menu.tools.view_klayout"), self._handle_view_klayout),
            (tr("menu.tools.drc_check"), self._handle_drc_check),
            None,
            (tr("menu.tools.sync_metal"), self._handle_sync_metal),
            (tr("menu.tools.kqc_import"), self._handle_kqc_import),
            None,
            (tr("menu.tools.cross_export"), self._handle_cross_export),
        ]

        for config in actions_config:
            if config is None:
                submenu.addSeparator()
            else:
                text, handler = config
                action = QAction(text, submenu)
                action.triggered.connect(handler)
                submenu.addAction(action)

        return submenu

    def _handle_integration_panel(self):
        """Open main integration platform dialog"""
        current_name = global_state.get_current_design_name()
        if not current_name:
            QMessageBox.warning(self.parent, tr("dialog.warning"), tr("dialog.no_active_design"))
            return
        current_design = global_state.get_design(current_name)
        self.parent.integration_dialog = Dialog_Integration(
            design=current_design, parent=self.parent
        )
        self.parent.integration_dialog.show()

    def _handle_view_klayout(self):
        """Open current design in KLayout"""
        current_name = global_state.get_current_design_name()
        if not current_name:
            QMessageBox.warning(self.parent, tr("dialog.warning"), tr("dialog.no_active_design"))
            return
        try:
            import tempfile
            current_design = global_state.get_design(current_name)
            temp_gds = os.path.join(tempfile.gettempdir(), "gjqeda_klayout_view.gds")
            current_design.gds.save_gds(temp_gds)
            from integration.klayout_integration.viewer import KLayoutViewer
            viewer = KLayoutViewer()

            if viewer.is_gui_available:
                viewer.open_gds(temp_gds)
                return

            # GUI exe not found — try to let user browse for it
            if viewer.is_api_available:
                # KLayout Python API is available, offer options
                reply = QMessageBox.question(
                    self.parent, "KLayout GUI",
                    "KLayout GUI executable was not found automatically.\n\n"
                    "The KLayout Python API is available and can be used for\n"
                    "GDS operations (DRC, merge, boolean, etc.).\n\n"
                    "Would you like to browse for the KLayout executable?\n"
                    "(If you don't have the GUI installed, click No to\n"
                    " load the design in the built-in 2D Editor instead.)",
                    QMessageBox.Yes | QMessageBox.No
                )
            else:
                reply = QMessageBox.question(
                    self.parent, "KLayout Not Found",
                    "KLayout is not installed.\n\n"
                    "Would you like to browse for the KLayout executable?\n\n"
                    "If you don't have KLayout installed:\n"
                    "  • Download GUI from: https://www.klayout.de\n"
                    "  • Or install Python API: pip install klayout\n\n"
                    "Click No to load in the built-in 2D Editor instead.",
                    QMessageBox.Yes | QMessageBox.No
                )

            if reply == QMessageBox.Yes:
                # Let user browse for KLayout
                from PyQt5.QtWidgets import QFileDialog as QFD
                exe_path, _ = QFD.getOpenFileName(
                    self.parent, "Locate KLayout Executable", "",
                    "Executables (*.exe);;All Files (*)" if os.name == 'nt'
                    else "All Files (*)"
                )
                if exe_path and os.path.isfile(exe_path):
                    viewer.set_klayout_path(exe_path)
                    viewer.open_gds(temp_gds)
                    self.parent.statusBar().showMessage(
                        f"KLayout opened: {exe_path}", 5000)
                    return

            # Fallback: load into the built-in 2D editor
            if hasattr(self.parent, 'display_area') and hasattr(self.parent.display_area, 'interactive_editor'):
                editor = self.parent.display_area.interactive_editor
                ok = editor.scene.load_gds_file(temp_gds)
                if ok:
                    editor._fit_view()
                    # Switch to the 2D editor tab
                    self.parent.display_area.setCurrentWidget(editor)
                    self.parent.statusBar().showMessage(
                        "Design loaded in 2D Editor (KLayout GUI not available)", 5000)
                else:
                    QMessageBox.warning(
                        self.parent, tr("dialog.warning"),
                        "Could not load the design into the 2D editor.\n"
                        "Please install KLayout or gdspy."
                    )

        except Exception as e:
            QMessageBox.critical(self.parent, tr("dialog.error"), f"Cannot open KLayout:\n{e}")

    def _handle_drc_check(self):
        """Open DRC check in integration panel"""
        current_name = global_state.get_current_design_name()
        if not current_name:
            QMessageBox.warning(self.parent, tr("dialog.warning"), tr("dialog.no_active_design"))
            return
        current_design = global_state.get_design(current_name)
        self.parent.integration_dialog = Dialog_Integration(
            design=current_design, parent=self.parent
        )
        self.parent.integration_dialog.tabs.setCurrentIndex(1)
        self.parent.integration_dialog.show()

    def _handle_sync_metal(self):
        """Open Metal sync in integration panel"""
        current_name = global_state.get_current_design_name()
        if not current_name:
            QMessageBox.warning(self.parent, tr("dialog.warning"), tr("dialog.no_active_design"))
            return
        current_design = global_state.get_design(current_name)
        self.parent.integration_dialog = Dialog_Integration(
            design=current_design, parent=self.parent
        )
        self.parent.integration_dialog.tabs.setCurrentIndex(2)
        self.parent.integration_dialog.show()

    def _handle_kqc_import(self):
        """Open KQCircuits import in integration panel"""
        current_name = global_state.get_current_design_name()
        if not current_name:
            QMessageBox.warning(self.parent, tr("dialog.warning"), tr("dialog.no_active_design"))
            return
        current_design = global_state.get_design(current_name)
        self.parent.integration_dialog = Dialog_Integration(
            design=current_design, parent=self.parent
        )
        self.parent.integration_dialog.tabs.setCurrentIndex(3)
        self.parent.integration_dialog.show()

    def _handle_cross_export(self):
        """Open cross-platform export dialog"""
        current_name = global_state.get_current_design_name()
        if not current_name:
            QMessageBox.warning(self.parent, tr("dialog.warning"), tr("dialog.no_active_design"))
            return
        current_design = global_state.get_design(current_name)
        self.parent.export_dialog = Dialog_CrossPlatformExport(
            design=current_design, parent=self.parent
        )
        self.parent.export_dialog.show()

    def _create_checkable_action(self, text, checked, handler):
        """Create a checkable action"""
        action = QAction(text, self.parent)
        action.setCheckable(True)
        action.setChecked(checked)
        action.triggered.connect(handler)
        return action

    def _handle_new_project(self):
        """Handle new project creation via the New Project dialog."""
        dialog = NewProjectDialog(self.parent)
        if dialog.exec_() != NewProjectDialog.Accepted:
            return

        config = dialog.get_project_config()
        project_name = config['name']
        project_dir = config['project_dir']

        try:
            # Create project directory
            os.makedirs(project_dir, exist_ok=True)

            # Check for name conflicts in GlobalState
            design_name = project_name
            counter = 1
            while global_state.design_exists(design_name):
                design_name = f"{project_name}_{counter}"
                counter += 1

            # Create the design in GlobalState
            global_state.create_design(design_name)
            current_design = global_state.get_design(design_name)

            # Apply chip parameters from dialog
            if current_design and hasattr(current_design, 'gds') and hasattr(current_design.gds, 'options'):
                try:
                    current_design.gds.options.chip_width = config['chip_width_mm'] * 1000
                    current_design.gds.options.chip_height = config['chip_height_mm'] * 1000
                except Exception:
                    pass

            # Save an initial config file in the project directory
            config_path = os.path.join(project_dir, f"{design_name}.txt")
            try:
                global_state.update_design_path(design_name, config_path)
            except Exception:
                pass

            # Generate initial design code if requested
            if config.get('generate_code', True):
                code = generate_initial_code(config)
                code_path = os.path.join(project_dir, f"{design_name}_design.py")
                with open(code_path, 'w', encoding='utf-8') as f:
                    f.write(code)

                # Populate code editor if available and requested
                if config.get('open_in_editor', True):
                    main_win = self.parent
                    # Try to set code in the code editor
                    if hasattr(main_win, 'code_editor') and main_win.code_editor:
                        editor = main_win.code_editor
                        if hasattr(editor, 'code_edit'):
                            editor.code_edit.setPlainText(code)
                        elif hasattr(editor, 'set_code'):
                            editor.set_code(code)

            # Set as current design
            global_state.update_current_design_name(design_name)

            QMessageBox.information(
                self.parent,
                tr("dialog.success"),
                tr("new_project.success").replace("{name}", design_name).replace(
                    "{path}", project_dir
                )
            )

        except Exception as e:
            QMessageBox.critical(
                self.parent,
                tr("dialog.error"),
                tr("new_project.failed").replace("{error}", str(e))
            )

    def _handle_import(self):
        """Handle design import operation (using import_options version)"""
        path, _ = QFileDialog.getOpenFileName(
            self.parent,
            tr("dialog.import_design_config"),
            "",
            "Configuration Files (*.txt);;All Files (*)"
        )

        if not path:
            return

        try:
            # Create a temporary design instance for import
            temp_design = Design()
            imported_options = temp_design.import_options(path)

            # Generate design name (based on file name + uniqueness check)
            base_name = os.path.splitext(os.path.basename(path))[0]
            design_name = base_name
            counter = 1
            while global_state.design_exists(design_name):
                design_name = f"{base_name}_{counter}"
                counter += 1

            # Create a formal design entry (with automatic path management)
            global_state.create_design(design_name)
            current_design = global_state.get_design(design_name)

            # Inject imported parameters into the new design
            current_design.inject_options(imported_options)

            # Automatically associate file path
            global_state.update_design_path(design_name, path)

            # Update current design
            global_state.update_current_design_name(design_name)

            QMessageBox.information(
                self.parent,
                tr("dialog.import_success"),
                f"Configuration successfully imported: {design_name}\nNumber of parameters: {len(imported_options)}"
            )
        except Exception as e:
            QMessageBox.critical(
                self.parent,
                tr("dialog.import_failed"),
                f"Import failed: {str(e)}\n{getattr(e, 'args', '')}"
            )

    # region File operation handling
    def _handle_save(self):
        """Handle save operation (supporting metadata path)"""
        try:
            current_name = global_state.get_current_design_name()
            if not current_name:
                QMessageBox.warning(self.parent, tr("dialog.warning"), tr("dialog.no_active_design"))
                return

            # Get existing metadata
            metadata = global_state.get_design_metadata(current_name)
            if not metadata:
                self._handle_save_as()
                return

            design_instance, existing_path = metadata

            if existing_path:
                # Use the design object's own export method
                design_instance.export_options(existing_path)
                QMessageBox.information(
                    self.parent,
                    tr("dialog.save_success"),
                    f"Design saved to: {existing_path}"
                )
            else:
                # Trigger save as if path does not exist
                self._handle_save_as()

        except Exception as e:
            QMessageBox.critical(
                self.parent,
                tr("dialog.save_failed"),
                f"Save failed: {str(e)}"
            )

    def _handle_save_as(self):
        """Handle save as operation (complete metadata update)"""
        try:
            current_name = global_state.get_current_design_name()
            if not current_name:
                QMessageBox.warning(self.parent, tr("dialog.warning"), tr("dialog.no_active_design"))
                return

            metadata = global_state.get_design_metadata(current_name)
            if not metadata:
                raise ValueError("Design metadata does not exist")

            design_instance, _ = metadata

            # Get suggested file name
            suggested_name = f"{current_name}.txt"

            # Pop up save dialog
            path, _ = QFileDialog.getSaveFileName(
                self.parent,
                tr("dialog.save_design_config"),
                suggested_name,
                "Configuration Files (*.txt);;All Files (*)"
            )

            if not path:
                return

            # Ensure file extension
            if not path.lower().endswith(".txt"):
                path += ".txt"

            # Call the design object's export method
            design_instance.export_options(path)

            # Update the path in the global state
            global_state.update_design_path(current_name, path)

            QMessageBox.information(
                self.parent,
                tr("dialog.save_success"),
                f"Configuration saved to: {path}\nPath updated"
            )

        except Exception as e:
            QMessageBox.critical(
                self.parent,
                tr("dialog.save_failed"),
                f"Save failed: {str(e)}"
            )

    # endregion
    # region Edit operation handling
    def _handle_undo(self):
        """Undo operation"""
        if global_state.can_undo():
            try:
                global_state.undo()
            except NotImplementedError as e:
                QMessageBox.warning(self.parent, "Warning", str(e))

    def _handle_redo(self):
        """Redo operation"""
        if global_state.can_redo():
            try:
                global_state.redo()
            except NotImplementedError as e:
                QMessageBox.warning(self.parent, "Warning", str(e))

    def _handle_delete(self):
        """Delete current design"""
        current_name = global_state.get_current_design_name()
        if current_name:
            reply = QMessageBox.question(
                self.parent, tr("dialog.confirm_delete"),
                tr("dialog.delete_design_confirm").replace("{name}", current_name),
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                try:
                    global_state.delete_design(current_name)
                except Exception as e:
                    QMessageBox.critical(self.parent, "Error", str(e))

    # endregion

    # region View operation handling
    def _toggle_design_manager(self, state):
        """Toggle design manager visibility"""
        self.toggle_design_manager.emit(state)

    def _toggle_component_lib(self, state):
        """Toggle component library visibility"""
        self.toggle_component_lib.emit(state)

    def _toggle_python_interpreter(self, state):
        """Toggle python interpreter visibility"""
        self.toggle_python_interpreter.emit(state)

    def _toggle_code_editor(self, state):
        """Toggle code editor visibility"""
        self.toggle_code_editor.emit(state)

    def _toggle_ai_panel(self, state):
        """Toggle AI panel visibility"""
        self.toggle_ai_panel.emit(state)

    # endregion

    # region Tool and Help operations
    def _handle_settings(self):
        """Open GJ-QEDA settings dialog"""
        from GUI.gui_modules.Global.settings_dialog import SettingsDialog
        dialog = SettingsDialog(self.parent)
        dialog.exec_()

    def _handle_options(self):
        """Open options dialog (opens settings)"""
        self._handle_settings()

    def _handle_documentation(self):
        """Open local documentation"""
        cur_dir = os.path.dirname(os.path.abspath(__file__))
        doc_path = os.path.join(cur_dir, "../../tutorial.pdf")
        if os.path.exists(doc_path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(doc_path))
        else:
            QMessageBox.warning(self.parent, "Error", "Documentation file not found")

    def _handle_about(self):
        """Show about dialog"""
        QMessageBox.about(
            self.parent,
            tr("app.about.title"),
            tr("app.about.text")
        )

    # endregion

    def _handle_export_gds(self):
        """Handle GDS export operation"""
        current_name = global_state.get_current_design_name()
        if not current_name:
            QMessageBox.warning(self.parent, tr("dialog.warning"), tr("dialog.no_active_design"))
            return

        try:
            current_design = global_state.get_design(current_name)
            if not current_design:
                raise ValueError("Unable to get design object")

            path, _ = QFileDialog.getSaveFileName(
                self.parent,
                tr("dialog.export_gds_file"),
                "",
                "GDSII Files (*.gds);;All Files (*)"
            )

            if not path:
                return

            if not path.lower().endswith(".gds"):
                path += ".gds"

            saved_path = current_design.gds.save_gds(path)

            QMessageBox.information(
                self.parent,
                tr("dialog.export_success"),
                f"GDS file successfully exported to: {saved_path}"
            )
        except Exception as e:
            QMessageBox.critical(
                self.parent,
                tr("dialog.export_failed"),
                f"Export failed: {str(e)}"
            )

    def _handle_import_gds(self):
        """Handle GDS import operation"""
        path, _ = QFileDialog.getOpenFileName(
            self.parent,
            tr("dialog.import_gds_file"),
            "",
            "GDSII Files (*.gds);;All Files (*)"
        )

        if not path:
            return

        from PyQt5.QtWidgets import QInputDialog, QMessageBox
        component_type, ok = QInputDialog.getText(
            self.parent,
            "Component Type",
            "Enter the component category name (e.g., cpw_components):",
            text="cpw_components"
        )

        if not ok or not component_type:
            return

        try:
            result = GDSProcessor.parse_gds(path, component_type)
            if result:
                QMessageBox.information(
                    self.parent,
                    tr("dialog.import_success"),
                    f"The GDS file has been successfully parsed and added to the {component_type} category!"
                )
            else:
                QMessageBox.warning(
                    self.parent,
                    tr("dialog.warning"),
                    "The GDS file was parsed but no valid components were generated."
                )
        except Exception as e:
            QMessageBox.critical(
                self.parent,
                tr("dialog.import_failed"),
                f"Import failed: {str(e)}"
            )

    # =================================================================
    # Export Drawing (JPG / PDF / PNG / SVG)
    # =================================================================

    def _create_export_drawing_submenu(self):
        """Create Export Drawing submenu with JPG, PDF, PNG, SVG, GDS options"""
        submenu = QMenu(tr("menu.file.export_drawing"), self.parent)

        export_items = [
            (tr("menu.file.export_jpg"), "Ctrl+Shift+J", self._handle_export_jpg),
            (tr("menu.file.export_pdf"), "Ctrl+Shift+P", self._handle_export_pdf),
            (tr("menu.file.export_png"), None, self._handle_export_png),
            (tr("menu.file.export_svg"), None, self._handle_export_svg),
            None,
            (tr("menu.file.export_gds_file"), "Ctrl+E", self._handle_export_gds),
        ]

        for cfg in export_items:
            if cfg is None:
                submenu.addSeparator()
            else:
                text, shortcut, handler = cfg
                action = QAction(text, submenu)
                if shortcut:
                    action.setShortcut(shortcut)
                action.triggered.connect(handler)
                submenu.addAction(action)

        return submenu

    def _get_gds_source_pixmap(self):
        """Get the best available GDS rendering as QPixmap for export."""
        display = getattr(self.parent, 'display_area', None)
        if display is None:
            return None

        # Prefer original-resolution pixmap stored during rendering
        if hasattr(display, '_gds_pixmap_orig') and display._gds_pixmap_orig and not display._gds_pixmap_orig.isNull():
            return display._gds_pixmap_orig

        # Fallback: read current GDS image from disk
        if hasattr(display, 'gds_image_path') and display.gds_image_path:
            from PyQt5.QtGui import QPixmap as QP
            pm = QP(display.gds_image_path)
            if not pm.isNull():
                return pm

        # Fallback: render from topology image
        if hasattr(display, '_topo_pixmap_orig') and display._topo_pixmap_orig and not display._topo_pixmap_orig.isNull():
            return display._topo_pixmap_orig

        return None

    def _handle_export_jpg(self):
        """Export design drawing as JPG"""
        pixmap = self._get_gds_source_pixmap()
        if pixmap is None:
            QMessageBox.warning(self.parent, tr("dialog.warning"), tr("dialog.no_gds_image"))
            return
        path, _ = QFileDialog.getSaveFileName(
            self.parent, tr("dialog.export_jpg"), "",
            "JPEG Images (*.jpg *.jpeg);;All Files (*)")
        if not path:
            return
        if not path.lower().endswith(('.jpg', '.jpeg')):
            path += '.jpg'
        try:
            pixmap.save(path, "JPEG", 95)
            QMessageBox.information(self.parent, tr("dialog.export_success"),
                                    tr("dialog.export_drawing_success").replace("{path}", path))
            self.parent.statusBar().showMessage(tr("status.export_complete").replace("{path}", path), 5000)
        except Exception as e:
            QMessageBox.critical(self.parent, tr("dialog.export_failed"),
                                 tr("dialog.export_drawing_failed").replace("{error}", str(e)))

    def _handle_export_pdf(self):
        """Export design drawing as PDF with high-quality vector-like rendering"""
        pixmap = self._get_gds_source_pixmap()
        if pixmap is None:
            QMessageBox.warning(self.parent, tr("dialog.warning"), tr("dialog.no_gds_image"))
            return
        path, _ = QFileDialog.getSaveFileName(
            self.parent, tr("dialog.export_pdf"), "",
            "PDF Documents (*.pdf);;All Files (*)")
        if not path:
            return
        if not path.lower().endswith('.pdf'):
            path += '.pdf'
        try:
            from PyQt5.QtCore import QMarginsF, QSizeF
            from PyQt5.QtGui import QPainter as QPT
            from PyQt5.QtPrintSupport import QPrinter

            printer = QPrinter(QPrinter.HighResolution)
            printer.setOutputFormat(QPrinter.PdfFormat)
            printer.setOutputFileName(path)

            # Page size matches image aspect ratio (A4-ish but adapted)
            pw, ph = pixmap.width(), pixmap.height()
            if pw <= 0 or ph <= 0:
                raise ValueError("Invalid pixmap size")
            page_w_mm = 297  # A4 landscape width in mm
            page_h_mm = page_w_mm * ph / pw
            if page_h_mm > 420:
                page_h_mm = 420
                page_w_mm = page_h_mm * pw / ph

            from PyQt5.QtGui import QPageSize, QPageLayout
            page_size = QPageSize(QSizeF(page_w_mm, page_h_mm), QPageSize.Millimeter)
            layout = QPageLayout(page_size, QPageLayout.Landscape, QMarginsF(5, 5, 5, 5))
            printer.setPageLayout(layout)

            painter = QPT()
            painter.begin(printer)
            # Scale pixmap to fill the printable area
            target_rect = painter.viewport()
            img_rect = pixmap.rect()
            # Fit while keeping aspect ratio
            scaled = pixmap.scaled(target_rect.size(), 1, 1)  # KeepAspectRatio, SmoothTransformation
            x_off = (target_rect.width() - scaled.width()) // 2
            y_off = (target_rect.height() - scaled.height()) // 2
            painter.drawPixmap(x_off, y_off, scaled)

            # Title text
            from PyQt5.QtGui import QFont as QFN
            painter.setFont(QFN("Microsoft YaHei", 8))
            current_name = global_state.get_current_design_name() or "GJ-QEDA Design"
            import time
            footer = f"{current_name}  |  GJ-QEDA  |  {time.strftime('%Y-%m-%d %H:%M')}"
            painter.drawText(target_rect.left() + 20, target_rect.bottom() - 10, footer)

            painter.end()

            QMessageBox.information(self.parent, tr("dialog.export_success"),
                                    tr("dialog.export_drawing_success").replace("{path}", path))
            self.parent.statusBar().showMessage(tr("status.export_complete").replace("{path}", path), 5000)
        except Exception as e:
            QMessageBox.critical(self.parent, tr("dialog.export_failed"),
                                 tr("dialog.export_drawing_failed").replace("{error}", str(e)))

    def _handle_export_png(self):
        """Export design drawing as PNG"""
        pixmap = self._get_gds_source_pixmap()
        if pixmap is None:
            QMessageBox.warning(self.parent, tr("dialog.warning"), tr("dialog.no_gds_image"))
            return
        path, _ = QFileDialog.getSaveFileName(
            self.parent, tr("dialog.export_png"), "",
            "PNG Images (*.png);;All Files (*)")
        if not path:
            return
        if not path.lower().endswith('.png'):
            path += '.png'
        try:
            pixmap.save(path, "PNG")
            QMessageBox.information(self.parent, tr("dialog.export_success"),
                                    tr("dialog.export_drawing_success").replace("{path}", path))
            self.parent.statusBar().showMessage(tr("status.export_complete").replace("{path}", path), 5000)
        except Exception as e:
            QMessageBox.critical(self.parent, tr("dialog.export_failed"),
                                 tr("dialog.export_drawing_failed").replace("{error}", str(e)))

    def _handle_export_svg(self):
        """Export design drawing as SVG"""
        current_name = global_state.get_current_design_name()
        if not current_name:
            QMessageBox.warning(self.parent, tr("dialog.warning"), tr("dialog.no_active_design"))
            return
        path, _ = QFileDialog.getSaveFileName(
            self.parent, tr("dialog.export_svg"), "",
            "SVG Files (*.svg);;All Files (*)")
        if not path:
            return
        if not path.lower().endswith('.svg'):
            path += '.svg'
        try:
            current_design = global_state.get_design(current_name)
            current_design.gds.save_svg(path=path)
            QMessageBox.information(self.parent, tr("dialog.export_success"),
                                    tr("dialog.export_drawing_success").replace("{path}", path))
            self.parent.statusBar().showMessage(tr("status.export_complete").replace("{path}", path), 5000)
        except Exception as e:
            QMessageBox.critical(self.parent, tr("dialog.export_failed"),
                                 tr("dialog.export_drawing_failed").replace("{error}", str(e)))

    def _handle_lambda4_frequency(self):
        """Handle λ/4 Frequency calculation"""
        dialog = LambdaQuarterFrequencyDialog(self.parent)
        dialog.exec_()