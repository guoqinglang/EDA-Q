"""
Structured logging setup for Q-EDA using Loguru.

Provides file rotation, structured JSON output, and per-module filtering.
"""

from __future__ import annotations

import sys
from pathlib import Path

from loguru import logger

from qeda.config import get_config

_initialized = False


def setup_logging() -> None:
    """
    Initialize the Q-EDA logging system.

    Call once at application startup. Idempotent - subsequent calls are no-ops.
    """
    global _initialized
    if _initialized:
        return
    _initialized = True

    cfg = get_config().logging
    log_dir = Path(cfg.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    logger.remove()

    logger.add(
        sys.stderr,
        level=cfg.level,
        format=cfg.format,
        colorize=True,
        backtrace=True,
        diagnose=True,
    )

    logger.add(
        log_dir / "qeda_{time:YYYY-MM-DD}.log",
        level=cfg.level,
        format=cfg.format,
        rotation=cfg.rotation,
        retention=cfg.retention,
        compression="gz",
        encoding="utf-8",
        backtrace=True,
        diagnose=True,
    )

    logger.add(
        log_dir / "qeda_error_{time:YYYY-MM-DD}.log",
        level="ERROR",
        format=cfg.format,
        rotation=cfg.rotation,
        retention=cfg.retention,
        compression="gz",
        encoding="utf-8",
        backtrace=True,
        diagnose=True,
    )

    logger.info("Q-EDA logging initialized (level={})", cfg.level)


def get_logger(name: str) -> logger.__class__:
    """Get a contextualized logger for a module."""
    return logger.bind(module=name)
