# -*- coding: utf-8 -*-
"""
Collaborative Design Protocol
================================
Defines the message types exchanged between collaborating clients.
"""

import uuid
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Optional


class CollabAction(Enum):
    """Action types for collaboration messages."""
    JOIN = "join"
    LEAVE = "leave"
    HEARTBEAT = "heartbeat"

    # Design mutations
    COMPONENT_ADD = "component_add"
    COMPONENT_MOVE = "component_move"
    COMPONENT_UPDATE = "component_update"
    COMPONENT_DELETE = "component_delete"

    ROUTE_ADD = "route_add"
    ROUTE_DELETE = "route_delete"

    # Locking
    LOCK_REQUEST = "lock_request"
    LOCK_GRANT = "lock_grant"
    LOCK_RELEASE = "lock_release"
    LOCK_DENY = "lock_deny"

    # Full sync
    FULL_SYNC_REQUEST = "full_sync_request"
    FULL_SYNC_RESPONSE = "full_sync_response"

    # Chat
    CHAT_MESSAGE = "chat_message"

    # Cursor / selection awareness
    CURSOR_MOVE = "cursor_move"
    SELECTION_CHANGE = "selection_change"


@dataclass
class CollabMessage:
    """
    A single message in the collaboration protocol.

    Serialised to JSON for WebSocket transport.
    """
    message_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    timestamp: float = field(default_factory=time.time)
    user_id: str = ""
    user_name: str = ""
    project_id: str = ""
    action: CollabAction = CollabAction.HEARTBEAT
    payload: Dict[str, Any] = field(default_factory=dict)

    # ── serialisation ────────────────────────────────────────

    def to_dict(self) -> Dict[str, Any]:
        return {
            "message_id": self.message_id,
            "timestamp": self.timestamp,
            "user_id": self.user_id,
            "user_name": self.user_name,
            "project_id": self.project_id,
            "action": self.action.value,
            "payload": self.payload,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CollabMessage":
        return cls(
            message_id=data.get("message_id", ""),
            timestamp=data.get("timestamp", 0.0),
            user_id=data.get("user_id", ""),
            user_name=data.get("user_name", ""),
            project_id=data.get("project_id", ""),
            action=CollabAction(data.get("action", "heartbeat")),
            payload=data.get("payload", {}),
        )


@dataclass
class ComponentLock:
    """Represents a lock on a single component."""
    component_name: str
    holder_user_id: str
    holder_user_name: str = ""
    acquired_at: float = field(default_factory=time.time)
    expires_at: float = 0.0  # 0 = no expiry

    @property
    def is_expired(self) -> bool:
        if self.expires_at <= 0:
            return False
        return time.time() > self.expires_at
