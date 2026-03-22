"""
语言管理器 (LanguageManager)
==============================
全局单例，管理当前语言和翻译查找。

使用方式:
    from GUI.gui_modules.Global.i18n import tr
    label.setText(tr("File"))          # 自动根据当前语言返回对应翻译
    LanguageManager.set_language("zh")  # 切换为中文
"""

import json
import os
import logging
from PyQt5.QtCore import QObject, pyqtSignal

logger = logging.getLogger(__name__)

# 支持的语言
LANG_ZH = "zh"
LANG_EN = "en"
SUPPORTED_LANGUAGES = {
    LANG_ZH: "中文",
    LANG_EN: "English",
}

# 配置文件路径
_CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".gjqeda")
_CONFIG_FILE = os.path.join(_CONFIG_DIR, "settings.json")


class _LanguageManager(QObject):
    """
    语言管理器 (全局单例)。
    
    信号:
        language_changed: 语言切换时发出，携带新语言代码
    """
    language_changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._current_lang = LANG_ZH  # 默认中文
        self._translations = {}
        self._load_translations()
        self._load_saved_language()

    def _load_translations(self):
        """加载翻译文件"""
        i18n_dir = os.path.dirname(os.path.abspath(__file__))
        for lang in SUPPORTED_LANGUAGES:
            path = os.path.join(i18n_dir, f"{lang}.json")
            if os.path.exists(path):
                try:
                    with open(path, 'r', encoding='utf-8') as f:
                        self._translations[lang] = json.load(f)
                    logger.debug(f"Loaded {lang} translations: {len(self._translations[lang])} entries")
                except Exception as e:
                    logger.warning(f"Failed to load {lang}.json: {e}")
                    self._translations[lang] = {}
            else:
                self._translations[lang] = {}

    def _load_saved_language(self):
        """从配置文件加载保存的语言偏好"""
        try:
            if os.path.exists(_CONFIG_FILE):
                with open(_CONFIG_FILE, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    saved_lang = config.get("language", LANG_ZH)
                    if saved_lang in SUPPORTED_LANGUAGES:
                        self._current_lang = saved_lang
        except Exception:
            pass

    def _save_language(self):
        """保存语言偏好到配置文件"""
        try:
            os.makedirs(_CONFIG_DIR, exist_ok=True)
            config = {}
            if os.path.exists(_CONFIG_FILE):
                with open(_CONFIG_FILE, 'r', encoding='utf-8') as f:
                    config = json.load(f)
            config["language"] = self._current_lang
            with open(_CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"Failed to save language preference: {e}")

    @property
    def current_language(self) -> str:
        return self._current_lang

    @property
    def current_language_name(self) -> str:
        return SUPPORTED_LANGUAGES.get(self._current_lang, self._current_lang)

    def set_language(self, lang: str):
        """切换语言"""
        if lang not in SUPPORTED_LANGUAGES:
            logger.warning(f"Unsupported language: {lang}")
            return
        if lang != self._current_lang:
            self._current_lang = lang
            self._save_language()
            self.language_changed.emit(lang)
            logger.info(f"Language switched to: {SUPPORTED_LANGUAGES[lang]}")

    def translate(self, key: str) -> str:
        """
        翻译文本。
        
        查找逻辑:
        1. 在当前语言的翻译表中查找
        2. 如果找不到，返回 key 本身 (作为 fallback)
        """
        translations = self._translations.get(self._current_lang, {})
        return translations.get(key, key)

    def get_all_translations(self) -> dict:
        """获取当前语言的所有翻译"""
        return self._translations.get(self._current_lang, {})


# 全局单例
LanguageManager = _LanguageManager()


def tr(key: str) -> str:
    """
    全局翻译函数。
    
    用法: tr("File") -> "文件" (中文) 或 "File" (英文)
    """
    return LanguageManager.translate(key)
