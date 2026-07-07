"""Prompt builder — constructs AI prompts from market context."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from crypto_trader.application.ai.base import DecisionContext


class PromptBuilder:
    """Static builder for AI trading and analysis prompts."""

    @staticmethod
    def build_trading_prompt(
        context: DecisionContext,
        strategy_type: str = "generic",
    ) -> str:
        """Build a structured trading prompt from market context."""
        lines = [
            f"Exchange: {context.exchange}",
            f"Symbol: {context.symbol}",
            f"Timeframe: {context.timeframe}",
            f"Strategy: {strategy_type}",
            "",
            "--- Market Data ---",
        ]
        for key, val in context.market_data.items():
            lines.append(f"{key}: {val}")

        if context.indicators:
            lines.append("")
            lines.append("--- Technical Indicators ---")
            for key, val in context.indicators.items():
                lines.append(f"{key}: {val}")

        if context.positions:
            lines.append("")
            lines.append("--- Open Positions ---")
            for pos in context.positions:
                lines.append(str(pos))

        lines.append("")
        lines.append("--- Portfolio ---")
        for key, val in context.portfolio.items():
            lines.append(f"{key}: {val}")

        lines.append("")
        lines.append("Based on the above, decide: BUY, SELL, or HOLD.")
        lines.append("Provide confidence level (0.0 - 1.0) and reasoning.")

        return "\n".join(lines)

    @staticmethod
    def build_analysis_prompt(context: DecisionContext) -> str:
        """Build a market analysis prompt (no trading decision)."""
        lines = [
            "Analyze the following market data and provide insights.",
            "",
            f"Exchange: {context.exchange}",
            f"Symbol: {context.symbol}",
            f"Timeframe: {context.timeframe}",
            "",
            "--- Market Data ---",
        ]
        for key, val in context.market_data.items():
            lines.append(f"{key}: {val}")

        if context.indicators:
            lines.append("")
            lines.append("--- Technical Indicators ---")
            for key, val in context.indicators.items():
                lines.append(f"{key}: {val}")

        lines.append("")
        lines.append("Provide: trend direction, key support/resistance levels,")
        lines.append("market sentiment, and risk factors.")

        return "\n".join(lines)
