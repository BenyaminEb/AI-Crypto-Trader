"""Recovery manager — restores order and position state after failures.

Used by the supervisor to reconcile the execution engine's in-memory
state with the exchange/paper engine backend after a crash or restart.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger("crypto_trader.node.recovery")


class RecoveryManager:
    """Handles recovery of orders, positions, and account state.

    After a failure, recovers the execution engine's view of the
    world by reconciling with backend state.
    """

    def __init__(
        self,
        engine: Any,
        position_manager: Any,
        order_manager: Any,
    ) -> None:
        self._engine = engine
        self._position_manager = position_manager
        self._order_manager = order_manager

    async def recover_orders(self) -> int:
        """Reconcile tracked orders with backend.

        Queries open orders from the backend and updates local
        tracking. Returns number of orders recovered.
        """
        count = 0
        try:
            backend = getattr(self._engine, "_router", None)
            if backend is None:
                logger.warning("No router available for order recovery")
                return 0

            open_orders = self._order_manager.get_open_orders()
            for order in open_orders:
                try:
                    exchange_id = (
                        order.exchange_order_id or order.order_id
                    )
                    updated = await self._engine.get_order_status(
                        order.order_id
                    )
                    if updated and updated.state != order.state:
                        self._order_manager.update_order(
                            order.order_id,
                            state=updated.state,
                            filled_quantity=updated.filled_quantity,
                            remaining_quantity=updated.remaining_quantity,
                        )
                        count += 1
                except NotImplementedError:
                    pass
                except Exception:
                    logger.exception(
                        "Failed to recover order %s", order.order_id,
                    )

        except Exception:
            logger.exception("Order recovery failed")

        logger.info("Recovered %d orders", count)
        return count

    async def recover_positions(self) -> int:
        """Recalculate position state from filled orders.

        Returns number of positions recovered.
        """
        count = 0
        try:
            orders = self._order_manager.get_all_orders()
            for order in orders:
                if order.state.value in ("FILLED", "PARTIALLY_FILLED"):
                    existing = self._position_manager.get_position(
                        order.symbol, order.exchange
                    )
                    if existing is None:
                        from crypto_trader.domain.trading.value_objects import (
                            PositionSide,
                        )

                        side = (
                            PositionSide.LONG
                            if order.side.value == "BUY"
                            else PositionSide.SHORT
                        )
                        self._position_manager.open_position(
                            symbol=order.symbol,
                            exchange=order.exchange,
                            side=side,
                            quantity=order.filled_quantity,
                            price=order.average_fill_price
                            or order.price
                            or 0,
                        )
                        count += 1
        except Exception:
            logger.exception("Position recovery failed")

        logger.info("Recovered %d positions", count)
        return count

    async def reconcile(self) -> dict[str, int]:
        """Full reconciliation of orders + positions.

        Returns dict with counts of recovered items.
        """
        logger.info("Starting full reconciliation")
        orders_recovered = await self.recover_orders()
        positions_recovered = await self.recover_positions()
        result = {
            "orders_recovered": orders_recovered,
            "positions_recovered": positions_recovered,
        }
        logger.info("Reconciliation complete: %s", result)
        return result
