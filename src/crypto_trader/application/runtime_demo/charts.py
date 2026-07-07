"""Chart generation — equity curve, drawdown, trade distribution, signal timeline.

Uses matplotlib. Generates PNGs to runtime_output/charts/.
"""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Any


class ChartGenerator:
    """Generates performance and analysis charts."""

    def __init__(self, chart_dir: Path) -> None:
        self._dir = chart_dir
        self._dir.mkdir(parents=True, exist_ok=True)

    def generate_all(
        self,
        equity_curve: list[Decimal],
        drawdowns: list[Decimal],
        trade_results: list[Decimal],
        signal_timeline: list[dict[str, Any]],
        portfolio_values: list[dict[str, Any]],
    ) -> list[str]:
        """Generate all charts. Returns list of created file paths."""
        created: list[str] = []
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt

            created.append(self._equity_curve(plt, equity_curve))
            created.append(self._drawdown(plt, drawdowns))
            created.append(self._trade_distribution(plt, trade_results))
            created.append(self._signal_timeline(plt, signal_timeline))
            created.append(self._portfolio_value(plt, portfolio_values))

            plt.close("all")
        except ImportError:
            pass  # matplotlib optional
        return created

    def _equity_curve(self, plt: Any, equity: list[Decimal]) -> str:
        path = self._dir / "equity_curve.png"
        plt.figure(figsize=(10, 5))
        plt.plot([float(e) for e in equity])
        plt.title("Equity Curve")
        plt.xlabel("Tick")
        plt.ylabel("Equity (USDT)")
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.savefig(path, dpi=100)
        plt.clf()
        return str(path)

    def _drawdown(self, plt: Any, dd: list[Decimal]) -> str:
        path = self._dir / "drawdown.png"
        plt.figure(figsize=(10, 5))
        plt.fill_between(range(len(dd)), [float(d) for d in dd], alpha=0.3)
        plt.title("Drawdown")
        plt.xlabel("Tick")
        plt.ylabel("Drawdown %")
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.savefig(path, dpi=100)
        plt.clf()
        return str(path)

    def _trade_distribution(self, plt: Any, results: list[Decimal]) -> str:
        path = self._dir / "trade_distribution.png"
        plt.figure(figsize=(10, 5))
        if results:
            vals = [float(r) for r in results]
            colors = ["green" if v >= 0 else "red" for v in vals]
            plt.bar(range(len(vals)), vals, color=colors, alpha=0.7)
        plt.title("Trade PnL Distribution")
        plt.xlabel("Trade #")
        plt.ylabel("PnL (USDT)")
        plt.axhline(0, color="black", linewidth=0.5)
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.savefig(path, dpi=100)
        plt.clf()
        return str(path)

    def _signal_timeline(self, plt: Any, signals: list[dict[str, Any]]) -> str:
        path = self._dir / "signal_timeline.png"
        plt.figure(figsize=(12, 4))
        if signals:
            times = list(range(len(signals)))
            decisions = [1 if s.get("decision") in ("BUY", "ENTRY_LONG") else
                        -1 if s.get("decision") in ("SELL", "ENTRY_SHORT") else 0
                        for s in signals]
            plt.scatter(times, decisions, c=decisions, cmap="RdYlGn", alpha=0.6, s=20)
        plt.title("Signal Timeline")
        plt.xlabel("Signal #")
        plt.ylabel("Direction")
        plt.yticks([-1, 0, 1], ["SHORT", "HOLD", "LONG"])
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.savefig(path, dpi=100)
        plt.clf()
        return str(path)

    def _portfolio_value(self, plt: Any, values: list[dict[str, Any]]) -> str:
        path = self._dir / "portfolio_value.png"
        plt.figure(figsize=(10, 5))
        if values:
            eq = [float(v.get("total_equity", 0)) for v in values]
            plt.plot(eq, label="Equity")
        plt.title("Portfolio Value")
        plt.xlabel("Tick")
        plt.ylabel("Value (USDT)")
        plt.grid(True, alpha=0.3)
        plt.legend()
        plt.tight_layout()
        plt.savefig(path, dpi=100)
        plt.clf()
        return str(path)

    def generate_trading_chart(
        self,
        symbol: str,
        candles: list[Any],
        buys: list[int],
        sells: list[int],
    ) -> str:
        """Generate a per-symbol trading chart with candles and markers."""
        fname = symbol.replace("/", "_").upper() + ".png"
        path = self._dir / fname
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt

            closes = [float(c.close.value if hasattr(c.close, "value") else c.close)
                      for c in candles]
            plt.figure(figsize=(12, 6))
            plt.plot(closes, color="blue", alpha=0.6, label="Close")
            plt.scatter(buys, [closes[i] for i in buys if i < len(closes)],
                       color="green", marker="^", s=100, label="BUY")
            plt.scatter(sells, [closes[i] for i in sells if i < len(closes)],
                       color="red", marker="v", s=100, label="SELL")
            plt.title(f"{symbol} Trading Chart")
            plt.xlabel("Candle")
            plt.ylabel("Price (USDT)")
            plt.legend()
            plt.grid(True, alpha=0.3)
            plt.tight_layout()
            plt.savefig(path, dpi=100)
            plt.clf()
            plt.close("all")
        except ImportError:
            return ""
        return str(path)
