# -*- mode: python ; coding: utf-8 -*-
"""
GJ-QEDA PyInstaller Spec File
==============================
Build command:
    pyinstaller gj_qeda.spec

This produces a one-folder distribution in dist/GJ-QEDA/
"""

import os
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

PROJ_DIR = SPECPATH  # SPECPATH is already the directory containing the .spec file

# ── Detect extra binaries (e.g. ffi.dll for _ctypes) ──
_extra_binaries = []
_conda_prefix = os.environ.get('CONDA_PREFIX', '')
if _conda_prefix:
    _ffi_dll = os.path.join(_conda_prefix, 'Library', 'bin', 'ffi.dll')
    if os.path.isfile(_ffi_dll):
        _extra_binaries.append((_ffi_dll, '.'))

# ── Analysis ──
a = Analysis(
    ['main.py'],
    pathex=[PROJ_DIR],
    binaries=_extra_binaries,

    # Data files to bundle  (src, dest_in_bundle)
    datas=[
        # ── i18n translations ──
        (os.path.join(PROJ_DIR, 'GUI', 'gui_modules', 'Global', 'i18n', '*.json'),
         os.path.join('GUI', 'gui_modules', 'Global', 'i18n')),

        # ── Icons & logos ──
        (os.path.join(PROJ_DIR, 'GUI', 'icons'),
         os.path.join('GUI', 'icons')),

        # ── Pre-rendered images ──
        (os.path.join(PROJ_DIR, 'picture'),    'picture'),

        # ── Sample GDS output files ──
        (os.path.join(PROJ_DIR, 'output'),     'output'),

        # ── Component library data ──
        (os.path.join(PROJ_DIR, 'library'),    'library'),

        # ── API / func_modules / base / sub_tag data ──
        (os.path.join(PROJ_DIR, 'api'),        'api'),
        (os.path.join(PROJ_DIR, 'base'),       'base'),
        (os.path.join(PROJ_DIR, 'func_modules'), 'func_modules'),
        (os.path.join(PROJ_DIR, 'sub_tag'),    'sub_tag'),
        (os.path.join(PROJ_DIR, 'cmpnt_frame'), 'cmpnt_frame'),
        (os.path.join(PROJ_DIR, 'components'), 'components'),
        (os.path.join(PROJ_DIR, 'routing'),    'routing'),
        (os.path.join(PROJ_DIR, 'equ_circ'),   'equ_circ'),
        (os.path.join(PROJ_DIR, 'renderer'),   'renderer'),
        (os.path.join(PROJ_DIR, 'simulation'), 'simulation'),
        (os.path.join(PROJ_DIR, 'excel'),      'excel'),

        # ── Integration modules ──
        (os.path.join(PROJ_DIR, 'integration'), 'integration'),

        # ── SVG resources ──
        (os.path.join(PROJ_DIR, 'svg'),        'svg'),

        # ── Toolbox ──
        (os.path.join(PROJ_DIR, 'toolbox.py'), '.'),

        # ── GDS helper scripts (needed at runtime for design generation) ──
        (os.path.join(PROJ_DIR, 'generate_chip_gds.py'), '.'),
        (os.path.join(PROJ_DIR, 'prepare_all_images.py'), '.'),
        (os.path.join(PROJ_DIR, 'run_imported_design.py'), '.'),
        (os.path.join(PROJ_DIR, 'launch_all_designs.py'), '.'),
    ],

    hiddenimports=[
        # ── GUI modules ──
        'GUI',
        'GUI.testcode',
        'GUI.testcode.old_main',
        'GUI.gui_modules',
        'GUI.gui_modules.Manager',
        'GUI.gui_modules.Manager.design_manager',
        'GUI.gui_modules.Menu',
        'GUI.gui_modules.Menu.menu_bar',
        'GUI.gui_modules.Menu.new_project_dialog',
        'GUI.gui_modules.Menu.gds_processor',
        'GUI.gui_modules.Menu.physical_calculations',
        'GUI.gui_modules.Component',
        'GUI.gui_modules.Component.component_lib',
        'GUI.gui_modules.Component.component_config',
        'GUI.gui_modules.Component.component_handlers',
        'GUI.gui_modules.Component.Component_Actions',
        'GUI.gui_modules.Display',
        'GUI.gui_modules.Display.display_area',
        'GUI.gui_modules.Display.gds_editor',
        'GUI.gui_modules.Display.interactive_gds_editor',
        'GUI.gui_modules.Command',
        'GUI.gui_modules.Command.Python_Interpreter',
        'GUI.gui_modules.Tool',
        'GUI.gui_modules.Tool.tool_bar',
        'GUI.gui_modules.Tool.Widget',
        'GUI.gui_modules.Tool.Widget.Widget_Integration',
        'GUI.gui_modules.Global',
        'GUI.gui_modules.Global.global_state',
        'GUI.gui_modules.Global.global_parameters',
        'GUI.gui_modules.Global.styles',
        'GUI.gui_modules.Global.settings_dialog',
        'GUI.gui_modules.Global.i18n',
        'GUI.gui_modules.Global.i18n.language_manager',
        'GUI.gui_modules.CodeSync',
        'GUI.gui_modules.CodeSync.operation_recorder',
        'GUI.gui_modules.CodeSync.code_generator',
        'GUI.gui_modules.CodeSync.design_code_editor',
        'GUI.gui_modules.CodeSync.design_synchronizer',
        'GUI.gui_modules.AIAssistant',
        'GUI.gui_modules.AIAssistant.ai_panel',
        'GUI.icons',
        'GUI.icons.path_manager',

        # ── API & Core ──
        'api',
        'api.design',
        'api.topology',
        'api.gds',
        'api.tag',
        'api.equivalent_circuit',
        'base',
        'base.base',
        'func_modules',
        'func_modules.design',
        'toolbox',

        # ── Scientific ──
        'numpy',
        'numpy.core',
        'scipy',
        'matplotlib',
        'matplotlib.pyplot',
        'matplotlib.backends.backend_agg',
        'matplotlib.backends.backend_svg',
        'pandas',
        'networkx',
        'shapely',
        'shapely.geometry',
        'gdspy',
        'addict',
        'PIL',
        'PIL.Image',
        'svgwrite',
        'fpdf',

        # ── PyQt5 ──
        'PyQt5',
        'PyQt5.QtCore',
        'PyQt5.QtGui',
        'PyQt5.QtWidgets',
        'PyQt5.QtPrintSupport',
        'PyQt5.sip',

        # ── Standard Library ──
        'json',
        'math',
        'copy',
        'datetime',
        'logging',
        'importlib',
        'importlib.util',
        'subprocess',
        'traceback',
        'collections',
    ],

    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # ── Exclude conflicting Qt bindings ──
        'PySide2',
        'PySide6',
        'PyQt6',
        'shiboken2',
        'shiboken6',

        # ── Exclude heavy/unnecessary packages to reduce size ──
        'tkinter',
        'unittest',
        'test',
        'xmlrpc',
        'pydoc_data',
        'IPython',
        'jupyter',
        'notebook',
        'sphinx',
        'docutils',
        'django',
        'flask',
        'reflex',
        'redis',
        'sqlalchemy',
        'sqlmodel',
        'vtk',
        'pyvista',
        'sklearn',
        'scikit-learn',
        'geopandas',
        'folium',
        'branca',
        'fiona',
        'pyproj',
        'xyzservices',
        'qiskit',
        'qiskit_metal',
        'pyEPR',
        'qutip',
        'gmsh',
        'OCC',
        'pythonocc',
        'ansys',
        'pyaedt',
        'pyedb',
        'granian',
        'starlette',
        'uvicorn',
        'httpx',
        'httpcore',
        'aiohttp',
        'websockets',
        'socketio',
        'engineio',
    ],
    noarchive=False,
    optimize=0,
)

# ── PYZ ──
pyz = PYZ(a.pure)

# ── EXE ──
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='GJ-QEDA',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,          # Windowed application (no terminal)
    disable_windowed_traceback=False,
    argv_emulation=False,
    icon=os.path.join(PROJ_DIR, 'GUI', 'icons', 'logo', 'logo.ico'),

    # Windows version info
    version='version_info.txt',
)

# ── COLLECT (one-folder distribution) ──
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='GJ-QEDA',
)
