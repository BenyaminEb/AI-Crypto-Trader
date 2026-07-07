"""Recovery supervisor — coordinates circuit breaker recovery and emergency stops.

Monitors circuit breakers, triggers recovery, and handles
kill switch activation for unrecoverable components.
"""
from __future__ import annotations

import logging
from typing import Any

from crypto_trader.application.monitoring.circuit_breaker import (
    CircuitBreaker,
    CircuitState,
)
from crypto_trader.application.monitoring.kill_switch import KillSwitch

logger = logging.getLogger("crypto_trader.monitoring.recovery")


class RecoverySupervisor:
    """Coordinates component recovery and emergency shutdown.

    Args:
        circuit_breakers: List of circuit breakers to supervise.
        kill_switch: Global kill switch for emergency stops.
    """

    def __init__(
        self,
        circuit_breakers: list[CircuitBreaker],
        kill_switch: KillSwitch,
    ) -> None:
        self._breakers = circuit_breakers
        self._kill_switch = kill_switch

    async def supervise(self) -> dict[str, Any]:
        """Check all circuit breakers and return status summary.

        Returns:
            Dict with component states, open breakers, kill switch status.
        """
        open_breakers = [
            b for b in self._breakers if b.state == CircuitState.OPEN
        ]
        return {
            "total_breakers": len(self._breakers),
            "open_breakers": len(open_breakers),
            "open_breaker_names": [b.name for b in open_breakers],
            "kill_switch_activated": self._kill_switch.is_activated(),
            "kill_switch_reason": self._kill_switch.reason,
        }

    async def recover(self, component: str) -> bool:
        """Attempt to recover a specific component.

        Resets its circuit breaker and logs recovery attempt.

        Returns:
            True if the component was found and reset.
        """
        for breaker in self._breakers:
            if breaker.name == component:
                logger.info(
                    "Attempting recovery for '%s' (state=%s)",
                    component,
                    breaker.state.value,
                )
                breaker.reset()
                logger.info("Recovery complete for '%s'", component)
                return True
        logger.warning("No circuit breaker found for component '%s'", component)
        return False

    async def emergency_stop(self, reason: str) -> None:
        """Activate the kill switch for emergency stop."""
        logger.critical("EMERGENCY STOP: %s", reason)
        self._kill_switch.activate(reason)
