# -*- coding: utf-8 -*-
"""
Collaborative Design Module
=============================
Provides the protocol, WebSocket client, and component-level locking
for real-time multi-user collaborative quantum chip design.
"""

from integration.collaboration.protocol import CollabMessage, CollabAction

__all__ = ["CollabMessage", "CollabAction"]
