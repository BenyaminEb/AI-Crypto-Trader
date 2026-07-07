"""RiskCalculator — computes risk metrics from portfolio data."""
from __future__ import annotations

from decimal import Decimal

DECIMAL_ZERO = Decimal("0")


class RiskCalculator:
    """Pure risk metric calculations.

    No side effects. No I/O.
    """

    @staticmethod
    def position_size_atr(
        account_equity: Decimal,
        atr_value: Decimal,
        risk_percent: Decimal,
        entry_price: Decimal,
    ) -> Decimal:
        """Calculate position size based on ATR."""
        if atr_value <= DECIMAL_ZERO:
            return DECIMAL_ZERO
        risk_amount = account_equity * (risk_percent / Decimal("100"))
        return (risk_amount / atr_value).quantize(Decimal("0.00001"))

    @staticmethod
    def position_size_kelly(
        win_rate: Decimal,
        avg_win: Decimal,
        avg_loss: Decimal,
        account_equity: Decimal,
        fraction: Decimal = Decimal("0.25"),
    ) -> Decimal:
        """Calculate position size using Kelly Criterion.

        Uses fractional Kelly (default 25%) for safety.
        """
        if avg_loss <= DECIMAL_ZERO:
            return DECIMAL_ZERO
        kelly_pct = win_rate - ((Decimal("1") - win_rate) / (avg_win / avg_loss))
        if kelly_pct <= DECIMAL_ZERO:
            return DECIMAL_ZERO
        return (account_equity * kelly_pct * fraction).quantize(Decimal("0.00001"))

    @staticmethod
    def position_size_fixed_fractional(
        account_equity: Decimal,
        risk_percent: Decimal,
        entry_price: Decimal,
        stop_loss_price: Decimal,
    ) -> Decimal:
        """Calculate position size as fixed fraction of equity."""
        risk_per_unit = abs(entry_price - stop_loss_price)
        if risk_per_unit <= DECIMAL_ZERO:
            return DECIMAL_ZERO
        risk_amount = account_equity * (risk_percent / Decimal("100"))
        return (risk_amount / risk_per_unit).quantize(Decimal("0.00001"))

    @staticmethod
    def drawdown_percent(current_equity: Decimal, peak_equity: Decimal) -> Decimal:
        """Calculate current drawdown from peak."""
        if peak_equity <= DECIMAL_ZERO:
            return DECIMAL_ZERO
        return ((peak_equity - current_equity) / peak_equity * Decimal("100")).quantize(Decimal("0.01"))

    @staticmethod
    def exposure_percent(current_exposure: Decimal, total_equity: Decimal) -> Decimal:
        """Calculate exposure as percentage of equity."""
        if total_equity <= DECIMAL_ZERO:
            return DECIMAL_ZERO
        return (current_exposure / total_equity * Decimal("100")).quantize(Decimal("0.01"))

    @staticmethod
    def daily_loss_percent(daily_loss: Decimal, total_equity: Decimal) -> Decimal:
        if total_equity <= DECIMAL_ZERO:
            return DECIMAL_ZERO
        return (daily_loss / total_equity * Decimal("100")).quantize(Decimal("0.01"))

    @staticmethod
    def risk_reward_ratio(
        entry_price: Decimal,
        stop_loss: Decimal,
        take_profit: Decimal,
    ) -> Decimal:
        """Calculate risk/reward ratio."""
        risk = abs(entry_price - stop_loss)
        reward = abs(take_profit - entry_price)
        if risk <= DECIMAL_ZERO:
            return Decimal("999")
        return (reward / risk).quantize(Decimal("0.01"))
