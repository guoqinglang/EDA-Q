"""
Sample design library panel.

Scans a local design repository and exposes common example files inside Q-EDA.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal, QPoint
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QTreeWidget,
    QTreeWidgetItem,
    QLineEdit,
    QPushButton,
    QLabel,
    QMenu,
)


SUPPORTED_SUFFIXES = {".json", ".gds", ".oas", ".py", ".ipynb"}


def _sample_type(path: Path) -> str:
    suffix = path.suffix.lower()
    if path.name.endswith(".qeda.json"):
        return "Q-EDA设计"
    if suffix == ".json":
        return "外部JSON"
    if suffix == ".gds":
        return "GDS"
    if suffix == ".oas":
        return "OASIS"
    if suffix == ".py":
        return "布局脚本"
    if suffix == ".ipynb":
        return "分析Notebook"
    return suffix or "文件"


class SampleLibraryPanel(QWidget):
    """Local sample/resource library for common chip designs."""

    file_activated = Signal(str)
    action_requested = Signal(str, str)

    def __init__(self, root_path: str, parent=None) -> None:
        super().__init__(parent)
        self._root_path = Path(root_path)
        self._setup_ui()
        self.reload()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)

        top_bar = QHBoxLayout()
        self._root_label = QLabel(str(self._root_path))
        self._root_label.setWordWrap(True)
        top_bar.addWidget(self._root_label, stretch=1)
        reload_btn = QPushButton("刷新")
        reload_btn.clicked.connect(self.reload)
        top_bar.addWidget(reload_btn)
        layout.addLayout(top_bar)

        self._search = QLineEdit()
        self._search.setPlaceholderText("搜索样例、脚本、GDS...")
        self._search.textChanged.connect(self._filter_tree)
        layout.addWidget(self._search)

        self._tree = QTreeWidget()
        self._tree.setHeaderLabels(["名称", "类型"])
        self._tree.setAlternatingRowColors(True)
        self._tree.itemDoubleClicked.connect(self._on_item_double_clicked)
        self._tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._tree.customContextMenuRequested.connect(self._on_context_menu)
        layout.addWidget(self._tree)

    def reload(self) -> None:
        self._tree.clear()
        if not self._root_path.exists():
            item = QTreeWidgetItem(self._tree, [str(self._root_path), "目录不存在"])
            item.setDisabled(True)
            return

        root_item = QTreeWidgetItem(self._tree, [self._root_path.name, "样例库"])
        root_item.setExpanded(True)
        self._populate_dir(root_item, self._root_path)
        self._tree.expandToDepth(1)

    def _populate_dir(self, parent_item: QTreeWidgetItem, directory: Path) -> bool:
        children_found = False

        subdirs = sorted([p for p in directory.iterdir() if p.is_dir()], key=lambda p: p.name.lower())
        files = sorted(
            [p for p in directory.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED_SUFFIXES],
            key=lambda p: p.name.lower(),
        )

        for subdir in subdirs:
            sub_item = QTreeWidgetItem(parent_item, [subdir.name, "目录"])
            has_children = self._populate_dir(sub_item, subdir)
            if not has_children:
                sub_item.setHidden(True)
            else:
                children_found = True

        for file_path in files:
            item = QTreeWidgetItem(parent_item, [file_path.name, _sample_type(file_path)])
            item.setData(0, Qt.ItemDataRole.UserRole, str(file_path))
            item.setToolTip(0, str(file_path))
            children_found = True

        return children_found

    def _filter_tree(self, text: str) -> None:
        needle = text.strip().lower()

        def apply(item: QTreeWidgetItem) -> bool:
            own_text = f"{item.text(0)} {item.text(1)}".lower()
            child_visible = False
            for i in range(item.childCount()):
                if apply(item.child(i)):
                    child_visible = True
            visible = (not needle) or (needle in own_text) or child_visible
            item.setHidden(not visible)
            return visible

        for i in range(self._tree.topLevelItemCount()):
            apply(self._tree.topLevelItem(i))

    def _on_item_double_clicked(self, item: QTreeWidgetItem) -> None:
        path = item.data(0, Qt.ItemDataRole.UserRole)
        if path:
            self.file_activated.emit(str(path))

    def _on_context_menu(self, pos: QPoint) -> None:
        item = self._tree.itemAt(pos)
        if not item:
            return
        path = item.data(0, Qt.ItemDataRole.UserRole)
        if not path:
            return
        file_path = Path(str(path))
        menu = QMenu(self)

        open_action = menu.addAction("导入/打开")
        open_action.triggered.connect(lambda: self.action_requested.emit(str(file_path), "open"))

        if file_path.suffix.lower() in {".gds", ".oas"}:
            summary_action = menu.addAction("查看GDS摘要")
            summary_action.triggered.connect(lambda: self.action_requested.emit(str(file_path), "summary"))
            browse_action = menu.addAction("只读版图浏览")
            browse_action.triggered.connect(lambda: self.action_requested.emit(str(file_path), "browse"))
            compare_action = menu.addAction("与当前设计导出对比")
            compare_action.triggered.connect(lambda: self.action_requested.emit(str(file_path), "compare"))

        open_dir_action = menu.addAction("打开所在目录")
        open_dir_action.triggered.connect(lambda: self.action_requested.emit(str(file_path), "open_dir"))

        menu.exec(self._tree.viewport().mapToGlobal(pos))

