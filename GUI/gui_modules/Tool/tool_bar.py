# state_manager.py
import os
import sys
import multiprocessing

from GUI.gui_modules.Tool.Widget.EquCir_Capacitance import DialogQubitCapacitance
from GUI.gui_modules.Tool.Widget.EquCir_CpCapitance import DialogCouplingCapacitance
from GUI.gui_modules.Tool.Widget.EquCir_CpInductance import DialogCouplingInductance
from GUI.icons.path_manager import get_icon_path

# Get the directory where the current script is located
current_path = os.path.dirname(os.path.abspath(__file__))
GUI_PATH = os.path.dirname(current_path)
PROJ_PATH = os.path.dirname(GUI_PATH)

# Add paths
sys.path.append(GUI_PATH)
sys.path.append(PROJ_PATH)

from typing import Optional
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtWidgets import QToolBar, QAction, QMenu, QDialog, QFileDialog
from PyQt5.QtGui import QIcon
from api.design import Design
from PyQt5.QtWidgets import QMessageBox  # Import QMessageBox for pop-up windows  
from GUI.gui_modules.Global.global_state import global_state  # Import global state management singleton
from GUI.gui_modules.Global.i18n import tr  # 国际化

from renderer.hfss.eigenmode import eigenmode 
from renderer.q3d.capative import capacitance

def worker1(option_name , file_path):
    if option_name == 'Hfss':
        ei = eigenmode()
        ei.run_eigenmode_simulation_from_gds(file_path) #文件名
    elif option_name == 'Q3d':
        ei = capacitance()
        ei.run_q3d_extraction_from_gds(file_path)


# Import all dialog classes (keep original)
from GUI.gui_modules.Tool.Widget.Widget_chiplayer import Dialog_ChipLayer
from GUI.gui_modules.Tool.Widget.Widget_RAlgorithm import Dialog_RAlgorithm
from GUI.gui_modules.Tool.Widget.Widget_RCavity import Dialog_RCavity
from GUI.gui_modules.Tool.Widget.Widget_Gds import Dialog_NestedDictViewer
from GUI.gui_modules.Tool.Widget.Widget_Pin import Dialog_pins
from GUI.gui_modules.Tool.Widget.Widget_Others import Dialog_Others
from GUI.gui_modules.Tool.Widget.Topo_Node import Dialog_Node
from GUI.gui_modules.Tool.Widget.Topo_RandomEdge import Dialog_RandomEdge
from GUI.gui_modules.Tool.Widget.Topo_CustomEdge import Dialog_CustomEdge
from GUI.gui_modules.Tool.Widget.Qubit_type import Dialog_Selection
from GUI.gui_modules.Tool.Widget.Qubit_Custom import Dialog_Qubit_Custom
from GUI.gui_modules.Tool.Widget.Generate_Tmls import Dialog_tmls
from GUI.gui_modules.Tool.Widget.Generate_Cpls import Dialog_cpls
from GUI.gui_modules.Tool.Widget.Generate_Ctls import Dialog_ctls
from GUI.gui_modules.Tool.Widget.Generate_Crosvs import Dialog_crosvs
from GUI.gui_modules.Tool.Widget.Sim_Xmon import Dialog_Xmon
from GUI.gui_modules.Tool.Widget.Sim_Trans import Dialog_Transmon
from GUI.gui_modules.Tool.Widget.Sim_Readout import Dialog_s21
from GUI.gui_modules.Tool.Widget.Widget_Integration import Dialog_Integration, Dialog_CrossPlatformExport

