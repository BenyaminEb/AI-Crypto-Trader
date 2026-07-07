"""Tests for ReconnectManager."""
from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
import pytest_asyncio

from crypto_trader.application.operations.reconnect_manager import (
    ReconnectManager,
)


class TestReconnectManager:
    @pytest.mark.asyncio
    async def test_execute_wraps_call_with_retry(self) -> None:
        rm = ReconnectManager(max_retries=2, base_delay=0.01)
        fn = AsyncMock(return_value="success")
        result = await rm.execute(fn)
        assert result == "success"
        assert fn.call_count == 1

    @pytest.mark.asyncio
    async def test_max_retries_exhausted_raises(self) -> None:
        rm = ReconnectManager(max_retries=2, base_delay=0.01)
        fn = AsyncMock(side_effect=ConnectionError("fail"))
        with pytest.raises(ConnectionError):
            await rm.execute(fn)
        assert fn.call_count == 3  # 1 initial + 2 retries

    @pytest.mark.asyncio
    async def test_reset_clears_retry_count(self) -> None:
        rm = ReconnectManager(max_retries=2, base_delay=0.01)
        fn = AsyncMock(side_effect=ConnectionError("fail"))
        with pytest.raises(ConnectionError):
            await rm.execute(fn)
        assert rm.retry_count == 2
        rm.reset()
        assert rm.retry_count == 0

    @pytest.mark.asyncio
    async def test_successful_call_on_retry(self) -> None:
        rm = ReconnectManager(max_retries=3, base_delay=0.01)
        fn = AsyncMock()
        fn.side_effect = [ConnectionError("fail"), ConnectionError("fail"), "success"]
        result = await rm.execute(fn)
        assert result == "success"
        assert fn.call_count == 3
