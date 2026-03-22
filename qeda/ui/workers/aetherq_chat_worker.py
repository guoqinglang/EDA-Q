"""AetherQ 聊天请求工作线程"""

from __future__ import annotations

import threading
from typing import Callable

from PySide6.QtCore import QObject, Signal, QTimer


class AetherQChatWorker(QObject):
    """在后台线程发起 AetherQ 聊天请求，通过 Signal 回传结果。"""

    finished = Signal(str, bool)  # response, success

    def __init__(self, message: str, sidecar_url: str = "http://127.0.0.1:18800") -> None:
        super().__init__()
        self._message = message
        self._url = f"{sidecar_url}/api/v1/aetherq/chat"

    def run(self) -> None:
        try:
            import httpx
            with httpx.Client(timeout=120.0) as client:
                resp = client.post(
                    self._url,
                    json={"message": self._message, "stream": False},
                )
                resp.raise_for_status()
                data = resp.json()
                response = data.get("response", "")
                self.finished.emit(response, True)
        except Exception as e:
            self.finished.emit(f"请求失败: {e}", False)


def send_chat_async(
    message: str,
    on_done: Callable[[str, bool], None],
    sidecar_url: str = "http://127.0.0.1:18800",
) -> None:
    """异步发送聊天消息，完成后在主线程调用 on_done(response, success)。"""
    worker = AetherQChatWorker(message, sidecar_url)
    worker.finished.connect(on_done)

    def _run() -> None:
        worker.run()

    threading.Thread(target=_run, daemon=True).start()
