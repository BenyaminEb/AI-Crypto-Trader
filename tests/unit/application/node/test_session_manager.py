"""Tests for SessionManager."""
from __future__ import annotations

import pytest
import pytest_asyncio

from crypto_trader.application.node.base import EnvironmentMode
from crypto_trader.application.node.session_manager import SessionManager


class TestSessionManager:
    @pytest_asyncio.fixture
    async def manager(self) -> SessionManager:
        return SessionManager()

    @pytest.mark.asyncio
    async def test_create_session_returns_new_id(
        self, manager: SessionManager
    ) -> None:
        session_id = await manager.create_session("binance", EnvironmentMode.PAPER)
        assert session_id is not None
        assert isinstance(session_id, str)
        assert len(session_id) > 0

    @pytest.mark.asyncio
    async def test_count_tracks_sessions(self, manager: SessionManager) -> None:
        assert manager.count() == 0
        await manager.create_session("binance", EnvironmentMode.PAPER)
        assert manager.count() == 1
        await manager.create_session("kraken", EnvironmentMode.SANDBOX)
        assert manager.count() == 2

    @pytest.mark.asyncio
    async def test_get_session_returns_session(
        self, manager: SessionManager
    ) -> None:
        sid = await manager.create_session("binance", EnvironmentMode.PAPER)
        session = manager.get_session(sid)
        assert session is not None
        assert session.session_id == sid

    @pytest.mark.asyncio
    async def test_get_session_unknown_returns_none(
        self, manager: SessionManager
    ) -> None:
        assert manager.get_session("nonexistent") is None

    @pytest.mark.asyncio
    async def test_start_session(self, manager: SessionManager) -> None:
        sid = await manager.create_session("binance", EnvironmentMode.PAPER)
        await manager.start_session(sid)
        session = manager.get_session(sid)
        assert session is not None
        assert session.is_running

    @pytest.mark.asyncio
    async def test_start_session_unknown_raises(
        self, manager: SessionManager
    ) -> None:
        with pytest.raises(ValueError, match="Session not found"):
            await manager.start_session("nonexistent")

    @pytest.mark.asyncio
    async def test_stop_session(self, manager: SessionManager) -> None:
        sid = await manager.create_session("binance", EnvironmentMode.PAPER)
        await manager.start_session(sid)
        await manager.stop_session(sid)
        session = manager.get_session(sid)
        assert session is not None
        assert not session.is_running

    @pytest.mark.asyncio
    async def test_stop_session_unknown_raises(
        self, manager: SessionManager
    ) -> None:
        with pytest.raises(ValueError, match="Session not found"):
            await manager.stop_session("nonexistent")

    @pytest.mark.asyncio
    async def test_list_sessions(self, manager: SessionManager) -> None:
        s1 = await manager.create_session("binance", EnvironmentMode.PAPER)
        s2 = await manager.create_session("kraken", EnvironmentMode.SANDBOX)
        sessions = manager.list_sessions()
        assert len(sessions) == 2
        ids = [s.session_id for s in sessions]
        assert s1 in ids
        assert s2 in ids
