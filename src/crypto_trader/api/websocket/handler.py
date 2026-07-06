"""WebSocket connection handler.

Manages client connections, subscription management,
and real-time data streaming via Redis pub/sub.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

from crypto_trader.config.settings import get_settings

logger = logging.getLogger("crypto_trader.ws")


class ConnectionManager:
    """Manages WebSocket connections and subscriptions.

    Supports per-client subscriptions to market data
    channels with automatic cleanup on disconnect.
    """

    def __init__(self) -> None:
        self._connections: dict[str, WebSocket] = {}
        self._subscriptions: dict[str, set[str]] = {}  # client_id -> set of channels
        self._channel_clients: dict[str, set[str]] = {}  # channel -> set of client_ids

    async def connect(self, client_id: str, websocket: WebSocket) -> None:
        """Accept a new WebSocket connection."""
        await websocket.accept()
        self._connections[client_id] = websocket
        self._subscriptions[client_id] = set()
        logger.info("WebSocket client connected: %s", client_id)

    async def disconnect(self, client_id: str) -> None:
        """Remove a client and clean up subscriptions."""
        ws = self._connections.pop(client_id, None)
        if ws is not None:
            try:
                await ws.close()
            except Exception:
                pass

        # Remove from channel subscriptions
        channels = self._subscriptions.pop(client_id, set())
        for channel in channels:
            if channel in self._channel_clients:
                self._channel_clients[channel].discard(client_id)
                if not self._channel_clients[channel]:
                    del self._channel_clients[channel]

        logger.info("WebSocket client disconnected: %s", client_id)

    async def subscribe(self, client_id: str, channel: str) -> None:
        """Subscribe a client to a channel."""
        if client_id not in self._subscriptions:
            return
        self._subscriptions[client_id].add(channel)
        self._channel_clients.setdefault(channel, set()).add(client_id)
        logger.debug("Client %s subscribed to %s", client_id, channel)

    async def unsubscribe(self, client_id: str, channel: str) -> None:
        """Unsubscribe a client from a channel."""
        if client_id in self._subscriptions:
            self._subscriptions[client_id].discard(channel)
        if channel in self._channel_clients:
            self._channel_clients[channel].discard(client_id)

    async def broadcast(self, channel: str, message: dict[str, Any]) -> None:
        """Send a message to all subscribers of a channel."""
        clients = self._channel_clients.get(channel, set())
        if not clients:
            return

        payload = json.dumps(message, default=str)
        disconnected: list[str] = []
        for client_id in clients:
            ws = self._connections.get(client_id)
            if ws is not None:
                try:
                    await ws.send_text(payload)
                except Exception:
                    disconnected.append(client_id)

        for client_id in disconnected:
            await self.disconnect(client_id)

    async def send_personal(
        self,
        client_id: str,
        message: dict[str, Any],
    ) -> None:
        """Send a message to a specific client."""
        ws = self._connections.get(client_id)
        if ws is not None:
            try:
                payload = json.dumps(message, default=str)
                await ws.send_text(payload)
            except Exception:
                await self.disconnect(client_id)

    @property
    def active_connections(self) -> int:
        return len(self._connections)

    @property
    def active_channels(self) -> int:
        return len(self._channel_clients)


# Global connection manager
manager = ConnectionManager()


async def handle_websocket(websocket: WebSocket) -> None:
    """Handle a WebSocket connection lifecycle.

    Accepts connections, processes subscription messages,
    and streams heartbeats.
    """
    settings = get_settings()
    client_id = f"client_{id(websocket)}"

    await manager.connect(client_id, websocket)

    # Start heartbeat task
    heartbeat_task = asyncio.create_task(
        _send_heartbeat(client_id, settings.WS_HEARTBEAT_INTERVAL)
    )

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
                await _process_message(client_id, data)
            except json.JSONDecodeError:
                await manager.send_personal(
                    client_id,
                    {"type": "error", "message": "Invalid JSON"},
                )
    except WebSocketDisconnect:
        logger.info("Client %s disconnected", client_id)
    except Exception:
        logger.exception("WebSocket error for client %s", client_id)
    finally:
        heartbeat_task.cancel()
        await manager.disconnect(client_id)


async def _process_message(client_id: str, data: dict[str, Any]) -> None:
    """Process an incoming WebSocket message."""
    msg_type = data.get("type", "")

    if msg_type == "subscribe":
        channel = data.get("channel", "")
        if channel:
            await manager.subscribe(client_id, channel)
            await manager.send_personal(
                client_id,
                {"type": "subscribed", "channel": channel},
            )

    elif msg_type == "unsubscribe":
        channel = data.get("channel", "")
        if channel:
            await manager.unsubscribe(client_id, channel)
            await manager.send_personal(
                client_id,
                {"type": "unsubscribed", "channel": channel},
            )

    elif msg_type == "ping":
        await manager.send_personal(
            client_id,
            {"type": "pong"},
        )

    else:
        await manager.send_personal(
            client_id,
            {"type": "error", "message": f"Unknown message type: {msg_type}"},
        )


async def _send_heartbeat(client_id: str, interval: int) -> None:
    """Periodically send heartbeat to a client."""
    try:
        while True:
            await asyncio.sleep(interval)
            await manager.send_personal(
                client_id,
                {"type": "heartbeat"},
            )
    except asyncio.CancelledError:
        pass
