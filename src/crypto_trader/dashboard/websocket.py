"""WebSocket manager — broadcasts real-time dashboard updates.

Single endpoint: /ws/dashboard
Broadcasts: health, portfolio, metrics, signals, orders, positions, logs
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger("crypto_trader.dashboard.ws")


class WebSocketManager:
    """Manages connected websocket clients and broadcasts."""

    def __init__(self) -> None:
        self._connections: list[WebSocket] = []
        self._broadcast_task: asyncio.Task[None] | None = None

    @property
    def client_count(self) -> int:
        return len(self._connections)

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.append(ws)
        logger.info("WS client connected (%d total)", len(self._connections))

    async def disconnect(self, ws: WebSocket) -> None:
        self._connections.remove(ws)
        logger.info("WS client disconnected (%d remaining)", len(self._connections))

    async def broadcast(self, event: str, data: dict[str, Any]) -> None:
        """Send an event to all connected clients."""
        payload = json.dumps({"event": event, "data": data}, default=str)
        dead: list[WebSocket] = []
        for ws in self._connections:
            try:
                await ws.send_text(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            try:
                self._connections.remove(ws)
            except ValueError:
                pass

    def start_background_broadcast(
        self, get_data_fn: Any, interval_seconds: float = 1.0
    ) -> None:
        """Start background task that periodically broadcasts data."""
        if self._broadcast_task and not self._broadcast_task.done():
            return

        async def _loop() -> None:
            while True:
                try:
                    data = get_data_fn()
                    if data:
                        await self.broadcast("dashboard", data)
                    await asyncio.sleep(interval_seconds)
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    logger.warning("Broadcast error: %s", e)
                    await asyncio.sleep(interval_seconds)

        self._broadcast_task = asyncio.create_task(_loop())

    async def stop_broadcast(self) -> None:
        if self._broadcast_task:
            self._broadcast_task.cancel()
            try:
                await self._broadcast_task
            except asyncio.CancelledError:
                pass
            self._broadcast_task = None
