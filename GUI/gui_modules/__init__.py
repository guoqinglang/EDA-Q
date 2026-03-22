"""
GUIModule initialization file
"""
import os
import sys

# Retrieve the directory where the current script is located
current_path = os.path.dirname(os.path.abspath(__file__))
GUI_PATH = os.path.dirname(current_path)
PROJ_PATH = os.path.dirname(GUI_PATH)

# Add path
sys.path.append(GUI_PATH)
sys.path.append(PROJ_PATH)

from GUI.gui_modules.Menu.menu_bar import MenuBarManager
from GUI.gui_modules.Tool.tool_bar import ToolBarManager
from GUI.gui_modules.Manager.design_manager import DesignManager
from GUI.gui_modules.Component.Component_Library import ComponentLibrary
from GUI.gui_modules.Display.display_area import DisplayArea
from GUI.gui_modules.Command.Python_Interpreter import PythonInterpreter

# 代码同步模块
from GUI.gui_modules.CodeSync.operation_recorder import OperationRecorder
from GUI.gui_modules.CodeSync.code_generator import CodeGenerator
from GUI.gui_modules.CodeSync.design_code_editor import DesignCodeEditor
from GUI.gui_modules.CodeSync.design_synchronizer import DesignSynchronizer

# AI 助手模块
from GUI.gui_modules.AIAssistant.ai_panel import AIAssistantPanel

# 国际化 & 设置
from GUI.gui_modules.Global.i18n import LanguageManager, tr
from GUI.gui_modules.Global.settings_dialog import SettingsDialog

__all__ = [
    'MenuBarManager',
    'ToolBarManager',
    'DesignManager',
    'ComponentLibrary',
    'DisplayArea',
    'PythonInterpreter',
    'OperationRecorder',
    'CodeGenerator',
    'DesignCodeEditor',
    'DesignSynchronizer',
    'AIAssistantPanel',
    'LanguageManager',
    'tr',
    'SettingsDialog',
]