class ToolBarManager(QToolBar):
    def __init__(self, parent=None):
        super(ToolBarManager, self).__init__(parent)
        self.parent = parent
        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.setIconSize(QSize(32, 28))
        self.setStyleSheet("QToolButton { min-width: 120px; }")

        # Icon path
        self.icon_path = get_icon_path("toolbar", "icon_white")

        self.init_toolbar()

    def init_toolbar(self):
        """Initialize the toolbar (completely retain the original menu structure)"""
        buttons = [
            (tr("toolbar.import_topo"), "Algorithm"),
            (tr("toolbar.custom_topo"), "Topology"),
            (tr("toolbar.equiv_circuit"), "Circuit"),
            (tr("toolbar.gen_qubits"), "Qubit"),
            (tr("toolbar.gen_chiplayer"), "ChipLayer"),
            (tr("toolbar.readout_resonator"), "ReadoutResonator"),
            (tr("toolbar.gen_pin"), "GeneratePin"),
            (tr("toolbar.gen_lines"), "GenerateLine"),
            (tr("toolbar.routing"), "RoutingAlgorithm"),
            (tr("toolbar.modify_gds"), "GDS"),
            (tr("toolbar.simulation"), "Simulation"),
            (tr("toolbar.others"), "Others"),
            (tr("toolbar.renderer"), "Renderer"),
            (tr("toolbar.integration"), "Integration"),
            (tr("toolbar.ai_assistant"), "AIAssistant"),
            (tr("toolbar.clear"), "Clear"),
        ]

        for index, (button_text, object_name) in enumerate(buttons, start=1):
            action = QAction(QIcon(os.path.join(self.icon_path, f"{index}.png")), button_text, self)
            action.setObjectName(object_name)

            if object_name == "Topology":
                menu = QMenu(self)
                topology_options = [tr("toolbar.topo.gen_node"), tr("toolbar.topo.random_edge"), tr("toolbar.topo.custom_edge")]
                for option_name in topology_options:
                    menu_action = menu.addAction(option_name)
                    menu_action.triggered.connect(lambda checked, name=option_name: self.handle_topology_option(name))
                action.setMenu(menu)
                self.addAction(action)
            elif object_name == "Qubit":
                menu = QMenu(self)
                qubit_options = [tr("toolbar.qubit.from_topo"), tr("toolbar.qubit.custom")]
                for option_name in qubit_options:
                    menu_action = menu.addAction(option_name)
                    menu_action.triggered.connect(lambda checked, name=option_name: self.handle_qubit_option(name))
                action.setMenu(menu)
                self.addAction(action)
            elif object_name == "GenerateLine":
                menu = QMenu(self)
                line_options = [tr("toolbar.line.coupling"), tr("toolbar.line.control"), tr("toolbar.line.crossover"), tr("toolbar.line.transmission")]
                for option_name in line_options:
                    menu_action = menu.addAction(option_name)
                    menu_action.triggered.connect(lambda checked, name=option_name: self.handle_line_option(name))
                action.setMenu(menu)
                self.addAction(action)
            elif object_name == "Simulation":
                menu = QMenu(self)
                simulation_options = ["Xmon", "Transmon", "Readout"]
                for option_name in simulation_options:
                    menu_action = menu.addAction(option_name)
                    menu_action.triggered.connect(lambda checked, name=option_name: self.handle_simulation_option(name))
                action.setMenu(menu)
                self.addAction(action)
            elif object_name == "Renderer":
                menu = QMenu(self)
                simulation_options = ["Hfss", "Q3d"]
                for option_name in simulation_options:
                    menu_action = menu.addAction(option_name)
                    menu_action.triggered.connect(lambda checked, name=option_name: self.handle_renderer_option(name))
                action.setMenu(menu)
                self.addAction(action)
            elif object_name == "Circuit":
                menu = QMenu(self)
                circuit_options = [tr("toolbar.circuit.gen_equiv"), tr("toolbar.circuit.qubit_cap"),
                                   tr("toolbar.circuit.coupling_ind"), tr("toolbar.circuit.coupling_cap")]
                for option_name in circuit_options:
                    menu_action = menu.addAction(option_name)
                    menu_action.triggered.connect(lambda checked, name=option_name: self.handle_circuit_option(name))
                action.setMenu(menu)
                self.addAction(action)
            elif object_name == "Integration":
                menu = QMenu(self)
                integration_options = [
                    tr("toolbar.integration.platform"),
                    tr("toolbar.integration.klayout"),
                    tr("toolbar.integration.drc"),
                    tr("toolbar.integration.metal"),
                    tr("toolbar.integration.kqc"),
                    tr("toolbar.integration.export"),
                ]
                for option_name in integration_options:
                    menu_action = menu.addAction(option_name)
                    menu_action.triggered.connect(lambda checked, name=option_name: self.handle_integration_option(name))
                action.setMenu(menu)
                self.addAction(action)
            elif object_name == "AIAssistant":
                menu = QMenu(self)
                ai_options = [
                    tr("toolbar.ai.open_panel"),
                    tr("toolbar.ai.code_editor"),
                    tr("toolbar.ai.gen_script"),
                    tr("toolbar.ai.snapshot"),
                ]
                for option_name in ai_options:
                    menu_action = menu.addAction(option_name)
                    menu_action.triggered.connect(lambda checked, name=option_name: self.handle_ai_option(name))
                action.setMenu(menu)
                self.addAction(action)
            else:
                action.triggered.connect(lambda checked, name=object_name: self.handle_action(name))
                self.addAction(action)

            # Add a function for handling equivalent circuit options

    def get_current_design(self) -> Optional[Design]:
        current_name = global_state.get_current_design_name()
        return global_state.get_design(current_name) if current_name else None

    def handle_action(self, action_name):
        """Handle main button clicks (retain original if-elif structure)"""
        current_design = self.get_current_design()
        if not current_design:
            print("Error: No design loaded!")
            return

        try:
            if action_name == 'Algorithm':
                self.select_file()

            elif action_name == 'Circuit':
                print("Performing equivalent circuit construction operation")
                if not current_design.topology.positions:
                    QMessageBox.warning(self, "Warning", "Topology positions are empty. Cannot generate equivalent circuit.")
                else:
                    current_design.generate_equivalent_circuit()
                    current_design.equivalent_circuit.show()
            elif action_name == 'ChipLayer':
                print("Generating chip layer operation")
                self.parent.chip_layer = Dialog_ChipLayer(design=current_design)
                self.parent.chip_layer.designUpdated.connect(
                    lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                )
                self.parent.chip_layer.show()
            elif action_name == 'ReadoutResonator':
                print("Generating readout cavity operation")
                self.parent.RCavity = Dialog_RCavity(design=current_design)
                self.parent.RCavity.designUpdated.connect(
                    lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                )
                self.parent.RCavity.show()
            elif action_name == 'GeneratePin':
                print("Generating pin operation")
                self.parent.gener_pin = Dialog_pins(design=current_design)
                self.parent.gener_pin.designUpdated.connect(
                    lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                )
                self.parent.gener_pin.show()
            elif action_name == 'RoutingAlgorithm':
                print("Executing routing algorithm operation")
                self.parent.ralgorithm_dialog = Dialog_RAlgorithm(design=current_design)
                self.parent.ralgorithm_dialog.designUpdated.connect(
                    lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                )
                self.parent.ralgorithm_dialog.show()
            elif action_name == 'GDS':
                print("Modifying GDS layout operation")
                self.parent.gds_dialog = Dialog_NestedDictViewer(design=current_design)
                self.parent.gds_dialog.window_gds.designUpdated.connect(
                    lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                )
                self.parent.gds_dialog.show()
            elif action_name == 'Others':
                print("Other operations")
                self.parent.other_dialog = Dialog_Others(design=current_design)
                self.parent.other_dialog.designUpdated.connect(
                    lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                )
                self.parent.other_dialog.show()
            elif action_name == 'Clear':
                print("Executing clear operation")
                self.clear_action()

        except ValueError as e:
            print(f"Operation failed: {str(e)}")

    # All menu handling functions (retain original structure)
    def handle_topology_option(self, option_name):
        if current_design := self.get_current_design():
            try:
                if option_name == tr("toolbar.topo.gen_node"):
                    self.parent.node_dialog = Dialog_Node(design=current_design)
                    self.parent.node_dialog.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.node_dialog.exec_()
                elif option_name == tr("toolbar.topo.random_edge"):
                    self.parent.RandomEdge = Dialog_RandomEdge(design=current_design)
                    self.parent.RandomEdge.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.RandomEdge.exec_()
                elif option_name == tr("toolbar.topo.custom_edge"):
                    self.parent.CustomEdge = Dialog_CustomEdge(design=current_design)
                    self.parent.CustomEdge.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.CustomEdge.exec_()
            except KeyError:
                print(f"Unable to update design '{global_state.get_current_design_name()}'")

    def handle_qubit_option(self, option_name):
        if current_design := self.get_current_design():
            try:
                if option_name == tr("toolbar.qubit.from_topo"):
                    self.parent.qubit_type = Dialog_Selection(design=current_design)
                    self.parent.qubit_type.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.qubit_type.exec_()
                elif option_name == tr("toolbar.qubit.custom"):
                    self.parent.custom_qubit = Dialog_Qubit_Custom(design=current_design)
                    self.parent.custom_qubit.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.custom_qubit.exec_()
            except KeyError:
                print(f"Design '{global_state.get_current_design_name()}' does not exist")

    def handle_line_option(self, option_name):
        if current_design := self.get_current_design():
            try:
                if option_name == tr("toolbar.line.coupling"):
                    self.parent.cpl_dialog = Dialog_cpls(design=current_design)
                    self.parent.cpl_dialog.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.cpl_dialog.exec_()
                elif option_name == tr("toolbar.line.control"):
                    self.parent.ctl_dialog = Dialog_ctls(design=current_design)
                    self.parent.ctl_dialog.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.ctl_dialog.exec_()
                elif option_name == tr("toolbar.line.crossover"):
                    self.parent.crosvs_dialog = Dialog_crosvs(design=current_design)
                    self.parent.crosvs_dialog.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.crosvs_dialog.exec_()
                elif option_name == tr("toolbar.line.transmission"):
                    self.parent.tml_dialog = Dialog_tmls(design=current_design)
                    self.parent.tml_dialog.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.tml_dialog.exec_()
            except KeyError:
                print("Current design is unavailable")

    def handle_simulation_option(self, option_name):
        if current_design := self.get_current_design():
            try:
                if option_name == "Xmon":
                    self.parent.xmon_dialog = Dialog_Xmon(design=current_design)
                    self.parent.xmon_dialog.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.xmon_dialog.exec_()
                elif option_name == "Transmon":
                    self.parent.transmon_dialog = Dialog_Transmon(design=current_design)
                    self.parent.transmon_dialog.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.transmon_dialog.exec_()
                elif option_name == "Readout":
                    self.parent.readout_dialog = Dialog_s21(design=current_design)
                    self.parent.readout_dialog.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.readout_dialog.exec_()
            except KeyError:
                print("Unable to update design")

    def handle_renderer_option(self, option_name):
        if current_design := self.get_current_design():
            try:
                if option_name == "Hfss" or option_name == "Q3d" :
                    '''                    self.parent.xmon_dialog = Dialog_Xmon(design=current_design)
                    self.parent.xmon_dialog.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.xmon_dialog.exec_()'''
                    self.select_file_renderer(option_name)
                elif option_name == "Readout":
                    self.parent.readout_dialog = Dialog_s21(design=current_design)
                    self.parent.readout_dialog.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.readout_dialog.exec_()
            except KeyError:
                print("Unable to update design")

    def handle_circuit_option(self, option_name):
        """Process circuit parameter modification operations(Integrated dialog box version)"""
        if current_design := self.get_current_design():
            try:
                if option_name == tr("toolbar.circuit.gen_equiv"):
                    current_design.generate_equivalent_circuit()
                    current_design.equivalent_circuit.show()

                elif option_name == tr("toolbar.circuit.qubit_cap"):
                    self.parent.qubit_cap_dialog = DialogQubitCapacitance(design=current_design)
                    self.parent.qubit_cap_dialog.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.qubit_cap_dialog.exec_()

                elif option_name == tr("toolbar.circuit.coupling_ind"):
                    self.parent.coupling_ind_dialog = DialogCouplingInductance(design=current_design)
                    self.parent.coupling_ind_dialog.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.coupling_ind_dialog.exec_()

                elif option_name == tr("toolbar.circuit.coupling_cap"):
                    self.parent.coupling_cap_dialog = DialogCouplingCapacitance(design=current_design)
                    self.parent.coupling_cap_dialog.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.coupling_cap_dialog.exec_()
            except KeyError:
                QMessageBox.critical(
                    self.parent,
                    "Design Error",
                    f"Unable to update design '{global_state.get_current_design_name()}'\nPlease ensure the design contains the necessary components",
                    QMessageBox.Ok
                )
            except Exception as e:
                QMessageBox.critical(
                    self.parent,
                    "Operation Failed",
                    f"Operation execution failed: {str(e)}",
                    QMessageBox.Ok
                )
    def handle_integration_option(self, option_name):
        """Handle integration platform menu options"""
        if current_design := self.get_current_design():
            try:
                if option_name == tr("toolbar.integration.platform"):
                    self.parent.integration_dialog = Dialog_Integration(
                        design=current_design, parent=self.parent
                    )
                    self.parent.integration_dialog.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.integration_dialog.show()

                elif option_name == tr("toolbar.integration.klayout"):
                    try:
                        import tempfile
                        temp_gds = os.path.join(tempfile.gettempdir(), "gjqeda_klayout_view.gds")
                        current_design.gds.save_gds(temp_gds)
                        from integration.klayout_integration.viewer import KLayoutViewer
                        viewer = KLayoutViewer()
                        if viewer.is_gui_available:
                            viewer.open_gds(temp_gds)
                        else:
                            QMessageBox.warning(
                                self.parent, "KLayout Not Found",
                                "KLayout GUI is not installed or not found.\n"
                                "Please install KLayout from: https://www.klayout.de"
                            )
                    except Exception as e:
                        QMessageBox.critical(self.parent, tr("dialog.error"), f"Cannot open KLayout:\n{e}")

                elif option_name == tr("toolbar.integration.drc"):
                    self.parent.integration_dialog = Dialog_Integration(
                        design=current_design, parent=self.parent
                    )
                    self.parent.integration_dialog.tabs.setCurrentIndex(1)  # KLayout tab
                    self.parent.integration_dialog.show()

                elif option_name == tr("toolbar.integration.metal"):
                    self.parent.integration_dialog = Dialog_Integration(
                        design=current_design, parent=self.parent
                    )
                    self.parent.integration_dialog.tabs.setCurrentIndex(2)  # Metal tab
                    self.parent.integration_dialog.show()

                elif option_name == tr("toolbar.integration.kqc"):
                    self.parent.integration_dialog = Dialog_Integration(
                        design=current_design, parent=self.parent
                    )
                    self.parent.integration_dialog.tabs.setCurrentIndex(3)  # KQC tab
                    self.parent.integration_dialog.show()

                elif option_name == tr("toolbar.integration.export"):
                    self.parent.export_dialog = Dialog_CrossPlatformExport(
                        design=current_design, parent=self.parent
                    )
                    self.parent.export_dialog.designUpdated.connect(
                        lambda d: global_state.update_design(global_state.get_current_design_name(), d)
                    )
                    self.parent.export_dialog.show()

            except KeyError:
                QMessageBox.critical(
                    self.parent, "Design Error",
                    f"Unable to access design '{global_state.get_current_design_name()}'",
                    QMessageBox.Ok
                )
            except Exception as e:
                QMessageBox.critical(
                    self.parent, "Integration Error",
                    f"Integration operation failed: {str(e)}",
                    QMessageBox.Ok
                )

    def handle_ai_option(self, option_name):
        """Handle AI Assistant and Code Sync menu options"""
        try:
            if option_name == tr("toolbar.ai.open_panel"):
                if hasattr(self.parent, 'ai_panel'):
                    visible = not self.parent.ai_panel.isVisible()
                    self.parent.ai_panel.setVisible(visible)
                else:
                    QMessageBox.information(self.parent, tr("ai.title"),
                                            tr("dialog.info"))

            elif option_name == tr("toolbar.ai.code_editor"):
                if hasattr(self.parent, 'design_code_editor'):
                    visible = not self.parent.design_code_editor.isVisible()
                    self.parent.design_code_editor.setVisible(visible)
                else:
                    QMessageBox.information(self.parent, tr("code_editor.title"),
                                            tr("dialog.info"))

            elif option_name == tr("toolbar.ai.gen_script"):
                if hasattr(self.parent, 'code_generator'):
                    code = self.parent.code_generator.generate()
                    if hasattr(self.parent, 'design_code_editor'):
                        self.parent.design_code_editor.set_code(code)
                        self.parent.design_code_editor.setVisible(True)
                    QMessageBox.information(self.parent, tr("dialog.success"),
                                            tr("toolbar.ai.gen_script"))
                else:
                    QMessageBox.warning(self.parent, tr("dialog.warning"), tr("dialog.info"))

            elif option_name == tr("toolbar.ai.snapshot"):
                if current_design := self.get_current_design():
                    if hasattr(self.parent, 'synchronizer'):
                        code = self.parent.synchronizer.snapshot_design_to_code(current_design)
                        if hasattr(self.parent, 'design_code_editor'):
                            self.parent.design_code_editor.set_code(code)
                            self.parent.design_code_editor.setVisible(True)
                        QMessageBox.information(self.parent, tr("dialog.success"),
                                                tr("toolbar.ai.snapshot"))
                    else:
                        QMessageBox.warning(self.parent, tr("dialog.warning"), tr("dialog.info"))

        except Exception as e:
            QMessageBox.critical(self.parent, tr("dialog.error"), f"AI/CodeSync operation failed: {str(e)}")

    def select_file(self):
        """File selection logic (using GlobalState API)"""
        fileDialog = QFileDialog(self.parent)
        fileDialog.setWindowTitle(tr("dialog.select_topo_file"))
        fileDialog.setFileMode(QFileDialog.ExistingFiles)
        fileDialog.setNameFilter("QASM Files (*.qasm);;All Files (*)")

        if fileDialog.exec_() == QFileDialog.Accepted:
            if file_paths := fileDialog.selectedFiles():
                file_path = file_paths[0]
                try:
                    design_name = global_state.get_current_design_name()
                    # Use GlobalState to create and switch design
                    Import_design = Design(qasm_path=file_path)
                    global_state.update_design(design_name, Import_design)
                    # self.parent.display_area.show_topo_image('./picture/topology.png')
                except ValueError as e:
                    print(f"Import failed: {str(e)}")
                except Exception as e:
                    print(f"Unknown error: {str(e)}")


    def select_file_renderer(self , option_name):
        """File selection logic (using GlobalState API)"""
        fileDialog = QFileDialog(self.parent)
        fileDialog.setWindowTitle(tr("dialog.select_gds_file"))
        fileDialog.setFileMode(QFileDialog.ExistingFiles)
        fileDialog.setNameFilter("GDS Files (*.gds);;All Files (*)")

        if fileDialog.exec_() == QFileDialog.Accepted:
            if file_paths := fileDialog.selectedFiles():
                file_path = file_paths[0]
                try:
                    p = multiprocessing.Process(target = worker1, args=(option_name, file_path))
                    p.start()
                except ValueError as e:
                    print(f"Import failed: {str(e)}")
                except Exception as e:
                    print(f"Unknown error: {str(e)}")

    def clear_action(self):
        """Clear operation (reset via GlobalState)"""
        try:
            global_state.update_current_design_name("Initial Design")
            self.parent.display_area.clear_all()
            for dialog in self.parent.findChildren(QDialog):
                dialog.close()
            print(tr("status.interface_reset"))
        except ValueError as e:
            print(f"Reset failed: {str(e)}")
