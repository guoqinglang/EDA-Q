def set_stylesheet(app):
    """Set the global stylesheet for GJ-QEDA — professional quantum EDA look."""
    app.setStyleSheet("""
        /* ===== Global ===== */
        QWidget {
            font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
            font-size: 10pt;
            background-color: #EEF2F7;
            color: #1E293B;
        }

        QMainWindow {
            background-color: #F8FAFC;
        }

        /* ===== Menu Bar ===== */
        QMenuBar {
            background-color: #1E3A5F;
            color: #E2E8F0;
            padding: 2px 0;
            font-size: 10pt;
        }
        QMenuBar::item {
            padding: 6px 12px;
            background: transparent;
        }
        QMenuBar::item:selected {
            background-color: #2D5F8A;
            border-radius: 3px;
        }
        QMenu {
            background-color: #FFFFFF;
            border: 1px solid #CBD5E1;
            border-radius: 4px;
            padding: 4px 0;
        }
        QMenu::item {
            padding: 6px 30px 6px 20px;
            color: #334155;
        }
        QMenu::item:selected {
            background-color: #E0F2FE;
            color: #0369A1;
        }
        QMenu::separator {
            height: 1px;
            background-color: #E2E8F0;
            margin: 4px 10px;
        }

        /* ===== Toolbar ===== */
        QToolBar {
            background-color: #1E3A5F;
            border: none;
            padding: 3px 5px;
            spacing: 2px;
        }
        QToolButton {
            background-color: transparent;
            color: #E2E8F0;
            padding: 4px 6px;
            border-radius: 3px;
            font-size: 9pt;
        }
        QToolButton:hover {
            background-color: rgba(255, 255, 255, 0.12);
        }
        QToolButton:pressed {
            background-color: #0EA5E9;
            color: white;
        }
        QToolButton::menu-indicator {
            image: none;
        }

        /* ===== Buttons ===== */
        QPushButton {
            background-color: #FFFFFF;
            border: 1px solid #CBD5E1;
            color: #334155;
            min-width: 72px;
            padding: 6px 14px;
            border-radius: 5px;
            font-size: 10pt;
        }
        QPushButton:hover {
            background-color: #F0F9FF;
            border-color: #0EA5E9;
            color: #0369A1;
        }
        QPushButton:pressed {
            background-color: #0EA5E9;
            color: white;
            border-color: #0EA5E9;
        }
        QPushButton:disabled {
            background-color: #F1F5F9;
            color: #94A3B8;
            border-color: #E2E8F0;
        }

        /* ===== Tab Widget ===== */
        QTabWidget::pane {
            border: 1px solid #CBD5E1;
            border-radius: 0 0 6px 6px;
            background: white;
        }
        QTabBar::tab {
            background-color: #F1F5F9;
            border: 1px solid #CBD5E1;
            border-bottom: none;
            padding: 6px 16px;
            margin-right: -1px;
            border-top-left-radius: 5px;
            border-top-right-radius: 5px;
            color: #64748B;
            font-size: 10pt;
        }
        QTabBar::tab:selected {
            background-color: #FFFFFF;
            color: #0369A1;
            font-weight: bold;
            border-bottom: 2px solid #0EA5E9;
        }
        QTabBar::tab:hover:!selected {
            background-color: #E0F2FE;
        }

        /* ===== Status Bar ===== */
        QStatusBar {
            background-color: #1E3A5F;
            color: #E2E8F0;
            font-size: 9pt;
            padding: 2px;
        }
        QStatusBar::item {
            border: none;
        }

        /* ===== Input Fields ===== */
        QLineEdit, QSpinBox, QComboBox {
            padding: 5px 8px;
            border: 1px solid #CBD5E1;
            border-radius: 5px;
            background-color: #FFFFFF;
            color: #1E293B;
            selection-background-color: #BAE6FD;
        }
        QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
            border-color: #0EA5E9;
            outline: none;
        }
        QComboBox::drop-down {
            border: none;
            padding-right: 8px;
        }

        /* ===== Splitter ===== */
        QSplitter::handle {
            background-color: #CBD5E1;
        }
        QSplitter::handle:horizontal {
            width: 3px;
        }
        QSplitter::handle:vertical {
            height: 3px;
        }
        QSplitter::handle:hover {
            background-color: #0EA5E9;
        }

        /* ===== Dock / Group ===== */
        QGroupBox {
            border: 1px solid #CBD5E1;
            border-radius: 6px;
            margin-top: 12px;
            padding-top: 16px;
            background-color: #FFFFFF;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 12px;
            padding: 0 6px;
            color: #1E3A5F;
            font-weight: bold;
        }

        /* ===== ScrollBar ===== */
        QScrollBar:vertical {
            width: 8px;
            background: transparent;
        }
        QScrollBar::handle:vertical {
            background: #94A3B8;
            border-radius: 4px;
            min-height: 30px;
        }
        QScrollBar::handle:vertical:hover {
            background: #64748B;
        }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            height: 0;
        }
        QScrollBar:horizontal {
            height: 8px;
            background: transparent;
        }
        QScrollBar::handle:horizontal {
            background: #94A3B8;
            border-radius: 4px;
            min-width: 30px;
        }

        /* ===== Tooltip ===== */
        QToolTip {
            background-color: #1E293B;
            color: #F8FAFC;
            border: none;
            padding: 5px 8px;
            border-radius: 4px;
            font-size: 9pt;
        }

        /* ===== Canvas Background ===== */
        QWidget#canvas {
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #F0F9FF, stop:1 #E0F2FE);
            border: none;
        }

        /* ===== Progress ===== */
        QProgressBar {
            border: 1px solid #CBD5E1;
            border-radius: 4px;
            text-align: center;
            background: #F1F5F9;
        }
        QProgressBar::chunk {
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0EA5E9, stop:1 #06B6D4);
            border-radius: 3px;
        }
    """)

    def _setup_style(self):
        """Configure the browser-like stylesheet - Modification point 3"""
        self.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #C0C0C0;
                border-top: none;
                border-radius: 4px;
                margin: 0;
                background: white;
            }

            QTabBar {
                background: transparent;
                spacing: 2px;
                border: none;
            }

            /* Modification point 4: Corrected gradient syntax */
            QTabBar::tab {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,  /* ✅ Corrected to qlineargradient */
                                          stop:0 #F5F5F5, stop:1 #E5E5E5);
                border: 1px solid #C0C0C0;
                border-bottom-color: #C0C0C0;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
                min-width: 120px;
                height: 28px;
                padding: 4px 12px;
                margin-right: -1px;
                color: #404040;
                font: 13px 'Segoe UI';
            }

            QTabBar::tab:selected {
                background: white;
                border-color: #C0C0C0;
                border-bottom-color: white;
                margin-bottom: -1px;
            }

            QTabBar::tab:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,  /* ✅ Corrected to qlineargradient */
                                          stop:0 #F0F0F0, stop:1 #E0E0E0);
            }

            QTabBar::tab:disabled {
                color: #A0A0A0;
                background: #F0F0F0;
            }
        """)