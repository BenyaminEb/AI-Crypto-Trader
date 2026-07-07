"""Kill switch — emergency system stop.

When activated, all trading operations should halt immediately.
"""
from __future__ import annotations


class KillSwitch:
    """Emergency stop switch for the trading system.

    Once activated, all trading operations should refuse to proceed.
    Manual deactivation required after the issue is resolved.
    """

    def __init__(self) -> None:
        self._activated: bool = False
        self._reason: str | None = None

    def activate(self, reason: str) -> None:
        """Activate the kill switch with an explanation."""
        self._activated = True
        self._reason = reason

    def deactivate(self) -> None:
        """Deactivate the kill switch."""
        self._activated = False
        self._reason = None

    def is_activated(self) -> bool:
        """Check if the kill switch is active."""
        return self._activated

    @property
    def reason(self) -> str | None:
        """Reason the kill switch was activated."""
        return self._reason

    def __repr__(self) -> str:
        status = "ACTIVATED" if self._activated else "DISARMED"
        return f"KillSwitch({status})"
