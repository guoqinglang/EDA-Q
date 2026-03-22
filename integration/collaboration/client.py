# -*- coding: utf-8 -*-
"""
Collaboration WebSocket Client
================================
Connects to a collaboration server, sends design updates, and
receives remote changes.  The server is expected to relay
CollabMessages in JSON format.

This is a *client stub* — it provides the full API but falls back
to a no-op when no server is available, so the rest of the
application can be developed and tested without a running server.
"""

import json
import logging
import threading
import uuid
from typing import Callable, Dict, List, Optional

from PyQt5.QtCore import QObject, pyqtSignal

from integration.collaboration.protocol import (
    CollabMessage, CollabAction, ComponentLock,
)

logger = logging.getLogger(__name__)


class CollaborationClient(QObject):
    """
    WebSocket client for real-time collaborative editing.

    Signals:
        connected: emitted when connection is established
        disconnected: emitted on disconnection
        remote_update(CollabMessage): design change from another user
        lock_status_changed(str, str): (component_name, holder_user_name)
        user_list_changed(list): updated list of online user names
        error(str): error message
    """
    connected = pyqtSignal()
    disconnected = pyqtSignal()
    remote_update = pyqtSignal(object)        # CollabMessage
    lock_status_changed = pyqtSignal(str, str)
    user_list_changed = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._user_id: str = uuid.uuid4().hex[:8]
        self._user_name: str = ""
        self._project_id: str = ""
        self._server_url: str = ""
        self._ws = None
        self._connected = False
        self._locks: Dict[str, ComponentLock] = {}
        self._users: List[str] = []
        self._recv_thread: Optional[threading.Thread] = None

    # ── public API ───────────────────────────────────────────

    @property
    def is_connected(self) -> bool:
        return self._connected

    def connect(self, server_url: str, project_id: str,
                user_name: str = "User") -> bool:
        """
        Connect to the collaboration server.
        Returns True on success.
        """
        self._server_url = server_url
        self._project_id = project_id
        self._user_name = user_name

        try:
            import websocket
            self._ws = websocket.WebSocketApp(
                server_url,
                on_open=self._on_open,
                on_message=self._on_message,
                on_error=self._on_error,
                on_close=self._on_close,
            )
            self._recv_thread = threading.Thread(
                target=self._ws.run_forever,
                daemon=True,
            )
            self._recv_thread.start()
            return True
        except ImportError:
            logger.warning("websocket-client not installed — collab in stub mode")
            self._connected = False
            self.error.emit("websocket-client not installed (pip install websocket-client)")
            return False
        except Exception as exc:
            logger.error("Collab connect failed: %s", exc)
            self.error.emit(str(exc))
            return False

    def disconnect(self):
        if self._ws:
            try:
                self._send(CollabAction.LEAVE)
                self._ws.close()
            except Exception:
                pass
        self._connected = False
        self.disconnected.emit()

    def send_update(self, action: CollabAction, payload: Dict) -> bool:
        """Send a design update to the server."""
        return self._send(action, payload)

    def request_lock(self, component_name: str) -> bool:
        """Request a lock on a component."""
        return self._send(CollabAction.LOCK_REQUEST, {"component": component_name})

    def release_lock(self, component_name: str) -> bool:
        """Release a held lock."""
        return self._send(CollabAction.LOCK_RELEASE, {"component": component_name})

    def is_locked_by_other(self, component_name: str) -> bool:
        lock = self._locks.get(component_name)
        if lock is None or lock.is_expired:
            return False
        return lock.holder_user_id != self._user_id

    def get_lock_holder(self, component_name: str) -> str:
        lock = self._locks.get(component_name)
        if lock and not lock.is_expired:
            return lock.holder_user_name
        return ""

    # ── WebSocket callbacks ──────────────────────────────────

    def _on_open(self, ws):
        self._connected = True
        self.connected.emit()
        self._send(CollabAction.JOIN)
        logger.info("Collab connected to %s", self._server_url)

    def _on_message(self, ws, raw: str):
        try:
            data = json.loads(raw)
            msg = CollabMessage.from_dict(data)
        except Exception as exc:
            logger.warning("Bad collab message: %s", exc)
            return

        # Skip own echoes
        if msg.user_id == self._user_id:
            return

        self._handle_message(msg)

    def _on_error(self, ws, err):
        logger.error("Collab WS error: %s", err)
        self.error.emit(str(err))

    def _on_close(self, ws, code, reason):
        self._connected = False
        self.disconnected.emit()
        logger.info("Collab disconnected: %s %s", code, reason)

    # ── internal ─────────────────────────────────────────────

    def _send(self, action: CollabAction, payload: Optional[Dict] = None) -> bool:
        if not self._connected or self._ws is None:
            return False
        msg = CollabMessage(
            user_id=self._user_id,
            user_name=self._user_name,
            project_id=self._project_id,
            action=action,
            payload=payload or {},
        )
        try:
            self._ws.send(json.dumps(msg.to_dict()))
            return True
        except Exception as exc:
            logger.error("Collab send failed: %s", exc)
            return False

    def _handle_message(self, msg: CollabMessage):
        if msg.action in (CollabAction.COMPONENT_ADD,
                          CollabAction.COMPONENT_MOVE,
                          CollabAction.COMPONENT_UPDATE,
                          CollabAction.COMPONENT_DELETE,
                          CollabAction.ROUTE_ADD,
                          CollabAction.ROUTE_DELETE):
            self.remote_update.emit(msg)

        elif msg.action == CollabAction.LOCK_GRANT:
            comp = msg.payload.get("component", "")
            lock = ComponentLock(
                component_name=comp,
                holder_user_id=msg.user_id,
                holder_user_name=msg.user_name,
            )
            self._locks[comp] = lock
            self.lock_status_changed.emit(comp, msg.user_name)

        elif msg.action == CollabAction.LOCK_RELEASE:
            comp = msg.payload.get("component", "")
            self._locks.pop(comp, None)
            self.lock_status_changed.emit(comp, "")

        elif msg.action == CollabAction.JOIN:
            if msg.user_name not in self._users:
                self._users.append(msg.user_name)
                self.user_list_changed.emit(list(self._users))

        elif msg.action == CollabAction.LEAVE:
            if msg.user_name in self._users:
                self._users.remove(msg.user_name)
                self.user_list_changed.emit(list(self._users))
