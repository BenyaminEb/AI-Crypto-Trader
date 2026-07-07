"""Tests for RetryManager."""
from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
import pytest_asyncio

from crypto_trader.application.operations.retry_manager import RetryManager


class TestRetryManager:
    @pytest.mark.asyncio
    async def test_execute_with_immediate_success(self) -> None:
        rm = RetryManager(max_retries=3, base_delay=0.01)
        fn = AsyncMock(return_value="ok")
        result = await rm.execute(fn)
        assert result == "ok"
        assert fn.call_count == 1

    @pytest.mark.asyncio
    async def test_retry_on_failure(self) -> None:
        rm = RetryManager(max_retries=2, base_delay=0.01)
        fn = AsyncMock()
        fn.side_effect = [ValueError("fail"), "success"]
        result = await rm.execute(fn)
        assert result == "success"
        assert fn.call_count == 2

    @pytest.mark.asyncio
    async def test_all_retries_exhausted_raises(self) -> None:
        rm = RetryManager(max_retries=2, base_delay=0.01)
        fn = AsyncMock(side_effect=ValueError("always fail"))
        with pytest.raises(ValueError):
            await rm.execute(fn)
        assert fn.call_count == 3  # 1 initial + 2 retries
