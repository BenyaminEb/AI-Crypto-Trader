"""Tests for KillSwitch."""
from __future__ import annotations

from crypto_trader.application.monitoring.kill_switch import KillSwitch


class TestKillSwitch:
    def test_initial_state_disarmed(self) -> None:
        ks = KillSwitch()
        assert not ks.is_activated()
        assert ks.reason is None

    def test_activate_sets_reason(self) -> None:
        ks = KillSwitch()
        ks.activate("Max drawdown exceeded")
        assert ks.is_activated()
        assert ks.reason == "Max drawdown exceeded"

    def test_deactivate_clears_state(self) -> None:
        ks = KillSwitch()
        ks.activate("Emergency")
        ks.deactivate()
        assert not ks.is_activated()
        assert ks.reason is None

    def test_multiple_activations(self) -> None:
        ks = KillSwitch()
        ks.activate("Reason 1")
        assert ks.reason == "Reason 1"
        ks.activate("Reason 2")
        assert ks.reason == "Reason 2"
        assert ks.is_activated()

    def test_repr_activated(self) -> None:
        ks = KillSwitch()
        ks.activate("test")
        assert "ACTIVATED" in repr(ks)

    def test_repr_disarmed(self) -> None:
        ks = KillSwitch()
        assert "DISARMED" in repr(ks)
