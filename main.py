# -*- coding: utf-8 -*-
"""
GJ-QEDA — Quantum Chip Design Automation Platform
===================================================
Standalone Windows application entry point.
This module bootstraps the application, shows a splash screen,
and launches the main window.
"""

__version__ = "1.0.0"
__app_name__ = "GJ-QEDA"

import sys
import os
import traceback

# ── Ensure the project root is on sys.path ──
if getattr(sys, 'frozen', False):
    # Running as a PyInstaller bundle
    APP_DIR = os.path.dirname(sys.executable)
    BASE_DIR = sys._MEIPASS  # type: ignore[attr-defined]
else:
    # Running from source
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
    BASE_DIR = APP_DIR

sys.path.insert(0, BASE_DIR)
os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"

import logging
logging.basicConfig(
    level=logging.ERROR,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def _resource_path(relative_path: str) -> str:
    """Resolve a path that works both in dev and in a frozen bundle."""
    return os.path.join(BASE_DIR, relative_path)


def main():
    from PyQt5.QtWidgets import QApplication, QSplashScreen, QMessageBox
    from PyQt5.QtGui import QPixmap, QFont, QColor, QPainter, QIcon
    from PyQt5.QtCore import Qt, QTimer

    # ── High-DPI ──
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName(__app_name__)
    app.setApplicationVersion(__version__)
    app.setOrganizationName("GJ-QEDA")
    app.setFont(QFont("Microsoft YaHei", 9))

    # ── Application Icon ──
    icon_path = _resource_path(os.path.join("GUI", "icons", "logo", "logo.ico"))
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    # ── Splash Screen ──
    splash_pix = _create_splash_pixmap()
    splash = QSplashScreen(splash_pix, Qt.WindowStaysOnTopHint)
    splash.show()
    app.processEvents()

    def _splash_msg(msg):
        splash.showMessage(
            f"  {msg}",
            Qt.AlignBottom | Qt.AlignLeft,
            QColor("#ffffff")
        )
        app.processEvents()

    try:
        _splash_msg("Loading core modules...")
        from GUI.testcode.old_main import MyMainWindow

        _splash_msg("Initializing main window...")
        window = MyMainWindow()
        window.setWindowTitle(f"{__app_name__} v{__version__} — Quantum Chip Design Automation")

        if os.path.exists(icon_path):
            window.setWindowIcon(QIcon(icon_path))

        _splash_msg("Loading design library...")
        from launch_all_designs import DesignSelectorPanel, DESIGNS, load_design

        selector = DesignSelectorPanel(window)
        window.addDockWidget(Qt.LeftDockWidgetArea, selector)

        _splash_msg("Ready.")
        window.showMaximized()
        splash.finish(window)

        # Re-fit images when switching tabs
        def _on_tab_changed(idx):
            da = window.display_area
            if idx == 0 and da._topo_pixmap_orig:
                QTimer.singleShot(50, lambda: da.show_topo_image(da.topo_image_path))
            elif idx == 1 and da._gds_pixmap_orig:
                QTimer.singleShot(50, lambda: da.show_gds_image(da.gds_image_path))
        window.display_area.currentChanged.connect(_on_tab_changed)

        # Auto-load first design
        def _auto_load():
            if DESIGNS:
                load_design(window, DESIGNS[0])
                selector.current_label.setText(
                    f"✓ {DESIGNS[0]['name']}\n{DESIGNS[0]['description']}"
                )
                selector.list_widget.setCurrentRow(0)

        QTimer.singleShot(800, _auto_load)

    except Exception as exc:
        splash.close()
        QMessageBox.critical(
            None,
            f"{__app_name__} — Startup Error",
            f"Failed to initialize the application:\n\n{exc}\n\n{traceback.format_exc()}"
        )
        sys.exit(1)

    sys.exit(app.exec_())


def _create_splash_pixmap() -> "QPixmap":
    """Generate a professional splash screen pixmap."""
    from PyQt5.QtGui import QPixmap, QPainter, QColor, QFont, QLinearGradient, QPen
    from PyQt5.QtCore import Qt, QRect

    W, H = 620, 380
    pix = QPixmap(W, H)

    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)

    # Background gradient
    grad = QLinearGradient(0, 0, W, H)
    grad.setColorAt(0.0, QColor("#0d1b2a"))
    grad.setColorAt(0.5, QColor("#1b2838"))
    grad.setColorAt(1.0, QColor("#0a1628"))
    painter.fillRect(0, 0, W, H, grad)

    # Decorative line
    painter.setPen(QPen(QColor("#1a73e8"), 3))
    painter.drawLine(40, H - 80, W - 40, H - 80)

    # App name
    painter.setPen(QColor("#ffffff"))
    painter.setFont(QFont("Segoe UI", 36, QFont.Bold))
    painter.drawText(QRect(0, 60, W, 60), Qt.AlignCenter, __app_name__)

    # Subtitle
    painter.setPen(QColor("#88b4e8"))
    painter.setFont(QFont("Segoe UI", 13))
    painter.drawText(QRect(0, 130, W, 30), Qt.AlignCenter,
                     "Quantum Chip Design Automation Platform")

    # Version
    painter.setPen(QColor("#5588bb"))
    painter.setFont(QFont("Segoe UI", 10))
    painter.drawText(QRect(0, 170, W, 24), Qt.AlignCenter,
                     f"Version {__version__}")

    # Integration badges
    painter.setPen(QColor("#446688"))
    painter.setFont(QFont("Segoe UI", 9))
    painter.drawText(QRect(0, 210, W, 20), Qt.AlignCenter,
                     "Qiskit Metal  •  KLayout  •  KQCircuits")

    # Copyright
    painter.setPen(QColor("#334466"))
    painter.setFont(QFont("Segoe UI", 8))
    painter.drawText(QRect(0, H - 55, W, 20), Qt.AlignCenter,
                     "© 2025-2026 GJ-QEDA Team. All rights reserved.")

    # Loading area
    painter.setPen(QColor("#ffffff"))
    painter.setFont(QFont("Segoe UI", 9))
    painter.drawText(QRect(30, H - 35, W - 60, 20),
                     Qt.AlignLeft | Qt.AlignVCenter,
                     "Initializing...")

    painter.end()
    return pix


if __name__ == "__main__":
    main()
