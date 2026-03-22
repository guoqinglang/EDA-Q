"""
Q-EDA Application Entry Point.

Bootstraps all five layers:
  1. Load configuration
  2. Initialize logging
  3. Start Core Engine services
  4. Start Application Layer (FastAPI sidecar in background thread)
  5. Launch UI Layer (PySide6 main window on main thread)
  6. Optionally connect to AetherQ Gateway

The PySide6 event loop runs on the main thread.
The FastAPI sidecar runs in a background thread.
AetherQ communication uses asyncio within the sidecar's event loop.
"""

from __future__ import annotations

import sys
import threading
from pathlib import Path
from typing import Optional

from loguru import logger


_MAIN_WINDOW = None


def _find_config_file() -> Optional[Path]:
    """Search for configuration file in standard locations."""
    candidates = [
        Path("qeda.yaml"),
        Path("config/qeda.yaml"),
        Path.home() / ".qeda" / "config.yaml",
    ]
    for p in candidates:
        if p.exists():
            return p
    return None


def _init_config() -> None:
    """Load configuration from file and environment."""
    from qeda.config import ConfigManager

    config_path = _find_config_file()
    if config_path:
        logger.info("Loading config from {}", config_path)
        ConfigManager().load_from_file(config_path)
    else:
        logger.info("No config file found, using defaults")


def _init_logging() -> None:
    """Initialize the logging subsystem."""
    from qeda.utils.logging import setup_logging
    setup_logging()


def _start_sidecar_thread() -> threading.Thread:
    """Start the FastAPI sidecar in a daemon thread."""
    import uvicorn
    from qeda.application.sidecar import create_sidecar_app
    from qeda.config import get_config

    cfg = get_config().sidecar
    app = create_sidecar_app()

    def run_server() -> None:
        uvicorn.run(
            app,
            host=cfg.host,
            port=cfg.port,
            log_level="warning",
        )

    thread = threading.Thread(target=run_server, name="qeda-sidecar", daemon=True)
    thread.start()
    logger.info("Sidecar starting on {}:{}...", cfg.host, cfg.port)
    return thread


def _wait_for_sidecar(max_attempts: int = 30, interval: float = 0.5) -> bool:
    """轮询 Sidecar health 端点，确保就绪后再启动 UI。"""
    import httpx
    from qeda.config import get_config

    cfg = get_config().sidecar
    url = f"http://{cfg.host}:{cfg.port}/api/v1/health"

    for attempt in range(max_attempts):
        try:
            with httpx.Client(timeout=2.0) as client:
                resp = client.get(url)
                if resp.status_code == 200:
                    logger.info("Sidecar ready (attempt {})", attempt + 1)
                    return True
        except Exception:
            pass
        import time
        time.sleep(interval)

    logger.warning("Sidecar not ready after {} attempts, UI may fail to connect", max_attempts)
    return False


def _launch_ui() -> int:
    """Create and run the PySide6 application and main window."""
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import Qt, QTimer

    from qeda.ui.main_window import QEDAMainWindow
    from qeda.version import APP_DISPLAY_NAME, __version__
    global _MAIN_WINDOW

    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)

    app.setApplicationName(APP_DISPLAY_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName("QuantumPlatform")
    app.setQuitOnLastWindowClosed(True)

    try:
        _MAIN_WINDOW = QEDAMainWindow()
        app._main_window = _MAIN_WINDOW
        _MAIN_WINDOW.show()
        if _MAIN_WINDOW.isMinimized():
            _MAIN_WINDOW.showNormal()

        def _bring_to_front() -> None:
            if _MAIN_WINDOW:
                _MAIN_WINDOW.show()
                _MAIN_WINDOW.raise_()
                _MAIN_WINDOW.activateWindow()

        _bring_to_front()
        QTimer.singleShot(300, _bring_to_front)
        logger.info("Main window launched")
        _MAIN_WINDOW.log("Q-EDA v7.0 框架已启动")
        _MAIN_WINDOW.log(f"Sidecar API: http://127.0.0.1:{get_config().sidecar.port}/docs")
    except Exception as e:
        logger.exception("Failed to launch UI: {}", e)
        raise

    return app.exec()


def get_config():
    """Convenience import to avoid circular dependency."""
    from qeda.config import get_config as _get_config
    return _get_config()


def main() -> None:
    """
    Main entry point for Q-EDA.

    Boot sequence:
      1. Configuration
      2. Logging
      3. Core Engine
      4. Sidecar (background)
      5. AetherQ (background)
      6. UI (main thread, blocking)
    """
    print(f"\n  Q-EDA 量子芯片设计软件 v7.0\n  Quantum Chip EDA Platform\n")

    _init_config()
    _init_logging()

    logger.info("=" * 60)
    logger.info("Q-EDA v7.0 starting...")
    logger.info("=" * 60)

    _start_sidecar_thread()
    _wait_for_sidecar()
    # AetherQ 由 Sidecar 在 startup 时统一连接，不再在此处重复连接

    exit_code = _launch_ui()

    logger.info("Q-EDA shutting down (exit_code={})", exit_code)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
