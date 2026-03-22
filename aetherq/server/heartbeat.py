# QuantumHeartbeat — 自主科研心跳（Phase 1：定时检查任务）

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional

from aetherq import config


HEARTBEAT_FILE = config.DEFAULT_ROOT / "HEARTBEAT.md"


def read_heartbeat_tasks() -> str:
    config.ensure_dirs()
    if not HEARTBEAT_FILE.exists():
        return ""
    return HEARTBEAT_FILE.read_text(encoding="utf-8")


def write_heartbeat_result(message: str) -> None:
    config.ensure_dirs()
    ts = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    HEARTBEAT_FILE.write_text(
        f"# AetherQ Heartbeat\n\nLast run: {ts}\n\n{message}\n",
        encoding="utf-8",
    )


async def run_heartbeat_once() -> str:
    """执行一次心跳：检查 HEARTBEAT.md 中的任务（Phase 1 仅记录）"""
    tasks = read_heartbeat_tasks()
    if not tasks or "HEARTBEAT_OK" in tasks:
        return "HEARTBEAT_OK"
    # 后续可在此调度：文献扫描、实验设计、假设验证等
    write_heartbeat_result("HEARTBEAT_OK\nNo pending tasks.")
    return "HEARTBEAT_OK"


async def heartbeat_loop(interval_minutes: Optional[int] = None) -> None:
    interval = interval_minutes or config.HEARTBEAT_INTERVAL_MINUTES
    while True:
        await run_heartbeat_once()
        await asyncio.sleep(interval * 60)
