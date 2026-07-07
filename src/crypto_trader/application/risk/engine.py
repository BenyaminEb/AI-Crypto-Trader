"""RiskEngine — central risk orchestration.

Validates signals, manages exposure, tracks drawdown.
Never executes orders.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Callable

from crypto_trader.application.risk.base import (
    BaseRiskModel,
    RiskDecision,
    RiskLimits,
    RiskProfile,
)
from crypto_trader.application.risk.drawdown import DrawdownMonitor
from crypto_trader.application.risk.exposure import ExposureManager
from crypto_trader.application.risk.position_sizer import PositionSizer
from crypto_trader.application.risk.registry import (
    RiskFactory,
    RiskRegistry,
    get_risk_registry,
)
from crypto_trader.application.risk.validator import RiskValidator
from crypto_trader.application.strategy.base import Signal


class RiskEngine:
    """Central risk management.

    Validates signals through configured risk models.
    Manages exposure and drawdown tracking.
    """

    def __init__(
        self,
        registry: RiskRegistry | None = None,
        factory: RiskFactory | None = None,
        validator: RiskValidator | None = None,
        exposure_manager: ExposureManager | None = None,
        drawdown_monitor: DrawdownMonitor | None = None,
        position_sizer: PositionSizer | None = None,
        limits: RiskLimits | None = None,
    ) -> None:
        self._registry = registry or get_risk_registry()
        self._factory = factory or RiskFactory(self._registry)
        self._validator = validator or RiskValidator()
        self._exposure = exposure_manager or ExposureManager()
        self._drawdown = drawdown_monitor or DrawdownMonitor()
        self._sizer = position_sizer or PositionSizer()
        self._limits = limits or RiskLimits()
        self._profile = RiskProfile()
        self._callbacks: list[Callable] = []

    @property
    def registry(self) -> RiskRegistry:
        return self._registry

    @property
    def factory(self) -> RiskFactory:
        return self._factory

    @property
    def validator(self) -> RiskValidator:
        return self._validator

    @property
    def exposure(self) -> ExposureManager:
        return self._exposure

    @property
    def drawdown(self) -> DrawdownMonitor:
        return self._drawdown

    @property
    def limits(self) -> RiskLimits:
        return self._limits

    @property
    def profile(self) -> RiskProfile:
        return self._profile

    def on_risk_decision(self, callback: Callable) -> None:
        self._callbacks.append(callback)

    def register_risk_model(self, model_cls: type[BaseRiskModel]) -> None:
        dummy = model_cls()
        self._registry.register(dummy.name, model_cls)

    def list_models(self) -> list[str]:
        return self._registry.list()

    def update_profile(self, profile: RiskProfile) -> None:
        """Update the current risk profile from portfolio."""
        self._profile = profile
        self._drawdown.update_equity(profile.total_equity)
        if profile.peak_equity > self._drawdown.peak_equity:
            self._drawdown.update_equity(profile.total_equity)

    async def validate_signal(
        self,
        signal: Signal,
    ) -> tuple[RiskDecision, Signal | None, str | None]:
        """Validate a signal against all registered risk models.

        Returns:
            (decision, modified_signal, reason).
        """
        profile = self._build_profile()
        decision, reason = await self._validator.validate(
            signal, profile, self._limits
        )

        if decision == RiskDecision.REJECTED:
            self._emit_decision(signal, decision, reason)
            return decision, None, reason

        # Apply position sizing
        sized_signal = self._apply_sizing(signal)

        # Track exposure
        if sized_signal.quantity:
            self._exposure.add_exposure(
                sized_signal.symbol,
                sized_signal.exchange,
                sized_signal.quantity * (sized_signal.price or Decimal("0")),
            )

        self._emit_decision(sized_signal, decision, reason)
        return decision, sized_signal, reason

    def _build_profile(self) -> RiskProfile:
        profile = RiskProfile(
            total_equity=self._profile.total_equity,
            daily_loss=self._exposure.daily_loss,
            current_drawdown_percent=self._drawdown.current_drawdown_percent,
            current_exposure_percent=(
                self._exposure.total_exposure / self._profile.total_equity * Decimal("100")
                if self._profile.total_equity > Decimal("0") else Decimal("0")
            ),
            open_position_count=len(self._exposure.symbol_exposure),
            symbol_exposure=self._exposure.symbol_exposure,
            exchange_exposure=self._exposure.exchange_exposure,
            peak_equity=self._drawdown.peak_equity,
        )
        return profile

    def _apply_sizing(self, signal: Signal) -> Signal:
        """Apply position sizing to the signal."""
        if signal.quantity is not None:
            return signal
        # Default: use fixed fractional if no sizing strategy
        return signal

    def _emit_decision(
        self,
        signal: Signal,
        decision: RiskDecision,
        reason: str | None,
    ) -> None:
        for cb in self._callbacks:
            try:
                cb(signal, decision, reason)
            except Exception:
                pass
