"""
设置对话框 (SettingsDialog)
============================
提供语言切换、主题选择等全局配置。
"""

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QWidget,
    QLabel, QComboBox, QPushButton, QGroupBox, QFormLayout,
    QMessageBox, QFrame, QCheckBox, QSpinBox, QFontComboBox
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont, QIcon

from GUI.gui_modules.Global.i18n.language_manager import (
    LanguageManager, tr, SUPPORTED_LANGUAGES, LANG_ZH, LANG_EN
)


class SettingsDialog(QDialog):
    """
    GJ-QEDA 全局设置对话框。
    
    Signals:
        settings_changed: 设置发生变更时发出
    """
    settings_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("settings.title"))
        self.setMinimumSize(520, 420)
        self.setModal(True)
        self._original_lang = LanguageManager.current_language
        self._setup_ui()
        self._apply_style()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        # 标题
        title_label = QLabel(tr("settings.title"))
        title_label.setFont(QFont("Segoe UI", 16, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)

        # 分割线
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("color: #B0C4DE;")
        layout.addWidget(line)

        # Tab 页
        self.tab_widget = QTabWidget()
        layout.addWidget(self.tab_widget)

        # ---- 常规设置 ----
        general_tab = QWidget()
        general_layout = QVBoxLayout(general_tab)
        general_layout.setSpacing(16)

        # 语言设置
        lang_group = QGroupBox(tr("settings.language"))
        lang_group.setFont(QFont("Segoe UI", 11, QFont.Bold))
        lang_form = QFormLayout(lang_group)
        lang_form.setSpacing(10)

        self.lang_combo = QComboBox()
        for code, name in SUPPORTED_LANGUAGES.items():
            self.lang_combo.addItem(f"{name}  ({code})", code)
        # 选中当前语言
        current_idx = list(SUPPORTED_LANGUAGES.keys()).index(
            LanguageManager.current_language
        )
        self.lang_combo.setCurrentIndex(current_idx)
        lang_form.addRow(tr("settings.language") + ":", self.lang_combo)

        lang_hint = QLabel(tr("settings.language_hint"))
        lang_hint.setStyleSheet("color: #708090; font-size: 10pt; font-style: italic;")
        lang_form.addRow("", lang_hint)

        general_layout.addWidget(lang_group)

        # 编辑器设置
        editor_group = QGroupBox(tr("code_editor.title") if LanguageManager.current_language == LANG_ZH 
                                  else "Code Editor")
        editor_group.setFont(QFont("Segoe UI", 11, QFont.Bold))
        editor_form = QFormLayout(editor_group)
        editor_form.setSpacing(10)

        self.font_combo = QFontComboBox()
        self.font_combo.setCurrentFont(QFont("Consolas"))
        font_label = "编辑器字体:" if LanguageManager.current_language == LANG_ZH else "Editor Font:"
        editor_form.addRow(font_label, self.font_combo)

        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(8, 24)
        self.font_size_spin.setValue(12)
        size_label = "字号:" if LanguageManager.current_language == LANG_ZH else "Font Size:"
        editor_form.addRow(size_label, self.font_size_spin)

        self.line_numbers_check = QCheckBox(
            "显示行号" if LanguageManager.current_language == LANG_ZH else "Show Line Numbers"
        )
        self.line_numbers_check.setChecked(True)
        editor_form.addRow("", self.line_numbers_check)

        self.auto_save_check = QCheckBox(
            "自动保存" if LanguageManager.current_language == LANG_ZH else "Auto Save"
        )
        self.auto_save_check.setChecked(False)
        editor_form.addRow("", self.auto_save_check)

        general_layout.addWidget(editor_group)
        general_layout.addStretch()

        self.tab_widget.addTab(general_tab, tr("settings.general"))

        # ---- 底部按钮 ----
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self.apply_btn = QPushButton(tr("dialog.ok"))
        self.apply_btn.setMinimumWidth(100)
        self.apply_btn.clicked.connect(self._on_apply)

        self.cancel_btn = QPushButton(tr("dialog.cancel"))
        self.cancel_btn.setMinimumWidth(100)
        self.cancel_btn.clicked.connect(self.reject)

        btn_layout.addWidget(self.apply_btn)
        btn_layout.addWidget(self.cancel_btn)
        layout.addLayout(btn_layout)

    def _apply_style(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #F0F4F8;
            }
            QGroupBox {
                border: 1px solid #B0C4DE;
                border-radius: 6px;
                margin-top: 12px;
                padding-top: 18px;
                background-color: #FAFCFE;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 6px;
                color: #2C4A6B;
            }
            QComboBox, QSpinBox, QFontComboBox {
                padding: 5px 10px;
                border: 1px solid #B0C4DE;
                border-radius: 4px;
                background: white;
                min-width: 200px;
            }
            QComboBox:focus, QSpinBox:focus {
                border-color: #00B4D8;
            }
            QPushButton {
                padding: 8px 20px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton#apply_btn {
                background-color: #00B4D8;
                color: white;
                border: none;
            }
            QPushButton#apply_btn:hover {
                background-color: #0096B7;
            }
        """)
        self.apply_btn.setObjectName("apply_btn")

    def _on_apply(self):
        """应用设置"""
        new_lang = self.lang_combo.currentData()
        if new_lang != self._original_lang:
            LanguageManager.set_language(new_lang)
            QMessageBox.information(
                self,
                tr("dialog.info"),
                tr("settings.restart_required")
            )
        self.settings_changed.emit()
        self.accept()
