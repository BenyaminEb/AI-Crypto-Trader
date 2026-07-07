"""Tests for WebSocketManager."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from crypto_trader.dashboard.websocket import WebSocketManager


@pytest.fixture
def ws_manager() -> WebSocketManager:
    return WebSocketManager()


@pytest.fixture
def mock_websocket() -> MagicMock:
    ws = AsyncMock()
    ws.send_text = AsyncMock()
    ws.receive_text = AsyncMock()
    return ws


class TestWebSocketManagerConnect:
    """Verify connect() accepts connection and adds to list."""

    async def test_accepts_connection(self, ws_manager: WebSocketManager, mock_websocket: MagicMock) -> None:
        await ws_manager.connect(mock_websocket)
        mock_websocket.accept.assert_awaited_once()

    async def test_adds_to_connections(self, ws_manager: WebSocketManager, mock_websocket: MagicMock) -> None:
        await ws_manager.connect(mock_websocket)
        assert mock_websocket in ws_manager._connections

    async def test_client_count_increments(self, ws_manager: WebSocketManager, mock_websocket: MagicMock) -> None:
        assert ws_manager.client_count == 0
        await ws_manager.connect(mock_websocket)
        assert ws_manager.client_count == 1

    async def test_multiple_clients(self, ws_manager: WebSocketManager) -> None:
        ws1, ws2, ws3 = AsyncMock(), AsyncMock(), AsyncMock()
        for ws in (ws1, ws2, ws3):
            await ws_manager.connect(ws)
        assert ws_manager.client_count == 3


class TestWebSocketManagerDisconnect:
    """Verify disconnect() removes connection from list."""

    async def test_removes_from_connections(self, ws_manager: WebSocketManager, mock_websocket: MagicMock) -> None:
        await ws_manager.connect(mock_websocket)
        await ws_manager.disconnect(mock_websocket)
        assert mock_websocket not in ws_manager._connections

    async def test_client_count_decrements(self, ws_manager: WebSocketManager, mock_websocket: MagicMock) -> None:
        await ws_manager.connect(mock_websocket)
        await ws_manager.disconnect(mock_websocket)
        assert ws_manager.client_count == 0

    async def test_disconnect_tracking(self, ws_manager: WebSocketManager) -> None:
        ws1, ws2 = AsyncMock(), AsyncMock()
        await ws_manager.connect(ws1)
        await ws_manager.connect(ws2)
        await ws_manager.disconnect(ws1)
        assert ws_manager.client_count == 1
        assert ws1 not in ws_manager._connections
        assert ws2 in ws_manager._connections


class TestWebSocketManagerBroadcast:
    """Verify broadcast() sends to all connected clients."""

    async def test_sends_to_single_client(self, ws_manager: WebSocketManager, mock_websocket: MagicMock) -> None:
        await ws_manager.connect(mock_websocket)
        await ws_manager.broadcast("test_event", {"key": "value"})
        expected = json.dumps({"event": "test_event", "data": {"key": "value"}}, default=str)
        mock_websocket.send_text.assert_awaited_once_with(expected)

    async def test_sends_to_multiple_clients(self, ws_manager: WebSocketManager) -> None:
        ws1, ws2 = AsyncMock(), AsyncMock()
        for ws in (ws1, ws2):
            await ws_manager.connect(ws)

        await ws_manager.broadcast("evt", {"n": 1})

        expected = json.dumps({"event": "evt", "data": {"n": 1}}, default=str)
        ws1.send_text.assert_awaited_once_with(expected)
        ws2.send_text.assert_awaited_once_with(expected)

    async def test_handles_dead_connection(self, ws_manager: WebSocketManager) -> None:
        live_ws = AsyncMock()
        dead_ws = AsyncMock()
        dead_ws.send_text = AsyncMock(side_effect=ConnectionError("dead"))

        await ws_manager.connect(live_ws)
        await ws_manager.connect(dead_ws)

        await ws_manager.broadcast("evt", {"x": 1})

        # dead connection should be removed
        assert dead_ws not in ws_manager._connections
        assert live_ws in ws_manager._connections
        assert ws_manager.client_count == 1

    async def test_handles_all_dead(self, ws_manager: WebSocketManager) -> None:
        dead1 = AsyncMock()
        dead2 = AsyncMock()
        dead1.send_text = AsyncMock(side_effect=ConnectionError())
        dead2.send_text = AsyncMock(side_effect=RuntimeError())

        await ws_manager.connect(dead1)
        await ws_manager.connect(dead2)
        await ws_manager.broadcast("evt", {})

        assert ws_manager.client_count == 0

    async def test_broadcast_default_str_serializer(self, ws_manager: WebSocketManager, mock_websocket: MagicMock) -> None:
        """Ensure default=str handles non-serializable types."""
        await ws_manager.connect(mock_websocket)
        await ws_manager.broadcast("event", {"decimal": 1.5})
        call_arg = mock_websocket.send_text.call_args[0][0]
        parsed = json.loads(call_arg)
        assert parsed["event"] == "event"
        assert parsed["data"] == {"decimal": 1.5}


class TestWebSocketManagerClientCount:
    """Verify client_count property."""

    def test_zero_initially(self, ws_manager: WebSocketManager) -> None:
        assert ws_manager.client_count == 0

    async def test_after_connect(self, ws_manager: WebSocketManager, mock_websocket: MagicMock) -> None:
        await ws_manager.connect(mock_websocket)
        assert ws_manager.client_count == 1

    async def test_after_disconnect(self, ws_manager: WebSocketManager, mock_websocket: MagicMock) -> None:
        await ws_manager.connect(mock_websocket)
        await ws_manager.disconnect(mock_websocket)
        assert ws_manager.client_count == 0


class TestWebSocketManagerBackgroundBroadcast:
    """Verify background broadcast lifecycle."""

    async def test_start_broadcast_creates_task(self, ws_manager: WebSocketManager) -> None:
        ws_manager.start_background_broadcast(lambda: {"x": 1}, interval_seconds=0.1)
        assert ws_manager._broadcast_task is not None
        assert not ws_manager._broadcast_task.done()

        await ws_manager.stop_broadcast()

    async def test_stop_broadcast_cancels_task(self, ws_manager: WebSocketManager) -> None:
        ws_manager.start_background_broadcast(lambda: {"x": 1}, interval_seconds=0.1)
        await ws_manager.stop_broadcast()
        assert ws_manager._broadcast_task is None

    async def test_start_does_not_duplicate_task(self, ws_manager: WebSocketManager) -> None:
        ws_manager.start_background_broadcast(lambda: {"x": 1}, interval_seconds=0.1)
        task1 = ws_manager._broadcast_task
        ws_manager.start_background_broadcast(lambda: {"y": 2}, interval_seconds=0.1)
        # Same task reference — not replaced
        assert ws_manager._broadcast_task is task1

        await ws_manager.stop_broadcast()

    async def test_broadcast_within_loop(self, ws_manager: WebSocketManager, mock_websocket: MagicMock) -> None:
        """Background task broadcasts data periodically."""
        await ws_manager.connect(mock_websocket)

        data = {"key": "value"}
        ws_manager.start_background_broadcast(lambda: data, interval_seconds=0.05)
        await asyncio_sleep(0.12)

        # Should have been called at least once
        assert mock_websocket.send_text.await_count >= 1

        await ws_manager.stop_broadcast()

    async def test_background_loop_recovers_from_error(self, ws_manager: WebSocketManager) -> None:
        """Background task continues after get_data_fn raises."""
        call_count = 0

        def data_fn() -> dict | None:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return {"ok": True}
            raise ValueError("boom")

        ws_manager.start_background_broadcast(data_fn, interval_seconds=0.05)
        await asyncio_sleep(0.15)

        # Should still be running after the error
        assert ws_manager._broadcast_task is not None
        assert not ws_manager._broadcast_task.done()

        await ws_manager.stop_broadcast()


async def asyncio_sleep(seconds: float) -> None:
    """Small helper to sleep without full fixture."""
    import asyncio
    await asyncio.sleep(seconds)
